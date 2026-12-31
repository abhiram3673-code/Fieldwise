# Source: measured maize study, LIRF 2023

Plot E42, treatment FF (fully irrigated), Limited Irrigation Research Farm,
Greeley, Colorado. Data files are unchanged copies from
[kthorp/pyfao56 test07 at commit 1d242ee](https://github.com/kthorp/pyfao56/tree/1d242ee985be0edbc4946f06e7e94a487d4bc0c9/tests/test07).
The source [example](https://github.com/kthorp/pyfao56/blob/1d242ee985be0edbc4946f06e7e94a487d4bc0c9/tests/test07/cornE42FF2023.py)
explicitly identifies the soil-water profiles as measured.
The repository is dedicated to the public domain under
[CC0 1.0](https://github.com/kthorp/pyfao56/blob/1d242ee985be0edbc4946f06e7e94a487d4bc0c9/LICENSE.md).
Reuse does not imply endorsement. Cite the original repository and study when reporting results.

| File | Use |
|---|---|
| E42FF2023.sws | Raw measured VWC fractions at seven depths on 34 dates; use only Year-DOY, n, D01–D07 and SWC01–SWC07. Ignore derived columns. |
| LIRFWeather2023.wth | Observed station radiation, temperature, humidity, wind and rain; use M rows only. RH fractions converted to percent. Ignore source ETref (tall reference); compute short reference with Fieldwise. |
| E42FF2023.irr | Reported daily irrigation depths, mm. Days without listed applications are treated as zero. |
| E42FF2023.par | Maximum effective rooting depth 1.05 m, used as 105 cm. Other parameters are not imported into the model. |
| E42FF2023.sol | Context: source profile field capacities and wilting points. Used to select a generic Sandy loam proxy; no parameter fitting. |
| manifest.json | SHA-256 checks of the exact downloaded versions. |

The source example begins on day 122 (May 2), used as a growth start proxy.
All 179 days from day 122 to day 300 are marked M in the weather file.
Day 366 is an unused predicted placeholder in a non-leap year and is ignored.
The first profile was measured on June 5 (day 156); the last was October 27 (day 300).
The first profile is used once to initialize the three layers, and excluded from scores.
We do not use the upstream model's simulated results, calculated root-depth estimates
or derived soil water depletion as observed targets.
