"""Generate a synthetic disaster-response dataset into data/raw/*.csv"""
import csv, os, random
from datetime import date, timedelta
from config import FIELDS

random.seed(7)
os.makedirs("data/raw", exist_ok=True)

REGIONS = {
    "Karnataka": [("Bengaluru", 12.97, 77.59), ("Mysuru", 12.30, 76.64), ("Belagavi", 15.85, 74.50),
                  ("Kodagu", 12.42, 75.74), ("Uttara Kannada", 14.80, 74.13), ("Raichur", 16.20, 77.35)],
    "Kerala": [("Wayanad", 11.69, 76.08), ("Idukki", 9.85, 76.97), ("Alappuzha", 9.49, 76.33),
               ("Thrissur", 10.52, 76.21), ("Ernakulam", 9.98, 76.28)],
    "Assam": [("Dibrugarh", 27.48, 94.91), ("Barpeta", 26.32, 91.00), ("Dhemaji", 27.48, 94.58), ("Kamrup", 26.14, 91.74)],
    "Odisha": [("Puri", 19.81, 85.83), ("Ganjam", 19.39, 84.68), ("Balasore", 21.49, 86.93), ("Kendrapara", 20.50, 86.42)],
    "Gujarat": [("Kutch", 23.73, 69.86), ("Surat", 21.17, 72.83), ("Rajkot", 22.30, 70.80), ("Gir Somnath", 20.91, 70.37)],
    "Uttarakhand": [("Chamoli", 30.40, 79.32), ("Uttarkashi", 30.73, 78.44), ("Pithoragarh", 29.58, 80.22), ("Dehradun", 30.32, 78.03)],
    "Tamil Nadu": [("Chennai", 13.08, 80.27), ("Cuddalore", 11.75, 79.77), ("Nagapattinam", 10.77, 79.84), ("Madurai", 9.92, 78.12)],
}
TYPES = ["Flood", "Cyclone", "Earthquake", "Landslide", "Wildfire", "Drought"]
STATE_WEIGHTS = {
    "Karnataka": [30, 3, 4, 25, 12, 26], "Kerala": [38, 4, 3, 40, 3, 12], "Assam": [48, 2, 18, 20, 4, 8],
    "Odisha": [32, 40, 4, 5, 6, 13], "Gujarat": [20, 24, 22, 2, 8, 24], "Uttarakhand": [18, 0, 18, 40, 20, 4],
    "Tamil Nadu": [28, 34, 3, 4, 5, 26],
}
SEASON = {  # relative likelihood by month 1..12
    "Flood": [1, 1, 1, 2, 3, 8, 10, 10, 8, 5, 3, 1], "Cyclone": [1, 1, 1, 3, 6, 3, 1, 1, 3, 9, 9, 4],
    "Earthquake": [5] * 12, "Landslide": [1, 1, 1, 1, 2, 8, 10, 10, 7, 3, 1, 1],
    "Wildfire": [3, 7, 9, 9, 6, 1, 1, 1, 1, 1, 2, 2], "Drought": [2, 4, 8, 9, 9, 7, 3, 2, 2, 2, 2, 2],
}
BASE_RESPONSE = {"NDRF": 55, "SDRF": 40, "Fire & Emergency": 22, "Health Dept": 30, "Indian Army": 75}
START, END = date(2022, 1, 1), date(2026, 11, 30)


def pick_date(kind):
    span = (END - START).days
    while True:
        d = START + timedelta(days=random.randint(0, span))
        if random.random() < SEASON[kind][d.month - 1] / 10:
            return d


def write(name, rows):
    with open(f"data/raw/{name}.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(FIELDS[name])
        w.writerows(rows)
    print(f"{name}: {len(rows)} rows")


incidents = []
for n in range(1, 6001):
    state = random.choice(list(REGIONS))
    district, lat, lon = random.choice(REGIONS[state])
    kind = random.choices(TYPES, STATE_WEIGHTS[state])[0]
    d = pick_date(kind)
    sev = random.choices([1, 2, 3, 4, 5], [30, 28, 22, 13, 7])[0]
    deaths = int(random.expovariate(1 / (sev ** 2 * 0.8))) if sev >= 2 else 0
    injured = deaths * random.randint(3, 8) + random.randint(0, 20)
    affected = sev ** 2 * random.randint(200, 3000)
    if kind == "Wildfire":
        agency = "Fire & Emergency"
    elif sev >= 4 and random.random() < 0.3:
        agency = "Indian Army"
    else:
        agency = random.choice(["NDRF", "SDRF", "Health Dept"])
    resp = max(5, int(random.gauss(BASE_RESPONSE[agency] + sev * 6, 10)))
    open_p = 0.04 + (0.5 if d > date(2026, 11, 16) else 0)
    incidents.append([
        f"INC-{n:05d}", kind, state, district, round(lat + random.uniform(-.25, .25), 4),
        round(lon + random.uniform(-.25, .25), 4), d.isoformat(), sev, deaths, injured, affected,
        round(sev * random.uniform(50, 900), 1), agency, resp, sev * random.randint(2, 6),
        0 if random.random() < open_p else 1])
write("incidents", incidents)

shelters, resources = [], []
for state, districts in REGIONS.items():
    for district, _, _ in districts:
        for _ in range(random.randint(2, 4)):
            cap = random.randint(200, 2500)
            shelters.append([f"SH-{len(shelters) + 1:04d}", state, district, cap, int(cap * random.uniform(.1, .95))])
    for rtype in ["Ambulance", "Rescue Boat", "Medical Team", "Relief Kits", "Helicopter"]:
        total = random.randint(10, 80)
        resources.append([f"RES-{len(resources) + 1:04d}", rtype, state, total, int(total * random.uniform(.2, .85))])
write("shelters", shelters)
write("resources", resources)
