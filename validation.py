"""Independent observational replay, using the same crop and soil functions as Fieldwise.

Run python validation.py to persist a deterministic report in validation.sqlite.
No network calls, forecast data, calibration, or ML are used.
"""
import csv
from datetime import date, timedelta
import hashlib
import json
import math
from pathlib import Path
import sqlite3

from engine import crop_state, daily_gdd, reference_et
from soil import step, avg, rates

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "validation_data" / "lirf2023"
SOURCE = "https://github.com/kthorp/pyfao56/tree/1d242ee985be0edbc4946f06e7e94a487d4bc0c9/tests/test07"
FILES = ("E42FF2023.par", "E42FF2023.sol", "E42FF2023.sws", "E42FF2023.irr", "LIRFWeather2023.wth")
CONFIG = dict(crop="Maize", soil="Sandy loam", revision="v1", root_cm=105,
              growth_start="2023-05-02", lat=40.4487, elevation_m=1427.378,
              wind_height_m=2, irrigation_efficiency=1.0)
LIMITATIONS = [
    "Retrospective replay with observed daily weather and reported irrigation, not an operational forecast or a test of the dose optimiser.",
    "One fully irrigated maize plot E42 FF, Greeley Colorado 2023; not representative of Indian farms, tomatoes or wheat.",
    "Daily rain, irrigation and potential crop uptake apportioned evenly over 24 hourly steps because timing is unavailable.",
    "Soil class Sandy loam is an uncalibrated proxy for the published profile; root maximum 105 cm is from the source parameter file.",
    "Source model start day 122 is a sowing-date proxy; measurement clock time is unavailable, so comparisons assume day-end.",
    "Reported irrigation is treated as effective input before modeled runoff/drainage; application efficiency is unknown.",
    "The first measured profile initializes the simulation, and is excluded from all scores. Later readings never reset the state.",
    "Measured depth samples represent nearest-depth intervals, averaged over the fixed 0–105 cm profile. Model-derived source columns are ignored.",
]


def digest(content):
    return hashlib.sha256(content).hexdigest()


def read_inputs(folder=DATA):
    manifest = json.loads((folder / "manifest.json").read_text())
    texts = {}
    for name in FILES:
        raw = (folder / name).read_bytes()
        if digest(raw) != manifest["sha256"][name]:
            raise ValueError(f"Dataset checksum mismatch: {name}")
        texts[name] = raw.decode("utf-8")
    return texts, manifest["sha256"]


def rows(text, weather_placeholder=False):
    """Source files have a descriptive header followed by year/day-of-year rows."""
    seen = set()
    for line in text.splitlines():
        fields = line.split()
        if not fields or not fields[0].startswith("2023-"):
            continue
        doy = int(fields[0].split("-")[1])
        if weather_placeholder and doy == 366 and fields[-1] == "P":
            continue  # The upstream file includes a predicted non-leap-year placeholder.
        if not 1 <= doy <= 365 or doy in seen:
            raise ValueError("Invalid or duplicate day")
        seen.add(doy)
        yield date(2023, 1, 1) + timedelta(days=doy - 1), fields[1:]


def finite(values):
    values = [float(v) for v in values]
    if not all(map(math.isfinite, values)):
        raise ValueError("Missing or nonfinite observation")
    return values


def weather_rows(text, first, last):
    weather = {}
    for day, cols in rows(text, weather_placeholder=True):
        if not first <= day <= last:
            continue
        if len(cols) != 11 or cols[-1] != "M":
            raise ValueError(f"Non-measured weather: {day}")
        solar, hi, lo, rhhi, rhlo, wind, rain = finite([cols[i] for i in (0,1,2,5,6,7,8)])
        if hi < lo or min(solar, wind, rain) < 0 or not 0 <= rhlo <= rhhi <= 1:
            raise ValueError(f"Invalid weather: {day}")
        weather[day] = (solar, hi, lo, rhhi*100, rhlo*100, wind, rain)
    day = first
    while day <= last:
        if day not in weather:
            raise ValueError(f"Missing measured weather: {day}")
        day += timedelta(days=1)
    return weather


def layer_means(depths, vwc, maximum):
    """Nearest sample over continuous depth, integrating overlaps with 3 model layers."""
    if len(depths) != len(vwc) or len(depths) < 2 or sorted(set(depths)) != depths:
        raise ValueError("Invalid sample depths")
    if depths[0] <= 0 or maximum > depths[-1] or not all(0 <= x <= 100 for x in vwc):
        raise ValueError("Profile does not cover the comparison depth")
    edges = [0] + [(a+b)/2 for a,b in zip(depths, depths[1:])] + [depths[-1]]
    size = maximum/3
    return [sum(x * max(0, min((i+1)*size, b) - max(i*size, a))
                for x,a,b in zip(vwc,edges,edges[1:]))/size for i in range(3)]


def observations(text, maximum):
    obs = {}
    for day, cols in rows(text):
        n = int(cols[0])
        if n != 7 or len(cols) < 1+2*n:
            raise ValueError("Unexpected profile layout")
        depths = finite(cols[1:1+n])
        values = [100*x for x in finite(cols[1+n:1+2*n])]
        obs[day] = layer_means(depths, values, maximum)
    if len(obs) < 2:
        raise ValueError("Need an initial and a later measured profile")
    return obs


