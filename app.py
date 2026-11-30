import base64
import io
import json
import os
import sqlite3
import struct
import subprocess
import urllib.request
import wave
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from domain import interpret, normalize
from local_voice import local_voice_files, transcribe_local

ROOT = Path(__file__).parent
PRODUCTS = [
    {"id": "parle5", "name": "Parle-G ₹5", "price": 500, "stock": 10, "threshold": 9},
    {"id": "parle10", "name": "Parle-G ₹10", "price": 1000, "stock": 18, "threshold": 5},
    {"id": "ragi10", "name": "Ragi biscuits ₹10", "price": 1000, "stock": 0, "threshold": None},
    {"id": "milk", "name": "Milk", "price": 3000, "stock": 24, "threshold": 6,
     "aliases": ["milk", "doodh", "दूध", "দুধ", "ਦੁੱਧ", "பால்", "పాలు", "ಹಾಲು", "പാൽ"]},
    {"id": "rice", "name": "Rice 1 kg", "price": 6000, "stock": 20, "threshold": 5,
     "aliases": ["rice", "chawal", "चावल", "চাল", "ਚੌਲ", "அரிசி", "బియ్యం", "ಅಕ್ಕಿ", "അരി"]},
    {"id": "soap", "name": "Bath soap", "price": 3500, "stock": 30, "threshold": 8,
     "aliases": ["bath soap", "soap", "sabun", "साबुन", "সাবান", "ਸਾਬਣ", "சோப்பு", "సబ్బు", "ಸಾಬೂನು", "സോപ്പ്"]},
]
for p in PRODUCTS[:3]:
    p["aliases"] = (
        ["parle g", "parleg", "पारले जी", "पार्ले जी", "பார்லே ஜி", "পার্লে জি", "ਪਾਰਲੇ ਜੀ",
         "పార్లే జీ", "ಪಾರ್ಲೆ ಜಿ", "പാർലെ ജി"] if p["id"].startswith("parle")
        else ["ragi biscuit", "ragi biscuits", "रागी बिस्किट", "ராகி பிஸ்கட்", "রাগি বিস্কুট",
              "ਰਾਗੀ ਬਿਸਕੁਟ", "రాగి బిస్కెట్", "ರಾಗಿ ಬಿಸ್ಕತ್", "റാഗി ബിസ്കറ്റ്"]
    )
for sku, name, rupees, stock, aliases in (
    ("lays", "Lay’s Classic Chips", 20, 30, "lay's,lays,classic chips"),
    ("chips", "Banana chips", 25, 15, "banana chips,kele ke chips"),
    ("kurkure", "Kurkure Masala", 20, 24, "kurkure"),
    ("goodday", "Good Day biscuits", 20, 24, "good day,good day biscuits"),
    ("oreo", "Oreo biscuits", 30, 20, "oreo"),
    ("toothpaste", "Colgate toothpaste 100 g", 65, 16, "toothpaste,colgate,colgate toothpaste"),
    ("toothbrush", "Toothbrush", 30, 18, "toothbrush,brush"),
    ("detergent", "Surf Excel detergent 500 g", 72, 18, "detergent,surf,surf excel,washing powder"),
    ("atta", "Wheat flour 1 kg", 55, 20, "atta,wheat flour,aata,आटा"),
    ("oil", "Sunflower oil 1 L", 130, 14, "sunflower oil,oil,tel,तेल"),
    ("shampoo", "Shampoo sachet", 3, 50, "shampoo,shampoo sachet"),
    ("sugar", "Sugar 1 kg", 48, 20, "sugar,chini,चीनी"),
    ("salt", "Tata Salt 1 kg", 28, 22, "salt,tata salt,namak,नमक"),
    ("dal", "Toor dal 1 kg", 145, 15, "toor dal,arhar dal,toor,अरहर दाल"),
    ("poha", "Poha 500 g", 36, 18, "poha,पोहा"),
    ("tea", "Tea 250 g", 110, 12, "tea,chai,चाय"),
    ("coffee", "Instant coffee 50 g", 150, 10, "coffee,instant coffee"),
    ("maggi", "Maggi noodles", 15, 35, "maggi,maggi noodles,noodles"),
    ("bread", "White bread", 40, 12, "bread,white bread"),
    ("butter", "Amul butter 100 g", 60, 10, "butter,amul butter"),
    ("eggs", "Egg", 8, 36, "eggs,egg,anda,अंडा"),
    ("water", "Water bottle 1 L", 20, 25, "water,water bottle,paani,pani"),
    ("soda", "Cola 250 mL", 20, 20, "cola,coke,coca cola,soft drink"),
    ("dishwash", "Dishwashing bar", 20, 24, "dishwash,dishwashing bar,vim"),
    ("incense", "Incense sticks", 30, 16, "incense,agarbatti,अगरबत्ती"),
    ("matches", "Matchbox", 2, 40, "matchbox,matches,maachis,माचिस"),
):
    PRODUCTS.append({"id": sku, "name": name, "price": rupees * 100, "stock": stock,
                     "threshold": 5, "aliases": aliases.split(",")})
