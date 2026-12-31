"""All depths in mm, water content in volume percent. Time is local IST."""

from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo
import math, json
from pathlib import Path
import requests
from pyfao56.refet import ascedaily
import numpy as np

from soil import step, avg, bounds, rooted, rates, soils
from pydantic import BaseModel, Field
from typing import Literal


def clock():
    return datetime.now(ZoneInfo("Asia/Kolkata")).replace(
        tzinfo=None, minute=0, second=0, microsecond=0
    )


from references import CROPS, GROWTH, CURRENT

crops = {
    name: (GROWTH[name]["base_c"], [GROWTH[name][f"g{i}"] for i in range(1, 5)],
           [row["kc_initial"], row["kc_mid"], row["kc_end"]], row["depletion"])
    for name, row in CROPS.items()
}


class Profile(BaseModel):
    revision: Literal["v1", "legacy"] = CURRENT
    name: str = Field("North field", min_length=1, max_length=50)
    lat: float = Field(12.97, ge=6, le=38)
    lon: float = Field(77.59, ge=68, le=98)
    crop: Literal["Tomato", "Maize", "Wheat"] = "Tomato"
    soil: Literal["Loam", "Sandy loam", "Clay loam"] = "Loam"
    sown: date = Field(default_factory=lambda: clock().date() - timedelta(days=45))
    acres: float = Field(1, gt=0, le=10000)
    root: float = Field(45, ge=10, le=200)
    setup: Literal["Automatic", "Measured", "After drainage"] = "Automatic"
    observation: Literal["Unsure", "Dry", "Moist", "Saturated"] = "Unsure"
    last: float = Field(0, ge=0, le=300)
    ago: int = Field(24, ge=1, le=168)
    initial: float = Field(21.2, ge=1, le=60)
    efficiency: float = Field(90, ge=20, le=100)
    cost: float = Field(3, ge=0, le=1000)
    method: Literal["Drip", "Sprinkler", "Surface"] = "Drip"
    flow: float = Field(8000, gt=0, le=10000000)
    duration: int = Field(1, ge=1, le=48)
    mode: Literal["Live", "Dry demo", "Rain demo"] = "Live"


fields = "temperature_2m,relative_humidity_2m,wind_speed_10m,shortwave_radiation,precipitation"


def crop_state(crop, maximum_root_cm, gdd):
    """Shared crop state for live weather and observational replay."""
    _, limits, coeff, _ = crops[crop]
    kc = float(np.interp(gdd, limits, [coeff[0], coeff[1], coeff[1], coeff[2]]))
    stage = int(min(3, sum(gdd >= x for x in limits)))
    return kc, stage, rooted(maximum_root_cm, gdd / limits[1])


def daily_gdd(crop, tmin, tmax):
    return max(0, (tmin + tmax) / 2 - crops[crop][0])


def reference_et(z, lat, doy, solar_mj, tmax, tmin, rhmax, rhmin, wind, wind_height):
    return max(0, ascedaily("S", z, lat, doy, solar_mj, tmax, tmin,
                            rhmax=rhmax, rhmin=rhmin, wndsp=wind, wndht=wind_height))


