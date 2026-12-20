"""Three fixed soil reservoirs. Only the rooted fraction supplies crop uptake."""

from math import sin, cos, pi

soils = {"Loam": (27, 12), "Sandy loam": (21, 9), "Clay loam": (34, 19)}
# mm/h infiltration, drainage fraction per hour, saturation VWC
rates = {
    "Loam": (12, 0.32, 45),
    "Sandy loam": (24, 0.52, 39),
    "Clay loam": (5, 0.16, 49),
}


def bounds(soil, crop):
    f, w = soils[soil]
    return f, w, f - (f - w) * (0.4 if crop == "Tomato" else 0.55)


def rooted(maximum, progress):
    return max(0.25, min(1, progress)) * maximum


def weights(depth, maximum):
    return [max(0, min(maximum / 3, depth - i * maximum / 3)) for i in range(3)]


def avg(state, depth, maximum):
    return sum(a * b for a, b in zip(state, weights(depth, maximum))) / depth


def step(state, soil, crop, maximum, depth, rain, water, use):
    # Water stored in mm. State variables in percent. Each layer spans maximum/3 cm.
    fc, wp, trigger = bounds(soil, crop)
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
