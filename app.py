import sqlite3, os, json, time, threading, logging
from contextlib import asynccontextmanager, contextmanager
from assistant import explain
from pydantic import BaseModel, Field
from datetime import timedelta
import hashlib
from fastapi import FastAPI, HTTPException, Body
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, Response
from engine import clock, weather, advise, Profile, datetime, Path, soils, initialize

from references import CURRENT, catalog

lock = threading.RLock()


@contextmanager
def db():
    con = sqlite3.connect("fields.sqlite")
    con.row_factory = sqlite3.Row
    try:
        with con:
            yield con
    finally:
        con.close()


with db() as c:
    c.executescript("""
    CREATE TABLE IF NOT EXISTS fields(id INTEGER PRIMARY KEY, profile TEXT, start TEXT);
    CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY,field INTEGER,t TEXT,mm REAL,minutes INTEGER,method TEXT);
    CREATE TABLE IF NOT EXISTS balance(field INTEGER,t TEXT,v REAL,depth REAL, PRIMARY KEY(field,t));
    CREATE TABLE IF NOT EXISTS settings(k TEXT PRIMARY KEY,v TEXT);
    """)
    if not c.execute("SELECT 1 FROM fields").fetchone():
        c.execute(
            "INSERT INTO fields(profile,start) VALUES(?,?)",
            (Profile().model_dump_json(), clock().isoformat()),
        )
        c.execute("INSERT INTO settings VALUES('active','1')")


def setting(c, key):
    r = c.execute("SELECT v FROM settings WHERE k=?", (key,)).fetchone()
    return r[0] if r else None


def save(c, k, v):
    c.execute("REPLACE INTO settings VALUES(?,?)", (k, v))


def state(c, i=None):
    i = i or int(setting(c, "active"))
    f = c.execute("SELECT * FROM fields WHERE id=?", (i,)).fetchone()
    if not f:
        raise HTTPException(404, "Unknown field")
    return (
        i,
        Profile.model_validate({"revision": "legacy", **json.loads(f["profile"])}),
        datetime.fromisoformat(f["start"]),
    )


cache = {}


def calculate(c, i=None, refresh=False):
    i, p, start = state(c, i)
    now = clock()
    key = (i, now)
    if refresh or key not in cache:
        try:
            w = weather(p, now, start)
        except Exception as e:
            logging.warning("Forecast unavailable: %s", e)
            raise HTTPException(
                503,
                "Open-Meteo data unavailable or incomplete. Retry or open a demo field.",
            )
        cache.clear()
        cache[key] = w
    events = list(
        c.execute(
            "SELECT t,mm,minutes,method,id FROM events WHERE field=? ORDER BY t DESC",
            (i,),
        )
    )
    logs = {}
    for stamp, mm, duration, method, eid in events:
        t = datetime.fromisoformat(stamp)
        left = duration
        while left > 0:
            h = t.replace(minute=0)
            span = min(60 - t.minute, left)
            logs[h] = logs.get(h, 0) + mm * span / duration
            left -= span
            t += timedelta(minutes=span)
    name = f"seed-{i}"
    if not setting(c, name):
        save(c, name, json.dumps(initialize(p, start, cache[key])))
    d = advise(p, start, now, logs, cache[key], json.loads(setting(c, name)))
    c.execute(
        "REPLACE INTO balance VALUES(?,?,?,?)",
        (i, d["time"], d["moisture"], d["depth"]),
    )
    d["tomorrowET"] = cache[key][now + timedelta(days=1)]["etc"]
    d["logs"] = [tuple(r) for r in events]
    d["id"] = i
    d["ai"] = bool(os.getenv("GEMINI_API_KEY"))
    d["version"] = hashlib.sha256(json.dumps(d, sort_keys=True).encode()).hexdigest()[
        :20
    ]
    return d


def firebase():
    if Path("firebase-web.json").exists() and os.getenv(
        "GOOGLE_APPLICATION_CREDENTIALS"
    ):
        return json.loads(Path("firebase-web.json").read_text())
    return None


def daily(stop):
    while not stop.wait(60):
        try:
            with lock, db() as c:
                n = clock()
                token = setting(c, "token")
                if (
                    not token
                    or not firebase()
                    or n.hour < 7
                    or setting(c, "sent") == str(n.date())
                ):
                    continue
                if state(c)[1].mode != "Live":
                    continue
                d = calculate(c)
                import firebase_admin
                from firebase_admin import messaging

                try:
                    firebase_admin.get_app()
                except ValueError:
                    firebase_admin.initialize_app()
                msg = explain(d)["text"]
                messaging.send(
                    messaging.Message(
                        token=token,
                        notification=messaging.Notification(
                            title=d["profile"]["name"], body=msg
                        ),
                    )
                )
                save(c, "sent", str(n.date()))
        except Exception:
            logging.exception("Daily alert failed")


@asynccontextmanager
async def lifespan(app):
    event = threading.Event()
    threading.Thread(target=daily, args=(event,), daemon=True).start()
    yield
    event.set()


