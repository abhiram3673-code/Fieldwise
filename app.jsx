import React, { useState, useEffect } from "react";
import { createRoot } from "react-dom/client";
import {
  Sprout,
  Droplets,
  CloudRain,
  Wind,
  Sun,
  RefreshCw,
  Plus,
  Bell,
  X,
  ArrowUpRight,
  Leaf,
  MapPin,
  Activity,
  History,
  BookOpen,
  Check,
  ChevronDown,
  Waves,
  Clock3,
} from "lucide-react";
const fmt = (x, k = 1) => Number(x).toFixed(k),
  litres = (x) => x.toLocaleString("en-IN");
async function api(path, method = "GET", v) {
  const r = await fetch("/api/" + path, {
    method,
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(v),
  });
  const d = await r.json();
  if (!r.ok)
    throw Error(
      typeof d.detail === "string"
        ? d.detail
        : d.detail?.[0]?.msg || "Check your inputs.",
    );
  return d;
}
function Landscape() {
  return (
    <svg
      className="art"
      viewBox="0 0 640 260"
      preserveAspectRatio="xMaxYMax slice"
      aria-hidden="true"
    >
      <defs>
        <linearGradient id="sky" x2="1" y2="0">
          <stop stopColor="#103e33" />
          <stop offset="1" stopColor="#348370" />
        </linearGradient>
        <linearGradient id="fade">
          <stop stopColor="#103e33" />
          <stop offset=".58" stopColor="#103e33" stopOpacity="0" />
        </linearGradient>
        <clipPath id="farm">
          <path d="M0 260Q245 145 640 131V260Z" />
        </clipPath>
      </defs>
      <path fill="url(#sky)" d="M0 0H640V260H0Z" />
      <circle cx="469" cy="89" r="53" fill="#f9dc8e" />
      <path fill="#559782" d="M0 130Q160 68 288 112T505 93T640 86V260H0" />
      <path fill="#85ad78" d="M0 93Q210 58 408 140Q538 85 640 102V260H0" />
      {[500, 517, 550, 602, 612, 627, 359, 342].map((x, i) => (
        <g key={x} fill="#155746">
          <ellipse
            cx={x}
            cy={123 - (x - 500) * 0.07}
            rx={5 + (i % 3)}
            ry={15 + (i % 4) * 5}
          />
          <rect x={x - 1} y="120" width="2" height="32" />
        </g>
      ))}
      <path fill="#33775c" d="M0 119Q285 94 640 187V260H0" />
      <g clipPath="url(#farm)">
        <rect width="640" height="260" fill="#b6cf6c" />
        {Array.from({ length: 15 }, (_, i) => (
          <path
            key={i}
            fill="#699d55"
            d={
              "M" +
              (i * 55 - 150) +
              " 262 Q" +
              (190 + i * 24) +
              " 171 645 " +
              (121 + i * 2) +
              " Q" +
              (190 + i * 24) +
              " 177 " +
              (i * 55 - 120) +
              " 262"
            }
          />
        ))}
      </g>
      <path fill="#246249" d="M0 178Q300 118 640 245V260H0" />
      {Array.from({ length: 10 }, (_, i) => (
        <path
          key={i}
          d={"M" + (570 - i * 47) + " 270 Q" + (380 - i * 30) + " 169 0 173"}
          stroke="#154b3c"
          strokeWidth="13"
          fill="none"
        />
      ))}
      <path fill="url(#fade)" d="M0 0H640V260H0Z" />
    </svg>
  );
}
function Chart({ d, scenario }) {
  const [idx, set] = useState(24);
  const [hist, H] = useState(false);
  const past = [...d.history, [d.time, d.moisture]],
    lines = hist ? [past.map((r) => r[1])] : [scenario.line, scenario.planned];
  const vals = [...lines.flat(), d.trigger],
    lo = Math.floor(Math.min(...vals) - 0.4),
    hi = Math.ceil(Math.max(...vals) + 0.5);
  const x = (i) => 43 + (i * 570) / (lines[0].length - 1),
    y = (v) => 18 + ((hi - v) * 158) / (hi - lo),
    points = (a) => a.map((v, i) => x(i) + "," + y(v)).join(" ");
  const i = Math.min(idx, lines[0].length - 1);
  return (
    <section className="panel chart">
      <div className="row">
        <h2>Root-zone moisture</h2>
        <div className="switch">
          <button className={!hist ? "on" : ""} onClick={() => H(false)}>
            48 hours
          </button>
          <button
            disabled={past.length < 2}
            onClick={() => H(true)}
            className={hist ? "on" : ""}
          >
            History
          </button>
        </div>
      </div>
      <div className="legend">
        <span>{hist ? "Daily estimate" : "No extra water"}</span>
        {!hist && (
          <>
            <span>With plan</span>
          </>
        )}
        <span className="gold">Stress threshold</span>
      </div>
      <svg
        viewBox="0 0 634 211"
        role="img"
        aria-label="Estimated volumetric water content over time"
        onPointerMove={(e) => {
          let a = e.currentTarget.getBoundingClientRect();
          set(
            Math.min(
              lines[0].length - 1,
              Math.max(
                0,
                Math.round(
                  ((((e.clientX - a.left) / a.width) * 634 - 43) / 570) *
                    (lines[0].length - 1),
                ),
              ),
            ),
          );
        }}
      >
        {[0, 1, 2, 3, 4].map((j) => {
          let v = lo + ((hi - lo) * j) / 4;
          return (
            <g key={j}>
              <text y={y(v) + 4} x="0">
                {fmt(v)}%
              </text>
              <path d={"M43 " + y(v) + "H613"} stroke="#e5eae6" />
            </g>
          );
        })}
        <path
          d={"M43 " + y(d.trigger) + "H613"}
          stroke="#ca8c34"
          strokeWidth="1.6"
          strokeDasharray="5 4"
        />
        {lines.map((a, j) => (
          <polyline
            key={j}
            points={points(a)}
            stroke={j ? "#138362" : "#437cb9"}
            strokeWidth="3"
            fill="none"
            strokeDasharray={j && d.depth === 0 ? "6 6" : ""}
          />
        ))}
        <path
          d={"M" + x(i) + " 16V176"}
          stroke="#9baea6"
          strokeDasharray="3 3"
        />
        {lines.map((a, j) => (
          <circle
            key={j}
            cx={x(i)}
            cy={y(a[i])}
            r="5"
            fill={j ? "#138362" : "#437cb9"}
            stroke="white"
            strokeWidth="2"
          />
        ))}
        {(hist ? [0, past.length - 1] : [0, 12, 24, 36, 48]).map((j) => (
          <text
            key={j}
            x={x(j)}
            y="202"
            textAnchor={hist ? (j ? "end" : "start") : "middle"}
          >
            {hist ? past[j][0].slice(5, 10) : j ? "+" + j + "h" : "Now"}
          </text>
        ))}
      </svg>
      <div className="foot">
        {hist ? past[i][0].replace("T", " ").slice(0, 16) : "+" + i + " h"} ·{" "}
        {fmt(lines[0][i], 2)}%{" "}
        {hist
          ? "estimated"
          : "without extra water  /  " + fmt(lines[1][i], 2) + "% with plan"}
      </div>
    </section>
  );
}
function Form({ p, run, soils }) {
  const [setup, A] = useState(p.setup),
    [last, L] = useState(p.last);
  const [soil, S] = useState(p.soil);
  const field = (key, label, min, max, type = "number") => (
    <label>
      {label}
      <input
        name={key}
        type={type}
        required
        min={min}
        max={max}
        step="any"
        defaultValue={p[key]}
      />
    </label>
  );
  const select = (key, label, a, change) => (
    <label>
      {label}
      <select name={key} onChange={change} defaultValue={p[key]}>
        {a.map((v) => (
          <option key={v}>{v}</option>
        ))}
      </select>
    </label>
  );
  return (
    <form
      onSubmit={(e) => {
        e.preventDefault();
        run(Object.fromEntries(new FormData(e.target)));
      }}
    >
      <p>Save a new field or season. Tracking starts now. All times use IST.</p>
      <div className="form">
        {field("name", "Field name", null, null, "text")}
        {select("mode", "Weather", ["Live", "Dry demo", "Rain demo"])}
        {field("lat", "Latitude · India", 6, 38)}
        {field("lon", "Longitude · India", 68, 98)}
        {select("crop", "Crop", ["Tomato", "Maize", "Wheat"])}
        {field("sown", "Sowing date", null, null, "date")}
        {select("soil", "Soil", Object.keys(soils), (e) =>
          S(e.target.value),
        )}
        {select(
          "setup",
          "Starting moisture",
          ["Automatic", "Measured", "After drainage"],
          (e) => A(e.target.value),
        )}
        {setup === "Measured" &&
          field(
            "initial",
            "Measured VWC % · max " + soils[soil].fc,
            1,
            soils[soil].fc,
          )}
        {setup === "Automatic" && (
          <>
            {select("observation", "Soil feels", [
              "Unsure",
              "Dry",
              "Moist",
              "Saturated",
            ])}
            <label>
              Last watering · mm
              <input
                type="number"
                min="0"
                max="300"
                name="last"
                step="any"
                value={last}
                onChange={(e) => L(e.target.value)}
                required
              />
            </label>
            {Number(last) > 0 && field("ago", "Started hours ago", 1, 168)}
          </>
        )}
        {field("acres", "Area · acres", 0.001, 10000)}
        {field("root", "Root depth · cm", 10, 200)}
        {field("efficiency", "Efficiency · %", 20, 100)}
        {field("cost", "Pumping cost · ₹/m³", 0, 1000)}
        {select("method", "Watering method", ["Drip", "Sprinkler", "Surface"])}
        {field("flow", "Total pump output · L/hour", 1, 10000000)}
        {setup === "Automatic" &&
          Number(last) > 0 &&
          field("duration", "Last run · whole hours", 1, 48)}{" "}
      </div>
      <p>
        {setup === "Automatic"
          ? "Automatic setup replays seven days of weather. Leave watering at zero if unknown. Soil observations adjust the estimate."
          : setup === "Measured"
            ? "Enter current water content as a percentage of soil volume."
            : "Use only after a thorough soaking and free drainage. Starts all layers at field capacity."}{" "}
        Use mature root depth. Confirm the actual pump flow across this field
        and the efficiency of your method. Defaults are examples.
      </p>
      <button className="primary">Save field and calculate</button>
    </form>
  );
}
function References({ d, data }) {
  const { crop, soil, root, revision } = d.profile;
  const c = data.crops[crop], s = data.soils[soil], h = data.hydraulic[soil];
  const g = data.growth[crop];
  const sources = new Set([c.kc_source, c.root_source, s.source, g.source, h.source]);
  return (
    <section className="references">
      <h3>Scientific references · {revision}</h3>
      {revision === "legacy" && <p>This field keeps its original moisture limits. Create a new field to use the IAEA defaults.</p>}
      <p><b>{c.variety}</b> · Initial, mid-season and end coefficients are {c.kc_initial}, {c.kc_mid} and {c.kc_end}. The chosen end value falls within {c.end_low}–{c.end_high}.</p>
      <p>Typical maximum root depth is {c.root_min_cm}–{c.root_max_cm} cm. Your setting is {root} cm.
        {(root < c.root_min_cm || root > c.root_max_cm) && " Check this setting against local rooting conditions."}</p>
      <p><b>{soil}</b> · Field capacity {s.fc}% and wilting point {s.wp}% by volume. Stress threshold = {s.fc} − ({s.fc} − {s.wp}) × {c.depletion} = {fmt(d.trigger, 2)}%.</p>
      <p><b>Model assumptions</b> · Base {g.base_c} °C, growth breakpoints {[g.g1,g.g2,g.g3,g.g4].join(", ")} degree-days, intake {h.intake_mm_h} mm/h, base hourly drainage {fmt(h.drainage * 100,0)}% of excess and saturation {h.saturation}%.</p>
      {[...sources].map(id => {
        const source = data.sources[id];
        return <p key={id}><a href={source.url} target="_blank" rel="noreferrer">{source.title}</a> · {source.scope}</p>;
      })}
    </section>
  );
}

