"""Export MongoDB collections to data/hive/*.csv (the batch-analytics hand-off to Hive)."""
import csv, os
from pymongo import MongoClient
from config import MONGO_URI, DB_NAME, FIELDS

db = MongoClient(MONGO_URI, serverSelectionTimeoutMS=4000)[DB_NAME]
os.makedirs("data/hive", exist_ok=True)
for name, cols in FIELDS.items():
    proj = {**{c: 1 for c in cols}, "_id": 0}
    n = 0
    with open(f"data/hive/{name}.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(cols)
        for d in db[name].find({}, proj):
            w.writerow([d.get(c, "") for c in cols])
            n += 1
    print(f"{name}: {n} rows exported")