def weather(p, now, start):
    days = (now.date() - p.sown).days
    if days < 0 or start > now:
        raise ValueError("Check sowing date and local clock.")
    days = max(days, (now.date() - start.date()).days + 7)
    first = now.date() - timedelta(days=days)
    if p.mode == "Live":
        params = dict(
            latitude=p.lat,
            longitude=p.lon,
            timezone="Asia/Kolkata",
            wind_speed_unit="ms",
            hourly=fields,
            forecast_days=4,
            past_days=min(days, 92),
        )

        def get(url="https://api.open-meteo.com/v1/forecast", **kw):
            res = requests.get(url, params=kw, timeout=12)
            res.raise_for_status()
            return res.json()

        data = get(**params)
        z = float(data["elevation"])
        h = data["hourly"]
        if days > 92:
            extra = get(
                "https://archive-api.open-meteo.com/v1/archive",
                **{
                    k: v
                    for k, v in params.items()
                    if k not in ("forecast_days", "past_days")
                },
                start_date=first.isoformat(),
                end_date=(now.date() - timedelta(days=93)).isoformat(),
            )["hourly"]
            h = {k: extra[k] + h[k] for k in h}
        rows = aligned(h)
    else:
        z = 900
        rows = {}
        for i in range(24 * (days + 3)):
            t = datetime.combine(first, datetime.min.time()) + timedelta(hours=i)
            sun = max(0, math.sin(math.pi * (t.hour - 6) / 12))
            rows[t] = [
                19 + 13 * sun,
                85 - 42 * sun,
                2,
                730 * sun,
                (
                    4
                    if p.mode == "Rain demo"
                    and 4 <= (t - start).total_seconds() / 3600 < 8
                    else 0
                ),
            ]
    gdd = 0
    result = {}
    for d in range(days + 3):
        day = first + timedelta(days=d)
        times = [
            datetime.combine(day, datetime.min.time()) + timedelta(hours=i)
            for i in range(24)
        ]
        a = np.array([rows[t] for t in times])
        if not np.isfinite(a).all() or (a[:, 1:] < 0).any() or (a[:, 1] > 100).any():
            raise ValueError("Invalid weather readings")
        temp, rh, wind, rad, rain = a.T
        kc, stage, depth = crop_state(p.crop, p.root, gdd)
        et = reference_et(z, p.lat, day.timetuple().tm_yday,
                          rad.sum() * 0.0036, temp.max(), temp.min(),
                          rh.max(), rh.min(), wind.mean(), 10)
        weights = (rad + 30) / (rad + 30).sum()
        for i, t in enumerate(times):
            result[t] = dict(
                et0=float(et),
                etc=float(et * kc),
                depth=depth,
                use=float(et * (kc if day >= p.sown else 0.35) * weights[i]),
                gdd=float(gdd),
                kc=kc,
                stage=stage,
                rain=float(rain[i]),
                temp=float(temp[i]),
                humidity=float(rh[i]),
                wind=float(wind[i]),
                solar=float(rad[i]),
            )
        if day >= p.sown:
            gdd += daily_gdd(p.crop, temp.min(), temp.max())
    return result


def aligned(h):
    # Preceding-hour sums/means belong to the interval ending at the timestamp.
    ts = list(map(datetime.fromisoformat, h["time"]))
    result = {}
    for i, t in enumerate(ts[:-1]):
        if ts[i + 1] - t != timedelta(hours=1):
            raise ValueError("Weather gap")
        result[t] = [
            float(h[k][i + int(j >= 3)]) for j, k in enumerate(fields.split(","))
        ]
    return result


hour = timedelta(hours=1)


def initialize(p, start, w):
    fc, wp, _ = bounds(p.soil, p.crop, p.revision)
    if p.setup == "Measured":
        return [p.initial] * 3, (
            "Measured starting value" if p.mode == "Live" else "Demo starting value"
        )
    if p.setup == "After drainage":
        return [fc] * 3, "Assumed full after drainage"
    t = start - 168 * hour
    state = [wp + 0.8 * (fc - wp)] * 3
    source = "Soil-based starting estimate"
    if p.mode == "Live":
        try:
            cols = [
                "soil_moisture_3_to_9cm",
                "soil_moisture_9_to_27cm",
                "soil_moisture_27_to_81cm",
            ]
            r = requests.get(
                "https://api.open-meteo.com/v1/forecast",
                params=dict(
                    latitude=p.lat,
                    longitude=p.lon,
                    timezone="Asia/Kolkata",
                    hourly=",".join(cols),
                    start_date=t.date().isoformat(),
                    end_date=t.date().isoformat(),
                ),
                timeout=6,
            )
            h = r.json()["hourly"]
            i = h["time"].index(t.isoformat(timespec="minutes"))
            grid = [100 * float(h[c][i]) for c in cols]
            if all(0 < x < 75 for x in grid):
                state = [
                    float(np.interp((j + 0.5) * p.root / 3, [6, 18, 54], grid))
                    for j in range(3)
                ]
                source = "Open-Meteo soil grid"
        except (requests.RequestException, KeyError, TypeError, IndexError, ValueError):
            pass
    elif p.mode != "Live":
        # A reproducible demo seed, before replaying the previous week.
        state = [fc] * 3
        source = "Simulated soil"
    while t < start:
        r = w[t]
        water = (
            p.last * p.efficiency / (100 * p.duration)
            if start - p.ago * hour <= t < start + (p.duration - p.ago) * hour
            else 0
        )
        state = step(
            state, p.soil, p.crop, p.root, r["depth"], r["rain"], water, r["use"], p.revision
        )[0]
        t += hour
    if p.observation != "Unsure":
        target = (
            wp + (fc - wp) * {"Dry": 0.25, "Moist": 0.82, "Saturated": 1}[p.observation]
        )
        state = [a * (1 - b) + target * b for a, b in zip(state, [0.8, 0.5, 0.2])]
    return state, source + " · 7-day replay · observation " + p.observation