function Details({ d, data }) {
  return (
    <>
      <h3>Crop demand</h3>
      <p>
        Open-Meteo supplies hourly weather in live mode. Daily short-grass
        Penman–Monteith ET₀ × crop coefficient gives demand under standard
        conditions.
      </p>
      <p>
        {fmt(d.current.et0, 2)} mm × {fmt(d.current.kc, 3)} ={" "}
        <b>{fmt(d.current.etc, 2)} mm today</b>. Accumulated heat since sowing
        is {fmt(d.current.gdd)} degree-days.
      </p>
      <h3>Water balance</h3>
      <p>
        Field capacity {d.fc}% · stress threshold {fmt(d.trigger)}% · wilting
        point {d.wp}%. The model starts at {fmt(d.initial, 2)}% on{" "}
        {d.initialTime.slice(0, 16).replace("T", " ")}. It adds rain and logged
        irrigation, drains excess and subtracts estimated water use.
      </p>
      <p>
        Over the next 48 hours, estimated moisture without extra water ranges
        from {fmt(Math.min(...d.baseline), 2)}% to{" "}
        {fmt(Math.max(...d.baseline), 2)}%.
      </p>
      <References d={d} data={data} />
      <h3>How the planner chooses</h3>
      <p>
        It tests pump runs up to 12 hours or 50 mm. First it minimizes stress in
        the drier no-rain case for 12 hours, then in the central forecast over
        48 hours. It chooses the smallest equally effective dose. Costs are
        informational.
      </p>
      <p>
        Three starting profiles use the initial estimate and offsets of ±
        {d.spread} percentage points. Each is replayed against four rain
        patterns. These are sensitivity checks, with no assigned probabilities.
        Check a real field before relying on any example.
      </p>
    </>
  );
}
function Guide({ d }) {
  const [brief, B] = useState(null),
    [messages, M] = useState([]),
    [q, Q] = useState(""),
    [waiting, W] = useState(false);
  const send = (question) =>
    api("assistant/" + d.id, "POST", {
      question,
      version: d.version,
      history: question
        ? messages
            .filter((m) => m.topic)
            .slice(-4)
            .map((m) => ({ question: m.q, topic: m.topic }))
        : [],
    });
  useEffect(() => {
    let active = true;
    send("")
      .then((x) => {
        if (active) B(x);
      })
      .catch((e) => {
        if (active) B({ mode: "Refresh needed", text: e.message });
      });
    return () => {
      active = false;
    };
  }, [d.version]);
  async function ask(v) {
    if (!v.trim() || waiting) return;
    W(true);
    Q("");
    try {
      const a = await send(v.trim());
      M((m) => [...m.slice(-3), { q: v.trim(), ...a }]);
    } catch (e) {
      M((m) => [...m, { q: v, mode: "Unavailable", text: e.message }]);
    } finally {
      W(false);
    }
  }
  return (
    <section className="panel assistant">
      <div className="row">
        <h2>
          <Sprout /> Daily advisory
        </h2>
        <span>
          {d.time.slice(0, 10)} · {brief?.mode || "Preparing…"}
        </span>
      </div>
      <p>{brief?.text || d.action}</p>
      <hr />
      <div className="row">
        <h2>Ask Fieldwise</h2>
        {messages.length > 0 && (
          <button disabled={waiting} onClick={() => M([])}>
            Clear chat
          </button>
        )}
      </div>
      {messages.slice(-4).map((m, i) => (
        <div key={i} className="conversation">
          <b>{m.q}</b>
          <p>{m.text}</p>
          <span>{m.mode}</span>
        </div>
      ))}
      <div className="prompts">
        {[
          "Rainfall today?",
          "Why this plan?",
          "What if rain fails?",
          "How long should I pump?",
          "How much will it cost?",
        ].map((x) => (
          <button key={x} disabled={waiting} onClick={() => ask(x)}>
            {x}
          </button>
        ))}
      </div>
      <form
        onSubmit={(e) => {
          e.preventDefault();
          ask(q);
        }}
      >
        <input
          aria-label="Field question"
          placeholder="Ask about this field…"
          maxLength={500}
          value={q}
          onChange={(e) => Q(e.target.value)}
        />
        <button disabled={waiting || !q.trim()}>
          {waiting ? "Thinking…" : "Ask"}
        </button>
      </form>
      <span>
        {d.ai
          ? "Gemini can use field facts and the last four questions. Avoid personal details."
          : "Local guide active. Add a Gemini key on the server to enable AI."}{" "}
        Chat resets when the field data refreshes.
      </span>
    </section>
  );
}
function Forecast({ d }) {
  const [index, set] = useState(0),
    [level, setLevel] = useState(1),
    group = d.groups[level],
    scenario = group.scenarios[index];
  return (
    <>
      <section className="panel cases">
        <div className="row">
          <h2>What if the rain changes?</h2>
          <span>Next 48 hours · IST</span>
        </div>
        <p>
          Choose a forecast to compare the same plan. Each card shows when
          stress begins without extra watering.
        </p>
        <div className="prompts">
          {d.groups.map((g, j) => (
            <button
              key={j}
              aria-pressed={level === j}
              onClick={() => setLevel(j)}
            >
              {g.label} · {fmt(g.moisture)}%
            </button>
          ))}
        </div>
        <div className="choices">
          {group.scenarios.map((r, i) => (
            <button key={i} aria-pressed={i === index} onClick={() => set(i)}>
              <b>{r.label}</b>
              <strong>{fmt(r.total)} mm</strong>
              <span>
                {r.stress === null
                  ? "No stress"
                  : r.stress === 0
                    ? "Stress now"
                    : "Stress in " + r.stress + " h"}
              </span>
            </button>
          ))}
        </div>
        <p>
          With the plan ·{" "}
          {scenario.check === null
            ? "Above the threshold for all 48 projected hours"
            : "Below threshold at hour " + (scenario.check + 1)}
          . These are sensitivity checks across 12 combinations.
        </p>
      </section>
      <div className="split">
        <Chart d={d} scenario={scenario} />
        <section className="panel">
          <h2>Soil profile</h2>
          <p>{d.source}</p>
          {d.layers.map((v, i) => (
            <div className="layer" key={i}>
              <div className="row">
                <span>
                  {fmt((i * d.profile.root) / 3)}–
                  {fmt(((i + 1) * d.profile.root) / 3)} cm
                </span>
                <b>{fmt(v)}%</b>
              </div>
              <div className="meter">
                <div style={{ width: Math.min(100, (v / d.fc) * 100) + "%" }} />
              </div>
            </div>
          ))}
          <span>Bars show storage relative to field capacity ({d.fc}%).</span>
          <p>
            Active roots {fmt(d.current.depth)} cm · Mature roots{" "}
            {d.profile.root} cm
          </p>
        </section>
      </div>
    </>
  );
}
function App() {
  const [meta, M] = useState(),
    [d, D] = useState(),
    [busy, B] = useState(true),
    [err, E] = useState(""),
    [modal, O] = useState("");
  async function load(task, refresh = false) {
    B(true);
    E("");
    try {
      if (task) await task();
      O("");
      D(null);
      const m = await api("fields");
      M(m);
      D(await api("advice?refresh=" + refresh));
    } catch (e) {
      E(e.message);
    } finally {
      B(false);
    }
  }
  useEffect(() => {
    load();
    let a = setInterval(() => {
      if (!document.querySelector("dialog[open]")) load();
    }, 3600000);
    return () => clearInterval(a);
  }, []);
  const p = d?.profile || meta?.profile,
    c = d?.current,
    rain = d?.rain.reduce((a, b) => a + b, 0),
    open = (t) => {
      O(t);
      E("");
    };
  const demo = (mode) =>
    load(() =>
      api("fields", "POST", {
        name: mode,
        mode,
        setup: "Measured",
        initial: 22.7,
      }),
    );
  const buttons = (
    <div className="group">
      <button onClick={() => demo("Dry demo")}>Dry demo</button>
      <button onClick={() => demo("Rain demo")}>Rain demo</button>
    </div>
  );
  return (
    <>
      <header>
        <nav>
          <div className="brand">
            <i>
              <Sprout size={23} />
            </i>
            Fieldwise 3.2
          </div>
          <div className="group">
            {meta && (
              <select
                aria-label="Active field"
                value={meta.active}
                onChange={(e) =>
                  load(() => api("select/" + e.target.value, "POST"))
                }
              >
                {meta.fields.map((f) => (
                  <option key={f.id} value={f.id}>
                    {f.name} · {f.id}
                  </option>
                ))}
              </select>
            )}
            <button disabled={!p} onClick={() => open("New field")}>
              <Plus />
              New field
            </button>
            <button aria-label="Alerts" onClick={() => open("Daily alerts")}>
              <Bell />
            </button>
          </div>
        </nav>
      </header>
      <main>
        <div className="row title">
          <div>
            <h1>Irrigation overview</h1>
            {p && (
              <div className="sub">
                <MapPin />
                {p.lat}° N, {p.lon}° E <b>·</b> {p.acres} ac <b>·</b> {p.crop}{" "}
                <b>·</b> {p.soil}
              </div>
            )}
          </div>
          <div className="group">
            {d && (
              <span className="source">
                {p.mode === "Live" ? "Open-Meteo" : p.mode} ·{" "}
                {d.time.slice(11, 16)} IST
              </span>
            )}
            <button
              disabled={busy}
              onClick={() => load(null, true)}
              aria-label="Refresh"
            >
              <RefreshCw />
            </button>
          </div>
        </div>
        {busy && (
          <div className="panel">Calculating your 48-hour forecast…</div>
        )}
        {err && !modal && (
          <div className="panel">
            <p>{err}</p>
            {p && buttons}
          </div>
        )}
        {d && !busy && (
          <>
            <div className="hero">
              <Landscape />
              <div className="copy">
                <div className="kicker">
                  <Droplets />{" "}
                  {p.mode === "Live"
                    ? "Today’s advisory"
                    : "Simulated field · " + p.mode}
                </div>
                <h1>{d.action} </h1>
                <p>
                  {d.depth ? (
                    <>
                      <strong>{litres(d.litres)} litres</strong> across{" "}
                      {p.acres} acre{p.acres === 1 ? "" : "s"} at {p.efficiency}
                      % efficiency. Run for {d.minutes} minutes at {p.flow} L/h.
                      Estimated pumping cost ₹{fmt(d.price, 0)}.
                    </>
                  ) : d.urgent ? (
                    "Review the warning below before watering."
                  ) : (
                    "The model indicates sufficient water for 12 hours even without rain. Verify field conditions."
                  )}
                </p>
                <div className="group">
                  <button
                    className="lime"
                    onClick={() => open("Irrigation log")}
                  >
                    <Plus />
                    Log irrigation
                  </button>
                  <button
                    className="link"
                    onClick={() => open("How this works")}
                  >
                    How it works <ArrowUpRight />
                  </button>
                </div>
              </div>
            </div>
            {d.risk.map((v) => (
              <div className="warn" key={v}>
                {v}
              </div>
            ))}
            <div className="tiles">
              {[
                [
                  Droplets,
                  "Soil moisture",
                  fmt(d.moisture),
                  "%",
                  "Estimated · " + fmt(c.depth) + " cm roots",
                ],
                [
                  Leaf,
                  "Crop demand",
                  fmt(c.etc),
                  "mm",
                  "Today · Kc " + fmt(c.kc, 2),
                ],
                [CloudRain, "Expected rain", fmt(rain), "mm", "Next 48 hours"],
                [
                  Sprout,
                  "Growth stage",
                  d.stage,
                  "",
                  fmt(c.gdd, 0) + " growing degree days",
                ],
              ].map(([Icon, l, v, u, b]) => (
                <div className="panel tile" key={l}>
                  <div>
                    <Icon />
                    {l}
                  </div>
                  <strong>
                    {v} <small>{u}</small>
                  </strong>
                  <span>{b}</span>
                </div>
              ))}
            </div>
            <Guide key={d.version} d={d} />
            <Forecast key={"f" + d.version} d={d} />
            <div className="split">
              <section className="panel">
                <h2>Water movement</h2>
                <p>Forecast with the recommended plan over the next 48 hours</p>
                <div className="weather">
                  {[
                    [rain, "Rain"],
                    [d.runoff, "Runoff"],
                    [d.drain, "Deep drainage"],
                    [d.rate, "Intake limit"],
                  ].map(([a, l]) => (
                    <div key={l}>
                      <b>
                        {fmt(a)} {l === "Intake limit" ? "mm/h" : "mm"}
                      </b>
                      <span>{l}</span>
                    </div>
                  ))}
                </div>
                <p>Rain over the previous 24 hours · {fmt(d.past)} mm</p>
                <span>
                  Logged irrigation enters the balance during its recorded hour.
                  Moisture shows the start of the hour.
                </span>
              </section>
              <section className="panel side">
                <h2>Watering schedule</h2>
                <p>
                  {p.method} · {litres(p.flow)} L/hour
                </p>
                <strong>
                  {d.urgent ? "Inspect first" : d.minutes + " min"}
                </strong>
                <p>
                  {litres(d.litres)} L additional water · ₹{fmt(d.price, 2)}{" "}
                  estimated cost
                </p>
                <button className="flat" onClick={() => open("How this works")}>
                  Calculation details <ArrowUpRight />
                </button>
              </section>{" "}
            </div>
            <div className="split">
              <section className="panel">
                <h2>Weather this hour</h2>
                <div className="weather">
                  {[
                    [Sun, fmt(c.temp) + " °C", "Temperature"],
                    [Droplets, fmt(c.humidity, 0) + "%", "Humidity"],
                    [Wind, fmt(c.wind) + " m/s", "Wind at 10 m"],
                    [Sun, fmt(c.solar, 0) + " W/m²", "Sunlight"],
                  ].map(([I, t, l]) => (
                    <div key={l}>
                      <I />
                      <b>{t}</b>
                      <span>{l}</span>
                    </div>
                  ))}
                </div>
              </section>
              <section className="panel">
                <div className="row">
                  <h2>Irrigation log</h2>
                  <button
                    className="flat"
                    onClick={() => open("Irrigation log")}
                  >
                    Open <ArrowUpRight />
                  </button>
                </div>
                <p>
                  {d.logs.length
                    ? fmt(d.logs[0][1]) +
                      " mm · " +
                      d.logs[0][0].slice(0, 16).replace("T", " ")
                    : "No applications recorded. Log the water actually applied to update the balance."}
                </p>
              </section>
            </div>
            <footer>
              <p>
                Prototype · Check field conditions before use. Weather by{" "}
                <a href="https://open-meteo.com/">Open-Meteo</a>.
              </p>
              {buttons}
            </footer>
          </>
        )}
      </main>
      {modal && (
        <div className="overlay" onClick={() => O("")}>
          <dialog open onClick={(e) => e.stopPropagation()}>
            <div className="row">
              <h2>{modal}</h2>
              <button aria-label="Close" onClick={() => O("")}>
                <X />
              </button>
            </div>
            {modal === "New field" && (
              <Form
                soils={meta.new_soils}
                p={{
                  ...p,
                  mode: "Live",
                  setup: "Automatic",
                  last: 0,
                  observation: "Unsure",
                }}
                run={(v) => load(() => api("fields", "POST", v))}
              />
            )}
            {modal === "How this works" && <Details d={d} data={meta.reference} />}
            {modal === "Daily alerts" && (
              <>
                <p>
                  Send the active live field’s advisory once daily from 7 am IST
                  while the server is running. Demo fields are excluded.
                </p>
                {meta?.firebase ? (
                  <button
                    onClick={() =>
                      load(async () => {
                        let token = meta.subscribed
                          ? ""
                          : await (
                              await import("/static/alerts.js")
                            ).subscribe(meta.firebase);
                        await api("alerts", "POST", token);
                      })
                    }
                  >
                    {meta.subscribed ? "Disable alerts" : "Enable alerts"}
                  </button>
                ) : (
                  <p>
                    Firebase is not configured. Add your Firebase web settings
                    and server credentials as described in README.md.
                  </p>
                )}
              </>
            )}
            {modal === "Irrigation log" && (
              <>
                <p>
                  Enter total irrigation depth and the actual start time in IST.
                  An ongoing run includes its remaining scheduled water.
                </p>
                <form
                  onSubmit={(e) => {
                    e.preventDefault();
                    const body = Object.fromEntries(new FormData(e.target));
                    load(() => api("log/" + d.id, "POST", body));
                  }}
                >
                  <div className="form">
                    <label>
                      Start · IST
                      <input
                        type="datetime-local"
                        name="start"
                        required
                        min={d.initialTime.slice(0, 16)}
                        defaultValue={d.time.slice(0, 16)}
                      />
                    </label>
                    <label>
                      Duration · minutes
                      <input
                        type="number"
                        name="minutes"
                        min="1"
                        max="1440"
                        required
                        defaultValue={Math.max(1, Math.round(d.minutes || 60))}
                      />
                    </label>
                    <label>
                      Depth · mm
                      <input
                        type="number"
                        name="mm"
                        min=".001"
                        max="300"
                        step="any"
                        defaultValue={d.depth || ""}
                        required
                      />
                    </label>
                    <label>
                      Method
                      <select name="method" defaultValue={d.profile.method}>
                        {["Drip", "Sprinkler", "Surface"].map((a) => (
                          <option key={a}>{a}</option>
                        ))}
                      </select>
                    </label>
                  </div>
                  <p>
                    All entries use the field efficiency of{" "}
                    {d.profile.efficiency}%.
                  </p>
                  <button disabled={busy} className="primary">
                    Record irrigation
                  </button>
                </form>
                {d.logs.map(([t, m, duration, method, id]) => (
                  <p className="row" key={id}>
                    {t.slice(0, 16).replace("T", " ")} · {fmt(m)} mm ·{" "}
                    {duration} min · {method}
                    <button
                      onClick={() => {
                        if (confirm("Remove this event?"))
                          load(() => api("log/" + d.id + "/" + id, "DELETE"));
                      }}
                    >
                      Remove
                    </button>
                  </p>
                ))}
              </>
            )}
            {err && <p className="warn">{err}</p>}
          </dialog>
        </div>
      )}
    </>
  );
}
createRoot(document.getElementById("root")).render(<App />);
