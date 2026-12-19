"""Load data/raw/*.csv into MongoDB and build indexes.
Run directly (python load_mongo.py) or imported by app.py to auto-seed an empty database."""
import csv, os
from pymongo import MongoClient, ASCENDING
from config import BASE_DIR, MONGO_URI, DB_NAME, FIELDS, cast


def load(db=None, verbose=True):
    if db is None:
        db = MongoClient(MONGO_URI, serverSelectionTimeoutMS=4000)[DB_NAME]
    for name in FIELDS:
        path = os.path.join(BASE_DIR, "data", "raw", f"{name}.csv")
        if not os.path.exists(path):
            raise FileNotFoundError(f"{path} not found. Run: python generate_data.py")
        with open(path, newline="", encoding="utf-8") as f:
            docs = [cast(r) for r in csv.DictReader(f)]
        db[name].drop()
        db[name].insert_many(docs)
        if verbose:
            print(f"{name}: {len(docs)} documents loaded")
    db.incidents.create_index("incident_id", unique=True)
    db.incidents.create_index([("state", ASCENDING), ("disaster_type", ASCENDING)])
    db.incidents.create_index("incident_date")
    db.incidents.create_index("severity")
    if verbose:
        print("indexes created")


if __name__ == "__main__":
    load()
