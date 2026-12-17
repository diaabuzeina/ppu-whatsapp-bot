"""بوت واتساب للأسئلة الشائعة - جامعة بوليتكنك فلسطين (حسب نمط الفصل 16)."""
import csv
import json
import os
import urllib.request
import re
import sqlite3

from fastapi import FastAPI, Form, Request
from fastapi.responses import HTMLResponse, PlainTextResponse, Response
from twilio.twiml.messaging_response import MessagingResponse
from whoosh.fields import Schema, TEXT, ID
from whoosh.filedb.filestore import RamStorage
from whoosh.qparser import QueryParser, OrGroup

DB_PATH = os.getenv("DB_PATH", "faqs.db")
CSV_PATH = "faqs.csv"
THRESHOLD = float(os.getenv("THRESHOLD", "1.0"))
FALLBACK = ("عذرًا، لم أجد جوابًا لسؤالك 🙏\n"
            "جرّب مثلًا: كيف أقدم طلب التحاق؟ / كم رسوم الساعة؟ / هل يوجد ماجستير؟\n"
            "أو راجع موقع الجامعة: https://www.ppu.edu")
GREETING = ("أهلًا بك في بوت جامعة بوليتكنك فلسطين 🎓\n"
            "اكتب سؤالك، مثل: كيف أسجل المواد؟")


