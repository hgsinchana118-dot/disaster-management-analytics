"""Each analytic exists twice: as a HiveQL query (batch layer) and as a MongoDB
aggregation (operational layer / fallback). Both return the same column names."""
import socket, time
from decimal import Decimal
from pymongo import MongoClient
from config import MONGO_URI, DB_NAME, HIVE_HOST, HIVE_PORT, HIVE_DB

db = MongoClient(MONGO_URI, serverSelectionTimeoutMS=3000)[DB_NAME]


QUERIES = {
    "summary": {
        "hive": """SELECT COUNT(*) AS incidents, SUM(deaths) AS deaths, SUM(affected_population) AS affected,
                   ROUND(AVG(CASE WHEN response_time_min > 0 THEN response_time_min END),1) AS avg_response_min, SUM(1 - resolved) AS open_incidents
                   FROM incidents""",
        "collection": "incidents",
        "pipeline": [
            {"$group": {"_id": None, "incidents": {"$sum": 1}, "deaths": {"$sum": "$deaths"},
                        "affected": {"$sum": "$affected_population"}, "avg": {"$avg": {"$cond": [{"$gt": ["$response_time_min", 0]}, "$response_time_min", None]}},
                        "open_incidents": {"$sum": {"$subtract": [1, "$resolved"]}}}},
            {"$project": {"_id": 0, "incidents": 1, "deaths": 1, "affected": 1, "open_incidents": 1,
                          "avg_response_min": {"$round": ["$avg", 1]}}}],
    },
    "by_type": {
        "hive": """SELECT disaster_type, COUNT(*) AS incidents, SUM(deaths) AS deaths, SUM(injured) AS injured,
                   ROUND(AVG(severity),2) AS avg_severity FROM incidents
                   GROUP BY disaster_type ORDER BY incidents DESC""",
        "collection": "incidents",
        "pipeline": [
            {"$group": {"_id": "$disaster_type", "incidents": {"$sum": 1}, "deaths": {"$sum": "$deaths"},
                        "injured": {"$sum": "$injured"}, "sev": {"$avg": "$severity"}}},
            {"$project": {"_id": 0, "disaster_type": "$_id", "incidents": 1, "deaths": 1, "injured": 1,
                          "avg_severity": {"$round": ["$sev", 2]}}},
            {"$sort": {"incidents": -1}}],
    },
    "trend": {
        "hive": """SELECT SUBSTR(incident_date,1,7) AS ym, COUNT(*) AS incidents, SUM(affected_population) AS affected
                   FROM incidents GROUP BY SUBSTR(incident_date,1,7) ORDER BY ym""",
        "collection": "incidents",
        "pipeline": [
            {"$group": {"_id": {"$substr": ["$incident_date", 0, 7]}, "incidents": {"$sum": 1},
                        "affected": {"$sum": "$affected_population"}}},
            {"$project": {"_id": 0, "ym": "$_id", "incidents": 1, "affected": 1}},
            {"$sort": {"ym": 1}}],
    },
    "state_risk": {
        # risk_score = total severity points + 0.5 per death
        "hive": """SELECT state, COUNT(*) AS incidents, SUM(deaths) AS deaths, SUM(affected_population) AS affected,
                   ROUND(SUM(severity) + 0.5 * SUM(deaths), 1) AS risk_score FROM incidents
                   GROUP BY state ORDER BY risk_score DESC""",
        "collection": "incidents",
        "pipeline": [
            {"$group": {"_id": "$state", "incidents": {"$sum": 1}, "deaths": {"$sum": "$deaths"},
                        "affected": {"$sum": "$affected_population"}, "sev": {"$sum": "$severity"}}},
            {"$project": {"_id": 0, "state": "$_id", "incidents": 1, "deaths": 1, "affected": 1,
                          "risk_score": {"$round": [{"$add": ["$sev", {"$multiply": [0.5, "$deaths"]}]}, 1]}}},
            {"$sort": {"risk_score": -1}}],
    },
    "agency": {
        "hive": """SELECT agency, COUNT(*) AS responses, ROUND(AVG(CASE WHEN response_time_min > 0 THEN response_time_min END),1) AS avg_response_min,
                   ROUND(SUM(resolved) * 100.0 / COUNT(*),1) AS resolved_pct FROM incidents
                   GROUP BY agency ORDER BY avg_response_min""",
        "collection": "incidents",
        "pipeline": [
            {"$group": {"_id": "$agency", "responses": {"$sum": 1},
                        "avg": {"$avg": {"$cond": [{"$gt": ["$response_time_min", 0]}, "$response_time_min", None]}},
                        "res": {"$sum": "$resolved"}}},
            {"$project": {"_id": 0, "agency": "$_id", "responses": 1,
                          "avg_response_min": {"$round": ["$avg", 1]},
                          "resolved_pct": {"$round": [{"$multiply": [{"$divide": ["$res", "$responses"]}, 100]}, 1]}}},
            {"$sort": {"avg_response_min": 1}}],
    },
    "shelters": {
        "hive": """SELECT state, SUM(capacity) AS capacity, SUM(occupancy) AS occupancy,
                   ROUND(SUM(occupancy) * 100.0 / SUM(capacity),1) AS occupancy_pct FROM shelters
                   GROUP BY state ORDER BY occupancy_pct DESC""",
        "collection": "shelters",
        "pipeline": [
            {"$group": {"_id": "$state", "capacity": {"$sum": "$capacity"}, "occupancy": {"$sum": "$occupancy"}}},
            {"$project": {"_id": 0, "state": "$_id", "capacity": 1, "occupancy": 1,
                          "occupancy_pct": {"$round": [{"$multiply": [{"$divide": ["$occupancy", "$capacity"]}, 100]}, 1]}}},
            {"$sort": {"occupancy_pct": -1}}],
    },
    "resources": {
        "hive": """SELECT resource_type, SUM(total_units) AS total_units, SUM(deployed_units) AS deployed_units,
                   ROUND(SUM(deployed_units) * 100.0 / SUM(total_units),1) AS deployed_pct FROM resources
                   GROUP BY resource_type ORDER BY deployed_pct DESC""",
        "collection": "resources",
        "pipeline": [
            {"$group": {"_id": "$resource_type", "total_units": {"$sum": "$total_units"},
                        "deployed_units": {"$sum": "$deployed_units"}}},
            {"$project": {"_id": 0, "resource_type": "$_id", "total_units": 1, "deployed_units": 1,
                          "deployed_pct": {"$round": [{"$multiply": [{"$divide": ["$deployed_units", "$total_units"]}, 100]}, 1]}}},
            {"$sort": {"deployed_pct": -1}}],
    },
}

