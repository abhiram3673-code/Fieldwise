"""Three fixed soil reservoirs. Only the rooted fraction supplies crop uptake."""

from references import CROPS, CURRENT, HYDRAULIC, SOILS

soils = {k: (v["fc"], v["wp"]) for k, v in SOILS[CURRENT].items()}
rates = {k: (v["intake_mm_h"], v["drainage"], v["saturation"]) for k, v in HYDRAULIC.items()}


def bounds(soil, crop, revision=CURRENT):
    row = SOILS[revision][soil]
    f, w = row["fc"], row["wp"]
    return f, w, f - (f - w) * CROPS[crop]["depletion"]


def rooted(maximum, progress):
    return max(0.25, min(1, progress)) * maximum


def weights(depth, maximum):
    return [max(0, min(maximum / 3, depth - i * maximum / 3)) for i in range(3)]


def avg(state, depth, maximum):
    return sum(a * b for a, b in zip(state, weights(depth, maximum))) / depth


def step(state, soil, crop, maximum, depth, rain, water, use, revision=CURRENT):
    # Water stored in mm. State variables in percent. Each layer spans maximum/3 cm.
    fc, wp, trigger = bounds(soil, crop, revision)
    rate, k, sat = rates[soil]
    scale = maximum / 30
    flow = min(rate, rain + water)
    runoff = rain + water - flow
    new = []
    uptake = 0
    for i, (v, root) in enumerate(zip(state, weights(depth, maximum))):
        wet = v * scale + flow
        excess = max(0, wet - sat * scale)
        wet -= excess
        flow = excess + max(0, wet - fc * scale) * k / (1 + 0.4 * i)
        wet -= flow - excess
        stress = max(0, min(1, (wet / scale - wp) / (trigger - wp)))
        take = min(max(0, wet - wp * scale), use * root / depth * stress)
        uptake += take
        new.append((wet - take) / scale)
    return new, runoff, flow, uptake
