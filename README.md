# Fieldwise v3.2

Local irrigation prototype for tomato, maize and wheat in India. All times use IST. It gives estimates for review by a person and has no pump controls. Field accuracy has not been established.

## Run on macOS

Extract the ZIP to a new folder and open Terminal there. Use Python 3.12, available via `brew install python@3.12` if you use Homebrew. The first launch downloads Python packages. The browser interface is already built.

```sh
cd ~/Downloads/Fieldwise-v3.2
PYTHON=python3.12 bash start.sh --ai
```

Enter your [Gemini API key](https://aistudio.google.com/apikey) at the hidden prompt. The key stays in the server process environment. API quotas and charges may apply. For local explanations without Gemini, omit `--ai` and leave GEMINI_API_KEY unset. On Windows use Python 3.12 in a virtual environment, install with `python -m pip install -r requirements.txt` and run `python run.py`.

Open http://127.0.0.1:8000 if the browser does not open automatically. Keep Terminal open. Ctrl+C stops the server. Keep it on localhost. The ZIP starts with an empty field history.

## Bring over saved V3 fields (optional)

Stop both servers. Before launching V3.1 for the first time, copy only `fields.sqlite` from the old Fieldwise-v3 folder into Fieldwise-v3.2. Keep the original as a backup. The two versions use the same database schema. Avoid overwriting any existing database. Leave the old virtual environment and Python files behind.

## Try the new chat

Ask “What’s the expected rainfall today?” followed by “And tomorrow?” and “In litres?”. The first window begins at the current IST hour and ends at midnight. Tomorrow covers the whole next calendar day. The rolling 48-hour forecast can also include part of the day after tomorrow. A forecast cannot establish actual rainfall at the field.

Ask “How much water does my crop need today?” followed by “How did you calculate that?” to see the reference ET and crop coefficient. Use Clear chat to reset context.

## Walkthrough

1. Choose Dry demo. Check the dose, litres and run time. Ask “How long should I pump?” in the assistant. The daily advisory summarizes the active field.
2. Compare the drier, central and wetter estimates. Switch between forecast, half rain, rain 12 hours late and no rain. Try Rain demo and ask “What if it doesn't rain?” A wait recommendation lasts only until the next review.
3. Log an actual watering with its start time, duration and gross depth. Check the history. An event in the current hour can cause an inspection warning. Remove mistakes before relying on the estimate.
4. Use New field for live weather. Review all prefilled values, especially coordinates, sowing date, root depth, flow and efficiency. Enter measured volumetric moisture when available. Otherwise automatic setup estimates starting moisture using seven days of weather and modeled soil data. Record prior irrigation accurately. Use a separate profile if changing system efficiency.

## What determines the result

Open-Meteo supplies live weather by location. The demos use simulated inputs. The engine uses pyfao56 reference evapotranspiration, temperature-based growth stages, crop coefficients and a three-layer hourly water balance. Gross mm × acres × 4046.856 gives litres. Run time uses total field flow in litres/hour. The model applies the profile efficiency and spreads water across hourly periods. Method labels alone do not estimate efficiency.

The planner compares gross doses in 0.5 mm steps plus the upper limit, bounded by 50 mm, 12 hours of pump operation and modeled refill space. It first minimizes accumulated moisture shortfall below the stress threshold over 12 hours in the drier no-rain case, then over 48 hours in the central forecast. It selects the smallest tied dose. Cost is informational. The other scenarios show sensitivity. They have no assigned probabilities.

Check the field when prompted. Forecast rain and grid moisture cannot establish rainfall or water retained on a specific acre. Verify with a field rain gauge and representative root-zone measurements. Soil intake, growth stages, rooting depth, moisture ranges and efficiency need local calibration. The hourly calculation approximates start timing and spatial variation. Reassess within 12 hours and after rain or irrigation. Never treat an inspection warning as a zero-water prescription.

## Assistant and daily advisory

No trained irrigation predictor, Kaggle dataset or model weights are required. The default model is `gemini-3.5-flash-lite` with a 60-second request timeout. With a key, Gemini answers open-ended farming questions using calculated field facts and general agricultural knowledge. The local topic matcher is only used for fallback and to attach the authoritative plan to operational questions. Daily advisory retains the checked template. General AI answers may contain errors; field-specific numerical claims are prompted to use supplied facts but are not independently verified. The irrigation engine is unchanged. GEMINI_MODEL overrides the default model if needed.

Live weather requests send location to Open-Meteo. When Gemini is enabled the app sends the question, up to four preceding questions and topic labels, and relevant field facts to Google. Keep personal information out of questions. The on-screen briefing works independently of push. Chat context resets on refresh or switching fields. The server keeps a limited in-memory reply cache until restart.

Optional Firebase web push requires firebase-admin installed in the virtual environment, firebase-web.json containing Firebase web configuration and vapidKey, and GOOGLE_APPLICATION_CREDENTIALS pointing to a private service account file outside this folder. Enable alerts in a supported browser. With the server running and a live field active, it checks once per minute from 07:00 IST for one successful daily send. Firebase receives the notification with field name and advisory.

## Developer checks

Run `.venv/bin/python -m unittest -v`. To rebuild the frontend after editing app.jsx, run `npm ci` and `sh build.sh`. Tests simulate Gemini responses. Live Gemini, Firebase push, native macOS installation and field accuracy require separate validation.

## Scientific references (Phase 1)

Open **How it works → Scientific references** to inspect the active field.
Visit [the catalog API](http://127.0.0.1:8000/api/references) to see defaults for new fields.
The server builds a separate, disposable SQLite catalog in `fieldwise-reference.sqlite`
from `references.sql` at startup. The engine reads its rows into memory. Keep field
observations in `fields.sqlite`. Direct edits to the generated catalog do not persist.

- [FAO-56 Table 12](https://www.fao.org/4/x0490e/x0490e0b.htm) supplies group initial
  and crop mid-season coefficients. The end coefficients are scenario choices
  within the published ranges. Maize means field grain maize and wheat uses spring wheat.
- [FAO-56 Table 22](https://www.fao.org/4/x0490e/x0490e0e.htm) gives depletion
  fractions at approximately 5 mm/day and root depth ranges. The app keeps the
  fractions fixed, shows the ranges for comparison and uses the entered mature depth.
- [IAEA TCS-30 Table 1.1](https://www-pub.iaea.org/MTCD/Publications/PDF/TCS-30_web.pdf#page=13)
  supplies typical field capacity and wilting point in volume fractions, multiplied
  by 100 for VWC percent. New profiles use 27/12 for loam, 20/8 for sandy loam and
  32/14 for clay loam. Unversioned v3.2 profiles retain 27/12, 21/9 and 34/19
  respectively for initialisation, replay and planning. Their saved rows stay intact.

Thermal curves, infiltration, drainage and saturation remain uncalibrated assumptions.
Published defaults do not establish local prediction accuracy. Keep existing revisions
immutable when introducing future parameter sets. Run `python -m unittest -v` to check them.

## Independent validation (Phase 2)

The offline benchmark replays one measured USDA research maize plot (LIRF E42 FF,
Greeley, Colorado, 2023), using the files in `validation_data/lirf2023`.
See [dataset provenance and units](validation_data/lirf2023/README.md).
No ML, Gemini, Open-Meteo, network download, or manually entered observations
are needed to run it.

```sh
.venv/bin/python validation.py --json validation-report.json --csv validation-report.csv
.venv/bin/python -m unittest -v
```

The CLI creates/updates a separate `validation.sqlite` with a run ID and complete
JSON report. The ID hashes the configuration, dataset, model source and relevant
package versions. Report files are optional; each CSV row is one day. With the
server running, GET `/api/validation` computes the same report directly from bundled
data and exposes the daily series and metrics for the Phase 3 dashboard.

### Method

Fieldwise's own daily short-reference ET, growing degree days, crop curve,
root growth and three-layer hourly soil balance are reused. The historical weather
is measured. Reported irrigation, rain and daily potential uptake are evenly
distributed across 24 hours because actual timing is unavailable. Growth start
and day-end measurement timing are assumptions. Generic Sandy loam is an
uncalibrated soil proxy. Root depth maximum is the source's 105 cm. The daily
comparison uses a fixed 0–105 cm depth so observation and simulation describe
the same volume over the season. Measured depth points represent nearest-depth
intervals. The first observed profile initializes the simulation; only later
measurements are scored, with no resetting or fitting.

MAE, RMSE and signed bias are in volumetric moisture percentage points (pp).
Positive bias means overestimation. MAPE is relative percent error, undefined
if any actual value is zero. NSE compares squared errors with the mean of the
observations; it is undefined for constant observations. The same metrics are
calculated for a fixed-initial-moisture baseline. Dates without measurements
remain unscored, with null observed values. There are 34 profiles and 33 scored
comparisons. This is a retrospective soil-water simulation check for one plot,
not a measurement of irrigation decision accuracy or Indian field performance.
No numerical pass threshold is asserted. Actual irrigation is input to the
replay and is not treated as an optimal irrigation recommendation target.

Generated reports and databases are local artifacts; the dataset and source
code are tracked. Run the benchmark again after any engine change.
