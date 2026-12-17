from fastapi.testclient import TestClient
import app as bot

client = TestClient(bot.app)
CASES = [
    "كيف اقدم طلب التحاق؟", "كم رسوم الساعة", "هل يوجد ماجستير", "وين بتقع الجامعة",
    "كيف أسجل المواد", "هل في منح", "التحويل من جامعة ثانية", "شو الموقع الالكتروني", "وين مكان الجامعة", "ما هي الجامعة", "كم معدل القبول",
    "مرحبا", "ما هو الطقس اليوم",
]
for q in CASES:
    r = client.post("/whatsapp-webhook", data={"Body": q, "From": "whatsapp:+970500000000"})
    assert r.status_code == 200 and "<Message>" in r.text
    msg = r.text.split("<Message>")[1].split("</Message>")[0]
    print(f"{q:28} -> {msg[:60]}")
