"""Create the Hive database/tables and load the exported CSVs."""
from pyhive import hive
from config import HIVE_HOST, HIVE_PORT

cur = hive.Connection(host=HIVE_HOST, port=HIVE_PORT, auth="NOSASL").cursor()
for stmt in open("hive/schema.hql", encoding="utf-8").read().split(";"):
    stmt = stmt.strip()
    if stmt:
        print("running:", stmt[:70])
        cur.execute(stmt)
print("Hive tables ready")
