import uuid
from datetime import date
from flask import Flask, jsonify, render_template, request
from pymongo.errors import PyMongoError
import analytics as A
from load_mongo import load as load_mongo

app = Flask(__name__)
DISASTER_TYPES = {"Flood", "Cyclone", "Earthquake", "Landslide", "Wildfire", "Drought"}


def seed_if_empty():
    """First run: if MongoDB is reachable but has no incidents, load the bundled CSVs."""
    try:
        A.db.client.admin.command("ping")
        if A.db.incidents.estimated_document_count() == 0:
            print("MongoDB is empty - loading data/raw/*.csv ...")
            load_mongo(A.db)
    except PyMongoError as e:
        print(f"\n[!] Cannot reach MongoDB at {A.MONGO_URI}: {e.__class__.__name__}\n"
              "    Start MongoDB (docker compose up -d mongo, or the MongoDB service) and refresh the page.\n")


@app.errorhandler(PyMongoError)
def mongo_down(e):
    return jsonify(error="Cannot connect to MongoDB. Start MongoDB and refresh the page."), 503


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/health")
def health():
    A.db.client.admin.command("ping")
    return jsonify(ok=True, incidents=A.db.incidents.estimated_document_count(), hive=A.hive_up())


@app.route("/api/map")
def api_map():
    return jsonify(A.hotspots())


@app.route("/api/regions")
def api_regions():
    return jsonify(A.regions())


@app.route("/api/incidents", methods=["POST"])
def report_incident():
    b = request.get_json(force=True, silent=True) or {}
    ref = A.db.incidents.find_one({"state": b.get("state"), "district": b.get("district")})
    if not ref:
        return jsonify(error="Choose a state and district from the list."), 400
    try:
        sev = int(b["severity"])
        assert 1 <= sev <= 5
    except (KeyError, TypeError, ValueError, AssertionError):
        return jsonify(error="Severity must be between 1 and 5."), 400
    try:
        affected = max(0, int(b.get("affected_population") or 0))
    except (TypeError, ValueError):
        return jsonify(error="People affected must be a whole number."), 400
    kind = b.get("disaster_type", "Flood")
    if kind not in DISASTER_TYPES:
        return jsonify(error="Unknown disaster type."), 400
    doc = {
        "incident_id": f"INC-{uuid.uuid4().hex[:8].upper()}", "disaster_type": kind,
        "state": ref["state"], "district": ref["district"], "latitude": ref["latitude"],
        "longitude": ref["longitude"], "incident_date": date.today().isoformat(), "severity": sev,
        "deaths": 0, "injured": 0, "affected_population": affected,
        "damage_cost_lakhs": 0.0, "agency": "SDRF", "response_time_min": 0,
        "resources_deployed": 0, "resolved": 0,
    }
    A.db.incidents.insert_one(doc)
    return jsonify(ok=True, incident_id=doc["incident_id"])


@app.route("/api/<name>")
def api(name):
    if name not in A.QUERIES:
        return jsonify(error="unknown analytic"), 404
    return jsonify(A.run(name, request.args.get("source", "auto")))


if __name__ == "__main__":
    seed_if_empty()
    app.run(debug=True, port=5000)