_cache, _probe = {}, {"t": 0, "up": False}


def hive_up():
    if time.time() - _probe["t"] > 20:
        try:
            socket.create_connection((HIVE_HOST, HIVE_PORT), timeout=1).close()
            _probe["up"] = True
        except OSError:
            _probe["up"] = False
        _probe["t"] = time.time()
    return _probe["up"]


def hive_query(sql):
    from pyhive import hive
    conn = hive.Connection(host=HIVE_HOST, port=HIVE_PORT, database=HIVE_DB, auth="NOSASL")
    try:
        cur = conn.cursor()
        cur.execute(sql)
        cols = [d[0].split(".")[-1] for d in cur.description]
        return [{c: (float(v) if isinstance(v, Decimal) else v) for c, v in zip(cols, row)}
                for row in cur.fetchall()]
    finally:
        conn.close()


def run(name, source="auto"):
    q, note = QUERIES[name], None
    if source == "hive" or (source == "auto" and hive_up()):
        try:
            hit = _cache.get(name)
            if hit and time.time() - hit[0] < 120:
                return {"source": "hive", "data": hit[1]}
            data = hive_query(q["hive"])
            _cache[name] = (time.time(), data)
            return {"source": "hive", "data": data}
        except Exception as e:
            note = f"Hive query failed, showing MongoDB results: {str(e)[:120]}"
    return {"source": "mongodb", "data": list(db[q["collection"]].aggregate(q["pipeline"])), "note": note}


def hotspots(limit=250):
    cur = db.incidents.find({"severity": {"$gte": 4}},
                            {"_id": 0, "incident_id": 1, "disaster_type": 1, "district": 1, "state": 1,
                             "latitude": 1, "longitude": 1, "severity": 1, "deaths": 1, "incident_date": 1,
                             "resolved": 1}).sort("incident_date", -1).limit(limit)
    return list(cur)


def regions():
    out = {}
    for r in db.incidents.aggregate([{"$group": {"_id": {"s": "$state", "d": "$district"}}}, {"$sort": {"_id": 1}}]):
        out.setdefault(r["_id"]["s"], []).append(r["_id"]["d"])
    return out
