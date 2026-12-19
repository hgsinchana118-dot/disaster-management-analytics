import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017")
DB_NAME = "disaster_db"
HIVE_HOST = os.getenv("HIVE_HOST", "localhost")
HIVE_PORT = int(os.getenv("HIVE_PORT", "10000"))
HIVE_DB = "disaster"

FIELDS = {
    "incidents": ["incident_id", "disaster_type", "state", "district", "latitude", "longitude",
                  "incident_date", "severity", "deaths", "injured", "affected_population",
                  "damage_cost_lakhs", "agency", "response_time_min", "resources_deployed", "resolved"],
    "shelters": ["shelter_id", "state", "district", "capacity", "occupancy"],
    "resources": ["resource_id", "resource_type", "state", "total_units", "deployed_units"],
}
INT_FIELDS = {"severity", "deaths", "injured", "affected_population", "response_time_min",
              "resources_deployed", "resolved", "capacity", "occupancy", "total_units", "deployed_units"}
FLOAT_FIELDS = {"latitude", "longitude", "damage_cost_lakhs"}


def cast(row):
    out = {}
    for k, v in row.items():
        if k in INT_FIELDS:
            out[k] = int(float(v))
        elif k in FLOAT_FIELDS:
            out[k] = float(v)
        else:
            out[k] = v
    return out