IST = timezone(timedelta(hours=5, minutes=30))
app = FastAPI(title="Storepal")
app.mount("/assets", StaticFiles(directory=ROOT / "web"), name="assets")


def today():
    return datetime.now(IST).date()


def seed(connection):
    connection.execute("INSERT INTO entries VALUES ('seed-requests', ?, 'request', 'ragi10', 6, NULL, 0, NULL)",
                       (str(today()),))


@contextmanager
def db():
    connection = sqlite3.connect(os.getenv("STOREPAL_DB", str(ROOT / "storepal.sqlite3")))
    connection.row_factory = sqlite3.Row
    try:
        with connection:
            connection.execute("""CREATE TABLE IF NOT EXISTS entries (
                id TEXT PRIMARY KEY, day TEXT, kind TEXT, product TEXT,
                quantity INTEGER, payment TEXT, amount INTEGER, target TEXT UNIQUE)""")
            connection.execute("""CREATE TABLE IF NOT EXISTS products (
                id TEXT PRIMARY KEY, name TEXT NOT NULL, price INTEGER NOT NULL,
                stock INTEGER NOT NULL, threshold INTEGER, aliases TEXT NOT NULL)""")
            connection.execute("""CREATE TABLE IF NOT EXISTS sale_lines (
                sale TEXT NOT NULL, product TEXT NOT NULL, quantity INTEGER NOT NULL,
                PRIMARY KEY (sale, product))""")
            connection.execute("BEGIN IMMEDIATE")
            if connection.execute("PRAGMA user_version").fetchone()[0] == 0:
                seed(connection)
                connection.execute("PRAGMA user_version = 1")
            connection.commit()
            yield connection
    finally:
        connection.close()


def catalogue(connection):
    custom = [dict(row) for row in connection.execute("SELECT * FROM products ORDER BY name")]
    for product in custom:
        product["aliases"] = json.loads(product["aliases"])
    return [dict(p) for p in PRODUCTS] + custom


def snapshot(connection):
    rows = [dict(r) for r in connection.execute(
        """SELECT e.* FROM entries e
           WHERE kind != 'undo' AND NOT EXISTS
           (SELECT 1 FROM entries u WHERE u.target = e.id)
           ORDER BY e.rowid DESC""")]
    lines = {}
    for line in connection.execute("SELECT sale, product, quantity FROM sale_lines ORDER BY rowid"):
        lines.setdefault(line["sale"], []).append({"product": line["product"], "quantity": line["quantity"]})
    movements = {}
    for row in rows:
        row["items"] = lines.get(row["id"], [])
        if row["kind"] in ("sale", "delivery"):
            for item in row["items"] or [row]:
                sign = 1 if row["kind"] == "delivery" else -1
                pid = item["product"]
                movements[pid] = movements.get(pid, 0) + sign * item["quantity"]
    products = catalogue(connection)
    for p in products:
        p["stock"] += movements.get(p["id"], 0)
    sales = [r for r in rows if r["kind"] == "sale" and r["day"] == str(today())]
    cash = sum(r["amount"] for r in sales if r["payment"] == "cash")
    upi = sum(r["amount"] for r in sales if r["payment"] == "upi")
    requests = sum(r["quantity"] for r in rows if r["kind"] == "request" and r["product"] == "ragi10"
                       and r["day"] >= str(today() - timedelta(days=6)))
    return {"products": products, "cash": cash, "upi": upi, "sales": len(sales),
            "suggestion": {"product": "Ragi biscuits ₹10", "requests": requests, "quantity": 6,
                           "sample_unit_cost": 800, "cost": 4800, "margin": 200},
            "entries": rows[:10]}


