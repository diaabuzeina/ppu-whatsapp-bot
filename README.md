# بوت واتساب للأسئلة الشائعة - جامعة بوليتكنك فلسطين

رسالة واتساب ← Twilio ← هذا التطبيق على Render ← Whoosh يبحث في SQLite ← رد TwiML

## الملفات
- app.py        : SQLite + Whoosh + FastAPI (/whatsapp-webhook)
- faqs.csv      : 14 سؤالًا وجوابًا (عدّلها وتأكد من صحتها قبل النشر)
- test_app.py   : اختبار محلي بـ TestClient
- requirements.txt

## 1) التشغيل والاختبار محليًا
pip install -r requirements.txt
python test_app.py
uvicorn app:app --reload        ← افتح http://localhost:8000

ملاحظة: الأسئلة تُقرأ من faqs.csv عند أول تشغيل فقط (إذا كان faqs.db فارغًا).
بعد تعديل faqs.csv احذف faqs.db ليُعاد تحميلها.

## 2) GitHub
git init
git add .
git commit -m "PPU WhatsApp FAQ bot"
git branch -M main
git remote add origin https://github.com/<اسمك>/ppu-whatsapp-bot.git
git push -u origin main

## 3) Render
New → Web Service → اختر المستودع
- Build Command : pip install -r requirements.txt
- Start Command : uvicorn app:app --host 0.0.0.0 --port $PORT
بعد النشر تحصل على رابط مثل: https://ppu-whatsapp-bot.onrender.com
افتحه للتأكد: {"status":"ok","faqs":14}

## 4) Twilio WhatsApp Sandbox
Console → Messaging → Try it out → Send a WhatsApp message
- من هاتفك أرسل join <كلمتك> إلى رقم الـ Sandbox
- Sandbox settings → When a message comes in:
  https://ppu-whatsapp-bot.onrender.com/whatsapp-webhook   (Method: POST)
- Save

## 5) التجربة
أرسل من واتساب: كيف اقدم طلب التحاق؟  ← يصلك الجواب

ملاحظات:
- النسخة المجانية في Render تنام بعد فترة خمول؛ أول رسالة قد تتأخر نحو دقيقة.
- لا تكتب Twilio Auth Token في الكود؛ ضعه في Environment على Render إن احتجته.