def advise(p, start, now, logs, w, seed=None):
    fc, wp, trigger = bounds(p.soil, p.crop, p.revision)
    rate, _, sat = rates[p.soil]
    initial, source = seed or initialize(p, start, w)
    # Sensitivity offsets in VWC points, not statistical confidence limits.
    spread = (
        0.5
        if p.setup == "Measured"
        else (
            1
            if p.setup == "After drainage"
            else 4 if source.startswith("Soil-based") else 2
        )
    )
    eff = p.efficiency / 100
    current = w[now]
    root = current["depth"]
    rows = [w[now + hour * i] for i in range(48)]
    rain = [r["rain"] for r in rows]
    cases = {
        "Forecast": rain,
        "Half rain": [x * 0.5 for x in rain],
        "12 h late": [0.0] * 12 + rain[:-12],
        "No rain": [0.0] * 48,
    }
    states = []
    history = []
    for j, shift in enumerate([-spread, 0, spread]):
        a = [min(sat, max(0, x + shift)) for x in initial]
        t = start
        while t < now:
            r = w[t]
            if j == 1 and (not t.hour or t == start):
                history.append([t.isoformat(), avg(a, r["depth"], p.root)])
            a = step(
                a,
                p.soil,
                p.crop,
                p.root,
                r["depth"],
                r["rain"],
                logs.get(t, 0) * eff,
                r["use"],
                p.revision,
            )[0]
            t += hour
        states.append(a)
    levels = [avg(a, root, p.root) for a in states]
    v = levels[1]
    # Continuous pump operation, hourly simulation with a partial last hour.
    pump = p.flow / (4046.856 * p.acres)
    booked = [logs.get(now + i * hour, 0) for i in range(48)]

    def sim(j, precip, mm, N=48):
        a = states[j]
        path = [levels[j]]
        run = deep = 0
        for i in range(N):
            r = rows[i]
            water = booked[i] + min(pump, max(0, mm - i * pump))
            a, b, c, _ = step(
                a, p.soil, p.crop, p.root, r["depth"], precip[i], water * eff, r["use"], p.revision
            )
            run += b
            deep += c
            path.append(avg(a, r["depth"], p.root))
        return path, run, deep

    # A recommendation covers the next 12 hours only. Replan at review.
    limit = min(50, pump * 12, max(0, (fc - levels[0]) * root / 10 / eff))
    options = sorted(set([float(x) for x in np.arange(0, limit, 0.5)] + [limit]))

    def rank(a):
        # Under a dry start with no rain, minimize unmet demand first.
        dry = sim(0, cases["No rain"], a, 12)[0][1:]
        short = sum(max(0, trigger - x) for x in dry)
        # Next protect the central forecast through tomorrow, then prefer less water.
        normal = sim(1, rain, a, 48)[0][1:]
        return round(short, 5), round(sum(max(0, trigger - x) for x in normal), 5), a

    amount = min(options, key=rank)
    risk = []
    if booked[0]:
        risk.append(
            "An irrigation event is already logged for this hour. Check it before adding water."
        )
    if current["gdd"] >= crops[p.crop][1][-1]:
        risk.append("Past estimated maturity. Confirm the crop is still growing.")
    if source.startswith("Soil-based"):
        risk.append("Soil grid unavailable. Check the starting moisture before acting.")
    if amount and pump * eff > rate:
        risk.append(
            "Pump output exceeds modeled soil intake. Reduce the rate or split the application and recalculate."
        )
    if amount and levels[2] >= fc:
        risk.append(
            "The wetter estimate is already at field capacity. Verify moisture before watering."
        )
    if amount and sim(0, cases["No rain"], amount, 12)[0][-1] < trigger - 1e-6:
        risk.append(
            "The proposed rate cannot prevent all near-term stress. Inspect the field before deciding."
        )
    if sum(rain[:3]) and amount and sim(1, rain, 0, 12)[0][-1] >= trigger:
        risk.append(
            "Imminent rain could change the decision. Check the field and rain before watering."
        )
    urgent = bool(risk)
    depth = 0 if urgent else amount
    if depth and rank(depth)[0] > 0:
        risk.append(
            "Stress may persist while water enters the soil. Check moisture during watering."
        )
    groups = []
    for j, label in enumerate(["Drier", "Central", "Wetter"]):
        scenarios = []
        for name, precip in cases.items():
            line, _, _ = sim(j, precip, 0)
            plan, ro, dp = sim(j, precip, depth)
            scenarios.append(
                dict(
                    label=name,
                    line=line,
                    planned=plan,
                    total=sum(precip),
                    runoff=ro,
                    drain=dp,
                    stress=next((i for i, x in enumerate(line) if x < trigger), None),
                    check=next(
                        (i for i, x in enumerate(plan[1:]) if x < trigger), None
                    ),
                )
            )
        groups.append(dict(label=label, moisture=levels[j], scenarios=scenarios))
    sc = groups[1]["scenarios"]
    base = sc[0]
    if (
        not urgent
        and not depth
        and min(groups[0]["scenarios"][-1]["planned"][1:13]) < trigger - 1e-6
    ):
        urgent = True
        risk.append(
            "Inspect the field. The drier scenario crosses the stress threshold."
        )
    if not urgent and min(groups[0]["scenarios"][-1]["planned"][13:]) < trigger:
        risk.append(
            "Recheck within 12 hours. Stress is possible later if the field stays dry."
        )
    if base["runoff"] > 0.1:
        risk.append("Surface runoff is possible under the forecast.")
    minutes = round(depth / pump * 60, 1)
    if depth and minutes < 1:
        risk.append("Very short run. Check the pump output and delivered volume.")
    litres = round(depth * 4046.856 * p.acres)
    action = (
        "Inspect the field now"
        if urgent
        else f"Apply {depth:.2f} mm" if depth else "Wait and recheck in 12 h"
    )
    return dict(
        profile=p.model_dump(mode="json"),
        time=now.isoformat(),
        initialTime=start.isoformat(),
        initial=avg(initial, w[start]["depth"], p.root),
        source=source,
        current=current,
        stage=["Initial", "Development", "Mid-season", "Late season"][current["stage"]],
        moisture=v,
        fc=fc,
        wp=wp,
        trigger=trigger,
        baseline=base["line"],
        after=base["planned"],
        rain=rain,
        history=history[-14:],
        depth=depth,
        litres=litres,
        price=depth * 4.046856 * p.acres * p.cost,
        risk=risk,
        urgent=urgent,
        action=action,
        minutes=minutes,
        groups=groups,
        spread=spread,
        layers=states[1],
        scenarios=sc,
        runoff=base["runoff"],
        drain=base["drain"],
        past=sum(w[now - i * hour]["rain"] for i in range(1, 25)),
        rate=rate,
    )