class SaleLine(BaseModel):
    product_id: str
    quantity: int = Field(ge=1, le=10000)


class NewProduct(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    price: int = Field(ge=1, le=100000000)
    stock: int = Field(ge=0, le=1000000)
    threshold: int = Field(ge=0, le=1000000)
    aliases: list[str] = Field(default_factory=list, max_length=12)


class Draft(BaseModel):
    kind: str
    product_id: str | None = None
    quantity: int | None = Field(default=None, ge=1, le=10000)
    payment: str | None = None
    boxes: bool = False
    per_box: int | None = Field(default=None, ge=1, le=1000)
    items: list[SaleLine] | None = Field(default=None, min_length=1, max_length=20)


class Input(BaseModel):
    text: str = Field(min_length=1, max_length=500)
    draft: dict | None = None


class Commit(BaseModel):
    operation_id: str = Field(min_length=8, max_length=80)
    draft: Draft


class Undo(BaseModel):
    operation_id: str = Field(min_length=8, max_length=80)


@app.get("/")
def index():
    return FileResponse(ROOT / "web/index.html")


@app.get("/api/state")
def state():
    with db() as connection:
        return snapshot(connection)


@app.post("/api/interpret")
def parse(payload: Input):
    with db() as connection:
        return interpret(payload.text, catalogue(connection), payload.draft)


@app.post("/api/products")
def add_product(payload: NewProduct):
    name = payload.name.strip()
    if not name or any(len(alias) > 80 for alias in payload.aliases):
        raise HTTPException(422, "Enter a product name and short aliases.")
    aliases = list(dict.fromkeys(normalize(alias).replace("-", " ").strip()
                                 for alias in [name, *payload.aliases] if alias.strip()))
    with db() as connection:
        connection.execute("BEGIN IMMEDIATE")
        if any(normalize(p["name"]) == normalize(name) for p in catalogue(connection)):
            raise HTTPException(409, "A product with that name already exists. Include the size or variant in its name.")
        connection.execute("INSERT INTO products VALUES (?, ?, ?, ?, ?, ?)",
                           (uuid4().hex, name, payload.price, payload.stock, payload.threshold, json.dumps(aliases)))
        return snapshot(connection)


@app.post("/api/commit")
def commit(payload: Commit):
    d = payload.draft
    if (d.kind not in ("sale", "delivery", "request", "purchase")
            or (not d.items and (not d.product_id or not d.quantity))
            or (d.items and d.kind != "sale")
            or (d.kind == "sale" and d.payment not in ("cash", "upi"))
            or (d.boxes and (not d.per_box or d.kind != "delivery"))):
        raise HTTPException(422, "Complete all required fields.")
    with db() as connection:
        connection.execute("BEGIN IMMEDIATE")
        if connection.execute("SELECT 1 FROM entries WHERE id=?", (payload.operation_id,)).fetchone():
            return snapshot(connection)
        products = {p["id"]: p for p in snapshot(connection)["products"]}
        lines = {}
        if d.items:
            for item in d.items:
                lines[item.product_id] = lines.get(item.product_id, 0) + item.quantity
        else:
            lines[d.product_id] = d.quantity * (d.per_box if d.boxes else 1)
        amount = 0
        for pid, quantity in lines.items():
            product = products.get(pid)
            if not product:
                raise HTTPException(422, "Choose a catalogue product for each item.")
            if d.kind == "sale":
                if quantity > product["stock"]:
                    raise HTTPException(409, f"Only {product['stock']} units of {product['name']} are in stock.")
                amount += quantity * product["price"]
        connection.execute("INSERT INTO entries VALUES (?, ?, ?, ?, ?, ?, ?, NULL)",
                           (payload.operation_id, str(today()), d.kind, None if d.items else d.product_id,
                            sum(lines.values()), d.payment, amount))
        if d.items:
            connection.executemany("INSERT INTO sale_lines VALUES (?, ?, ?)",
                                   [(payload.operation_id, pid, qty) for pid, qty in lines.items()])
        return snapshot(connection)


@app.post("/api/undo/{entry_id}")
def undo(entry_id: str, payload: Undo):
    with db() as connection:
        connection.execute("BEGIN IMMEDIATE")
        entry = connection.execute("SELECT kind FROM entries WHERE id=?", (entry_id,)).fetchone()
        if not entry or entry["kind"] != "sale":
            raise HTTPException(404, "Sale not found.")
        connection.execute("INSERT OR IGNORE INTO entries VALUES (?, ?, 'undo', NULL, 0, NULL, 0, ?)",
                           (payload.operation_id, str(today()), entry_id))
        return snapshot(connection)


@app.post("/api/reset")
def reset():
    if os.getenv("STOREPAL_DEMO", "1") != "1":
        raise HTTPException(404)
    with db() as connection:
        connection.execute("DELETE FROM entries")
        connection.execute("DELETE FROM sale_lines")
        seed(connection)
        return snapshot(connection)


@app.get("/api/voice")
def voice_status():
    provider = "wispr" if os.getenv("WISPR_API_KEY") else "local" if local_voice_files() else "browser"
    return {"configured": provider != "browser", "provider": provider}


@app.post("/api/transcribe")
async def transcribe(request: Request, language: str = "en-IN"):
    from starlette.concurrency import run_in_threadpool

    key = os.getenv("WISPR_API_KEY")
    local = local_voice_files()
    if not key and not local:
        raise HTTPException(503, "Network transcription is unavailable. Use browser dictation or type below.")
    data = bytearray()
    async for chunk in request.stream():
        data.extend(chunk)
        if len(data) > 390_000:
            raise HTTPException(413, "Recording is too long.")
    try:
        with wave.open(io.BytesIO(data)) as audio:
            if (audio.getframerate(), audio.getsampwidth(), audio.getnchannels()) != (16000, 2, 1):
                raise ValueError()
            frames = audio.readframes(audio.getnframes())
    except (wave.Error, EOFError, ValueError):
        raise HTTPException(400, "The recording was unreadable.")
    if not frames or len(frames) % 2 or max(abs(n[0]) for n in struct.iter_unpack("<h", frames)) < 120:
        raise HTTPException(422, "I couldn’t hear that clearly. Try again or type.")
    selected = language.split("-")[0]
    allowed = {"en", "hi", "ta", "bn", "pa", "te", "kn", "ml"}
    selected = selected if selected in allowed else "en"
    if not key:
        try:
            text = await run_in_threadpool(transcribe_local, data, selected, local)
        except (OSError, subprocess.SubprocessError, RuntimeError):
            raise HTTPException(502, "Local transcription couldn’t finish. Try again or use keyboard dictation.")
        if not text or text.startswith(("[", "(")) and text.endswith(("]", ")")):
            raise HTTPException(422, "I couldn’t hear that clearly. Try again or type.")
        return {"text": text}
    body = {"audio": base64.b64encode(data).decode(), "language": [selected],
            "context": {"app": {"type": "other"}, "dictionary_context": ["Parle-G", "ragi biscuit", "UPI"]}}
    outgoing = urllib.request.Request(
        "https://platform-api.wisprflow.ai/api", data=json.dumps(body).encode(),
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"})

    def fetch():
        with urllib.request.urlopen(outgoing, timeout=15) as response:
            return json.load(response)

    try:
        result = await run_in_threadpool(fetch)
    except (OSError, ValueError):
        raise HTTPException(502, "Wispr Flow couldn’t process the recording. Retry or type.")
    text = result.get("text", "").strip()
    if not text:
        raise HTTPException(422, "I couldn’t hear that clearly. Try again or type.")
    return {"text": text}