app = FastAPI(lifespan=lifespan)
from starlette.middleware.trustedhost import TrustedHostMiddleware

app.add_middleware(
    TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "testserver"]
)


@app.middleware("http")
async def local_only(request, call_next):
    if request.method not in ("GET", "HEAD") and request.headers.get("origin") not in (
        None,
        "http://" + request.headers.get("host", ""),
    ):
        return Response(status_code=403)
    return await call_next(request)


@app.get("/api/validation")
def validation_report():
    """Phase 3 dashboard consumes the independent benchmark here."""
    from validation import evaluate
    try:
        return evaluate()
    except (OSError, ValueError) as exc:
        logging.error("Validation dataset unavailable: %s", exc)
        raise HTTPException(503, "Validation dataset unavailable or invalid.") from exc


@app.get("/api/references")
def references():
    return catalog()


@app.get("/api/fields")
def fields():
    with db() as c:
        i, p, _ = state(c)
        return dict(
            active=i,
            reference=catalog(p.revision),
            new_soils=catalog()["soils"],
            profile=p.model_dump(mode="json"),
            fields=[
                dict(
                    id=r[0],
                    name=json.loads(r[1])["name"],
                    mode=json.loads(r[1])["mode"],
                )
                for r in c.execute("SELECT id,profile FROM fields")
            ],
            firebase=firebase(),
            subscribed=bool(setting(c, "token")),
        )


@app.post("/api/fields")
def create(p: Profile):
    if p.revision != CURRENT:
        raise HTTPException(400, "Use the current reference revision for new fields.")
    now = clock()
    if p.last and p.duration > p.ago and p.setup == "Automatic":
        raise HTTPException(400, "Last watering must finish before setup.")
    if not 0 <= (now.date() - p.sown).days <= 366 or (
        p.setup == "Measured" and p.initial > soils[p.soil][0]
    ):
        raise HTTPException(
            400,
            "Use a sowing date within the past year and initial moisture at or below field capacity.",
        )
    with lock, db() as c:
        i = c.execute(
            "INSERT INTO fields(profile,start) VALUES(?,?)",
            (p.model_dump_json(), now.isoformat()),
        ).lastrowid
        save(c, "active", str(i))
        return i


@app.post("/api/select/{i}")
def select(i: int):
    with lock, db() as c:
        state(c, i)
        save(c, "active", str(i))
        return i


@app.get("/api/advice")
def report(refresh: bool = False):
    with lock, db() as c:
        return calculate(c, refresh=refresh)


from typing import Literal
from zoneinfo import ZoneInfo


class Event(BaseModel):
    start: datetime
    mm: float = Field(gt=0, le=300)
    minutes: int = Field(ge=1, le=1440)
    method: Literal["Drip", "Sprinkler", "Surface"]


@app.post("/api/log/{i}")
def log(i: int, event: Event):
    with lock, db() as c:
        _, p, start = state(c, i)
        t = event.start
        if (
            t.tzinfo
            or t.second
            or t.microsecond
            or t < start
            or t > datetime.now(ZoneInfo("Asia/Kolkata")).replace(tzinfo=None)
        ):
            raise HTTPException(
                400, "Use a start time since field setup through now, in IST."
            )
        end = t + timedelta(minutes=event.minutes)
        for stamp, m in c.execute("SELECT t,minutes FROM events WHERE field=?", (i,)):
            old = datetime.fromisoformat(stamp)
            if t < old + timedelta(minutes=m) and end > old:
                raise HTTPException(
                    409, "This overlaps an existing event. Check the log."
                )
        c.execute(
            "INSERT INTO events(field,t,mm,minutes,method) VALUES(?,?,?,?,?)",
            (i, t.isoformat(), event.mm, event.minutes, event.method),
        )
    return True


@app.delete("/api/log/{i}/{eid}")
def undo(i: int, eid: int):
    with lock, db() as c:
        c.execute("DELETE FROM events WHERE field=? AND id=?", (i, eid))
    return True


class Turn(BaseModel):
    question: str = Field(max_length=500)
    topic: str = Field(max_length=32, pattern="^[a-z_]+$")


class Question(BaseModel):
    history: list[Turn] = Field(default_factory=list, max_length=4)
    version: str
    question: str = Field(default="", max_length=500)


@app.post("/api/assistant/{i}")
def answer(i: int, q: Question):
    with lock, db() as c:
        d = calculate(c, i)
        if d["version"] != q.version:
            raise HTTPException(
                409, "The field has changed. Refresh before asking again."
            )
    return explain(d, q.question.strip(), [t.model_dump() for t in q.history])


@app.post("/api/alerts")
def alerts(token: str = Body(max_length=4096)):
    with db() as c:
        save(c, "token", token)
    return bool(token)


@app.get("/")
def index():
    return FileResponse("static/index.html")


@app.get("/firebase-messaging-sw.js")
def worker():
    config = "self.webConfig=" + json.dumps(firebase()) + ";\n"
    return Response(
        config + Path("static/sw.js").read_text(), media_type="application/javascript"
    )


app.mount("/static", StaticFiles(directory="static"), name="static")