# ---------- 1) SQLite (نمط الفصل 14) ----------
def init_faq_db(db_path):
    conn = sqlite3.connect(db_path, check_same_thread=False)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS faqs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            question TEXT NOT NULL, answer TEXT NOT NULL
        )
    """)
    conn.commit()
    return conn


def add_faq(conn, question, answer):
    conn.execute("INSERT INTO faqs (question, answer) VALUES (?, ?)", (question, answer))
    conn.commit()


def get_faqs(conn):
    return conn.execute("SELECT question, answer FROM faqs").fetchall()


def load_csv_if_empty(conn, csv_path):
    """أول تشغيل فقط: تعبئة الجدول من faqs.csv."""
    if conn.execute("SELECT COUNT(*) FROM faqs").fetchone()[0] == 0:
        with open(csv_path, encoding="utf-8") as f:
            for row in csv.DictReader(f):
                add_faq(conn, row["question"], row["answer"])


# ---------- 2) توحيد الحروف العربية ----------
STOP = {"ما", "ماذا", "هو", "هي", "هل", "في", "من", "على", "عن", "الى", "او",
        "شو", "يوجد", "فيه", "انا", "بدي", "اريد", "لو", "سمحت", "اليوم"}


def normalize(text):
    text = re.sub(r"[\u064B-\u0652\u0640]", "", text)        # التشكيل والتطويل
    text = re.sub(r"[أإآ]", "ا", text)
    text = text.replace("ة", "ه").replace("ى", "ي")
    words = re.findall(r"\w+", text.lower())
    return " ".join(w for w in words if w not in STOP)           # حذف الكلمات العامة


# ---------- 3) Whoosh (نمط الفصل 7 و 10) ----------
def build_faq_index(rows):
    schema = Schema(doc_id=ID(stored=True), question=TEXT(stored=True),
                    answer=TEXT(stored=True))
    index = RamStorage().create_index(schema)
    writer = index.writer()
    for i, (question, answer) in enumerate(rows):
        writer.add_document(doc_id=str(i), question=normalize(question), answer=answer)
    writer.commit()
    return index


def find_answer(question, index, parser, threshold=THRESHOLD):
    q = parser.parse(normalize(question))
    with index.searcher() as searcher:
        results = searcher.search(q, limit=1)
        if not results or results.score(0) < threshold:
            return None
        return results[0]["answer"]


conn = init_faq_db(DB_PATH)
load_csv_if_empty(conn, CSV_PATH)
faq_index = build_faq_index(get_faqs(conn))
faq_parser = QueryParser("question", faq_index.schema, group=OrGroup)


# ---------- 4) FastAPI + TwiML ----------
app = FastAPI(title="PPU WhatsApp FAQ Bot")


PRIVACY_HTML = """<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>PPU-bot Privacy Policy</title>
<style>body{font-family:Arial,sans-serif;max-width:720px;margin:40px auto;padding:0 16px;line-height:1.7;color:#222}
h1{font-size:24px}h2{font-size:18px;margin-top:28px}.ar{direction:rtl;text-align:right}</style></head><body>
<h1>PPU-bot Privacy Policy</h1>
<p>PPU-bot is an educational WhatsApp FAQ bot built for teaching purposes at Palestine Polytechnic University.</p>
<h2>What we receive</h2>
<p>When you message the bot, we receive your WhatsApp phone number and the text of your message, only to send back an answer.</p>
<h2>What we store</h2>
<p>We do not store your messages or phone number in any database. Messages may appear briefly in the server log for debugging and are not shared with anyone.</p>
<h2>Sharing</h2>
<p>We do not sell or share your data with third parties. Messages pass through Meta (WhatsApp) according to Meta's own policies.</p>
<h2>Deleting your data</h2>
<p>Since we keep no data, there is nothing to delete. To stop, simply stop messaging the bot. For any request, contact the course instructor.</p>
<div class="ar"><h2>بالعربية</h2>
<p>هذا بوت تعليمي للأسئلة الشائعة. نستقبل رقمك ونص رسالتك فقط لنرسل لك الجواب، ولا نخزّنهما في قاعدة بيانات، ولا نشاركهما مع أي جهة.</p></div>
</body></html>"""


@app.get("/privacy", response_class=HTMLResponse)
def privacy():
    return PRIVACY_HTML


@app.get("/")
def health():
    return {"status": "ok", "faqs": len(get_faqs(conn))}


def answer_for(text):
    text = text.strip()
    if normalize(text) in {"مرحبا", "السلام عليكم", "اهلا", "hi", "hello"}:
        return GREETING
    return find_answer(text, faq_index, faq_parser) or FALLBACK


# ---------- 4a) Twilio (TwiML) ----------
@app.post("/whatsapp-webhook")
def whatsapp_webhook(Body: str = Form(...), From: str = Form(...)):
    answer = answer_for(Body)
    print(f"[twilio] {From}: {Body!r} -> {answer[:40]!r}")
    reply = MessagingResponse()
    reply.message(answer)
    return Response(content=str(reply), media_type="application/xml")


# ---------- 4b) Meta WhatsApp Cloud API ----------
# Set these in Render > Environment (never in the code):
META_TOKEN = os.getenv("META_TOKEN", "").strip()              # access token
META_PHONE_ID = os.getenv("META_PHONE_ID", "").strip()        # Phone number ID of the test number
META_VERIFY_TOKEN = os.getenv("META_VERIFY_TOKEN", "ppu-verify").strip()  # any word you choose
GRAPH = os.getenv("GRAPH_VERSION", "v23.0").strip()


def meta_send(to, text):
    """Reply by calling Meta's API (Meta does not use TwiML)."""
    req = urllib.request.Request(
        f"https://graph.facebook.com/{GRAPH}/{META_PHONE_ID}/messages",
        data=json.dumps({"messaging_product": "whatsapp", "to": to,
                         "type": "text", "text": {"body": text}}).encode(),
        headers={"Authorization": f"Bearer {META_TOKEN}", "Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status
    except urllib.error.HTTPError as e:
        print("[meta] send failed:", e.code, e.read().decode()[:300])
        return e.code
    except Exception as e:                  # never crash the webhook
        print("[meta] send error:", type(e).__name__, str(e)[:120])
        return 0


@app.get("/meta-webhook")
def meta_verify(request: Request):
    """Meta checks the URL once: we must echo hub.challenge if the token matches."""
    q = request.query_params
    if q.get("hub.mode") == "subscribe" and q.get("hub.verify_token") == META_VERIFY_TOKEN:
        return PlainTextResponse(q.get("hub.challenge", ""))
    return PlainTextResponse("forbidden", status_code=403)


@app.post("/meta-webhook")
async def meta_webhook(request: Request):
    data = await request.json()
    for entry in data.get("entry", []):
        for change in entry.get("changes", []):
            for msg in change.get("value", {}).get("messages", []):
                if msg.get("type") != "text":
                    continue
                sender, text = msg["from"], msg["text"]["body"]
                answer = answer_for(text)
                print(f"[meta] {sender}: {text!r} -> {answer[:40]!r}")
                meta_send(sender, answer)
    return {"status": "ok"}          # always 200, or Meta keeps retrying
