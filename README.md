# Disaster Management & Emergency Response Analytics (MongoDB + Hive)

**Architecture**

```
generate_data.py --> data/raw/*.csv --> load_mongo.py --> MongoDB (operational store, incident reporting, map)
                                                              |
                                                  export_for_hive.py --> data/hive/*.csv
                                                              |
                                                       hive_setup.py --> Hive tables (batch analytics)
                                                              |
                                           Flask app (app.py): Hive queries, MongoDB aggregation fallback
```

MongoDB holds live incident data (new reports go straight in). Hive runs the heavy
GROUP BY analytics over the exported snapshot. The dashboard shows which engine produced each result.

## Run on Windows (PowerShell)

Requires Python 3.10+ and Docker Desktop. Keep the project folder outside any OneDrive-synced folder.

```powershell
cd disaster_analytics
python -m venv venv
.\venv\Scripts\Activate.ps1
py -m pip install --no-cache-dir -r requirements.txt   # use this if pip.exe is blocked

# data/raw/*.csv is already included; run generate_data.py only to regenerate it
docker compose up -d mongo
python load_mongo.py                    # optional: app.py also loads the CSVs automatically if MongoDB is empty
python export_for_hive.py               # Mongo -> data\hive\*.csv

docker compose up -d hive               # wait ~60-90 seconds for HiveServer2
python hive_setup.py                    # create tables, load CSVs

python app.py                           # open http://127.0.0.1:5000
```

If Hive is not running, the dashboard automatically falls back to the same analytics
computed with MongoDB aggregations. Use the source selector (top right) to force either engine.

## Analytics

| Analytic | Output |
|---|---|
| summary | incidents, deaths, people affected, avg response time, open incidents |
| by_type | incidents, deaths, injuries, avg severity per disaster type |
| trend | incidents and people affected per month |
| state_risk | risk score = severity points + 0.5 per death |
| agency | responses, avg response minutes, % resolved per agency |
| shelters | capacity, occupancy and % full per state |
| resources | units available vs deployed per resource type |

HiveQL is in `analytics.py` (`QUERIES[...]["hive"]`) and the table definitions are in `hive/schema.hql`.
To run a query by hand: `docker compose exec hive beeline -u jdbc:hive2://localhost:10000/disaster`.

## Notes

- Data is synthetic (seeded, so it is reproducible). Replace `data/raw/*.csv` with a real dataset
  using the same columns (see `config.py`) and rerun the pipeline.
- Refresh Hive after new incidents are reported: `python export_for_hive.py; python hive_setup.py`.
- Hive results are cached for 2 minutes in the app.

## Troubleshooting

- **Dashboard shows `–` or a red banner**: MongoDB is not running or is empty. Start MongoDB, then restart `python app.py` (it auto-loads the data when the database is empty).
- **Hive not available**: nothing to fix, the app falls back to MongoDB automatically. Hive is optional.
- Average response time ignores newly reported incidents (response time 0) until a response is recorded.