def irrigation_rows(text):
    result = {}
    for day, cols in rows(text):
        depth, wetted = finite(cols)
        if depth < 0 or not 0 < wetted <= 1:
            raise ValueError("Invalid irrigation data")
        result[day] = depth
    return result


def metrics(actual, predicted):
    if len(actual) != len(predicted) or not actual:
        raise ValueError("Need matched nonempty predictions and observations")
    a, p = finite(actual), finite(predicted)
    errors = [y-x for x,y in zip(a,p)]
    n = len(a)
    mse = sum(e*e for e in errors)/n
    mean = sum(a)/n
    variance_sum = sum((x-mean)**2 for x in a)
    return dict(n=n, mae_pp=sum(abs(e) for e in errors)/n,
                rmse_pp=math.sqrt(mse), bias_pp=sum(errors)/n,
                nse=1-mse*n/variance_sum if variance_sum else None,
                mape_percent=100*sum(abs(e/x) for e,x in zip(errors,a))/n if all(x != 0 for x in a) else None)


def evaluate(folder=DATA):
    inputs, hashes = read_inputs(folder)
    cfg = CONFIG
    max_depth = cfg["root_cm"]
    crop, soil, rev = cfg["crop"], cfg["soil"], cfg["revision"]
    start = date.fromisoformat(cfg["growth_start"])
    obs = observations(inputs["E42FF2023.sws"], max_depth)
    initial_day, last = min(obs), max(obs)
    if start > initial_day:
        raise ValueError("Growth start follows first observation")
    weather = weather_rows(inputs["LIRFWeather2023.wth"], start, last)
    irrigation = irrigation_rows(inputs["E42FF2023.irr"])
    state = obs[initial_day].copy()
    if max(state) > rates[soil][2]:
        raise ValueError("Initial profile incompatible with modeled saturation")
    first_value = avg(state,max_depth,max_depth)
    daily = []
    comparisons = []
    gdd = 0
    day = start
    while day <= last:
        solar, hi, lo, rhhi, rhlo, wind, rain = weather[day]
        kc, _, depth = crop_state(crop,max_depth,gdd)
        et = reference_et(cfg["elevation_m"], cfg["lat"], day.timetuple().tm_yday,
                          solar,hi,lo,rhhi,rhlo,wind,cfg["wind_height_m"])
        if not math.isfinite(et):
            raise ValueError("Nonfinite reference ET")
        water = irrigation.get(day,0)*cfg["irrigation_efficiency"]
        if day > initial_day:
            for _ in range(24):
                state = step(state,soil,crop,max_depth,depth,rain/24,water/24,et*kc/24,rev)[0]
        if day >= initial_day:
            actual = avg(obs[day],max_depth,max_depth) if day in obs else None
            point = dict(date=day.isoformat(), predicted_vwc=avg(state,max_depth,max_depth),
                         observed_vwc=actual, initial_baseline_vwc=first_value,
                         scored=day>initial_day and actual is not None, rain_mm=rain,
                         irrigation_mm=irrigation.get(day,0), et0_mm=et, kc=kc, root_cm=depth)
            daily.append(point)
            if point["scored"]:
                comparisons.append(point)
        gdd += daily_gdd(crop,lo,hi)
        day += timedelta(days=1)
    actual = [p["observed_vwc"] for p in comparisons]
    predicted = [p["predicted_vwc"] for p in comparisons]
    engine_hashes = {name:digest((ROOT/name).read_bytes()) for name in
                     ("validation.py", "engine.py", "soil.py", "references.py", "references.sql")}
    import importlib.metadata
    versions = {name:importlib.metadata.version(name) for name in ("pyfao56","numpy")}
    identity = dict(config=cfg, source_sha256=hashes, engine_sha256=engine_hashes, packages=versions)
    return dict(run_id=digest(json.dumps(identity,sort_keys=True).encode()),
                dataset="LIRF E42 FF maize 2023", source=SOURCE, license="CC0-1.0",
                unit="volumetric water content (%)", **identity, limitations=LIMITATIONS,
                observation_count=len(obs), initialization_date=initial_day.isoformat(),
                end_date=last.isoformat(), metrics=metrics(actual,predicted),
                baseline_metrics=metrics(actual,[first_value]*len(actual)), series=daily)


def persist(report, path=ROOT/"validation.sqlite"):
    with sqlite3.connect(path) as db:
        db.execute("CREATE TABLE IF NOT EXISTS validation_runs (run_id TEXT PRIMARY KEY, report TEXT NOT NULL)")
        db.execute("INSERT OR REPLACE INTO validation_runs VALUES (?,?)",
                   (report["run_id"], json.dumps(report, allow_nan=False)))


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", type=Path, help="Optional full report JSON path")
    parser.add_argument("--csv", type=Path, help="Optional daily comparison CSV path")
    args = parser.parse_args()
    report = evaluate()
    persist(report)
    if args.json:
        args.json.write_text(json.dumps(report,indent=2,allow_nan=False)+"\n")
    if args.csv:
        with args.csv.open("w",newline="") as f:
            writer = csv.DictWriter(f,fieldnames=report["series"][0].keys())
            writer.writeheader()
            writer.writerows(report["series"])
    print(json.dumps({k:report[k] for k in ("dataset","run_id","observation_count","metrics","baseline_metrics")},indent=2))
