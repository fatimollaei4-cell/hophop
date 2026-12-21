پimport os, json, time, sqlite3, random, traceback
from flask import Flask, request, jsonify
import urllib.request, urllib.parse, urllib.error

TOKEN = os.environ.get("BOT_TOKEN", "9082106805:AAETWDcT3VL2wQmiRNCXg_ZXtC_p4T1qjnc")
API_URL = "https://api.telegram.org/bot" + TOKEN + "/"
BACKUP_CHANNEL_ID = -1005785120296
app = Flask(__name__)
DB_PATH = "hophop.db"

# --- بکاپ و بازگردانی از کانال تلگرام ---
def backup_db():
    if not os.path.exists(DB_PATH): return
    try:
        boundary = "----HopHopBoundary"
        with open(DB_PATH, "rb") as f: data = f.read()
        body = (f"--{boundary}\r\nContent-Disposition: form-data; name=\"chat_id\"\r\n\r\n{BACKUP_CHANNEL_ID}\r\n"
                f"--{boundary}\r\nContent-Disposition: form-data; name=\"document\"; filename=\"hophop.db\"\r\n"
                f"Content-Type: application/octet-stream\r\n\r\n").encode() + data + f"\r\n--{boundary}--\r\n".encode()
        req = urllib.request.Request(API_URL + "sendDocument", data=body,
                                     headers={"Content-Type": f"multipart/form-data; boundary={boundary}"})
        urllib.request.urlopen(req, timeout=30)
    except Exception as e: print("backup err:", e)

def restore_db():
    try:
        with urllib.request.urlopen(API_URL + "getUpdates?offset=-1", timeout=30) as r:
            res = json.loads(r.read().decode())
        for u in res.get("result", []):
            msg = u.get("message") or u.get("channel_post") or {}
            doc = msg.get("document")
            if doc and doc.get("file_name") == "hophop.db":
                with urllib.request.urlopen(API_URL + f"getFile?file_id={doc['file_id']}", timeout=30) as r2:
                    fp = json.loads(r2.read().decode())["result"]["file_path"]
                with urllib.request.urlopen(f"https://api.telegram.org/file/bot{TOKEN}/{fp}", timeout=30) as r3:
                    open(DB_PATH, "wb").write(r3.read())
                print("دیتابیس برگشت")
                return
    except Exception as e: print("restore err:", e)

if not os.path.exists(DB_PATH): restore_db()

DB = sqlite3.connect(DB_PATH, check_same_thread=False)

DB.execute("""CREATE TABLE IF NOT EXISTS users (
    user_id INTEGER PRIMARY KEY, name TEXT, points INTEGER DEFAULT 0, coins INTEGER DEFAULT 0,
    hops INTEGER DEFAULT 0, last_hop REAL DEFAULT 0, energy INTEGER DEFAULT 100,
    last_energy REAL DEFAULT 0, gifts INTEGER DEFAULT 0
)""")
DB.commit()

def api(method, data=None):
    body = urllib.parse.urlencode(data or {}).encode()
    req = urllib.request.Request(API_URL + method, data=body, headers={"User-Agent": "HopBot/4.0"})
    with urllib.request.urlopen(req, timeout=40) as r: res = json.loads(r.read().decode())
    if not res.get("ok"): raise Exception(res.get("description", "API error"))
    return res["result"]

def send(chat_id, text, keyboard=None):
    d = {"chat_id": chat_id, "text": text}
    if keyboard: d["reply_markup"] = json.dumps(keyboard, ensure_ascii=False)
    api("sendMessage", d)

def kb():
    return {"keyboard": [
        [{"text": "🐰 هاپ"}, {"text": "👤 پروفایل"}],
        [{"text": "🏆 هاپویی"}, {"text": "🎁 جایزه روزانه"}],
        [{"text": "🎁 گیفت باکس"}, {"text": "🎰 قرعه‌کشی"}],
        [{"text": "💼 کار"}, {"text": "🐾 حیوان خانگی"}]
    ], "resize_keyboard": True}

def get_user(uid, name):
    cur = DB.cursor(); cur.execute("SELECT * FROM users WHERE user_id=?", (uid,))
    if cur.fetchone() is None:
        cur.execute("INSERT INTO users (user_id,name) VALUES (?,?)", (uid, name))
    else:
        cur.execute("UPDATE users SET name=? WHERE user_id=?", (name, uid))
    DB.commit()

def refill(uid):
    cur = DB.cursor(); cur.execute("SELECT energy,last_energy FROM users WHERE user_id=?", (uid,))
    e, l = cur.fetchone(); now = time.time()
    if e < 100:
        g = int((now - l) / 30)
        if g > 0:
            cur.execute("UPDATE users SET energy=?,last_energy=? WHERE user_id=?", (min(100, e + g), now, uid)); DB.commit()

def hop(uid, name):
    get_user(uid, name); refill(uid); cur = DB.cursor()
    cur.execute("SELECT last_hop,energy,points,hops FROM users WHERE user_id=?", (uid,))
    lh, e, pts, hops = cur.fetchone(); now = time.time()
    if now - lh < 60: return f"⏳ {int(60 - (now - lh))} ثانیه دیگر صبر کن."
    if e < 5: return "🔋 انرژی کافی نداری!"
    gain = random.randint(1, 5); ev = ""
    if random.random() < 0.15:
        gain *= 2; ev = "\n🌟 شهاب! دو برابر!"
    cur.execute("UPDATE users SET points=points+?,coins=coins+?,hops=hops+1,energy=energy-5,last_hop=? WHERE user_id=?",
                (gain, gain, now, uid)); DB.commit()
    return f"🐰 هاپ هاپ!\n⭐ {gain} امتیاز\n🪙 {gain} سکه\n🔋 -۵ انرژی{ev}"

def profile(uid):
    refill(uid); cur = DB.cursor()
    cur.execute("SELECT name,points,coins,hops,energy,gifts FROM users WHERE user_id=?", (uid,))
    n, p, c, h, e, g = cur.fetchone()
    return f"🐰 پروفایل\n\n👤 {n}\n⭐ امتیاز: {p}\n🪙 سکه: {c}\n🐾 هاپ: {h}\n🔋 انرژی: {e}/100\n🎁 گیفت باز شده: {g}"

def top():
    cur = DB.cursor(); cur.execute("SELECT name,points FROM users ORDER BY points DESC LIMIT 10")
    rows = cur.fetchall()
    if not rows: return "هنوز کسی امتیازی نگرفته!"
    return "🏆 برترین‌های هاپویی:\n\n" + "\n".join(f"{i}. {r[0]} — {r[1]}" for i, r in enumerate(rows, 1))

def daily(uid):
    cur = DB.cursor(); today = time.strftime("%Y-%m-%d")
    cur.execute("CREATE TABLE IF NOT EXISTS daily (user_id INTEGER PRIMARY KEY, day TEXT)")
    cur.execute("SELECT day FROM daily WHERE user_id=?", (uid,)); row = cur.fetchone()
    if row and row[0] == today: return "🎁 جایزه امروزت رو گرفتی!"
    cur.execute("INSERT OR REPLACE INTO daily VALUES (?,?)", (uid, today))
    cur.execute("UPDATE users SET coins=coins+20,points=points+10 WHERE user_id=?", (uid,)); DB.commit()
    return "🎁 جایزه روزانه!\n🪙 ۲۰ سکه\n⭐ ۱۰ امتیاز"

GIFTS = {
    "عادی": (100, "📦", "🟢 عادی", "گیفت ساده", [("points",10),("points",20),("coins",20),("coins",50)]),
    "ویژه": (300, "💠", "🔵 ویژه", "شانس بیشتر", [("points",30),("points",60),("coins",50),("coins",100)]),
    "حماسی": (700, "💥", "🟣 حماسی", "جایزه‌های حماسی", [("points",100),("points",200),("coins",150),("coins",300)]),
    "فوق‌العاده": (1500, "🌋", "🟠 فوق‌العاده", "جایزه‌های نادر", [("points",300),("points",600),("coins",500),("coins",1000)]),
    "افسانه‌ای": (3000, "🏆", "🔴 افسانه‌ای", "نادرترین گیفت", [("points",1000),("points",2000),("coins",2000),("coins",5000)])
}

def gift_shop(uid):
    cur = DB.cursor(); cur.execute("SELECT points FROM users WHERE user_id=?", (uid,)); pts = cur.fetchone()[0]
    txt = f"🎁 فروشگاه گیفت\n⭐ پوینت تو: {pts}\n\n"
    for k, (cost, st, tag, desc, _) in GIFTS.items():
        txt += f"{st} گیفت {k}\n🏷 {tag}\n💰 {cost} پوینت\n📝 {desc}\n\n"
    txt += "برای خرید بنویس: گیفت عادی / ویژه / حماسی / فوق‌العاده / افسانه‌ای"
    return txt

def buy_gift(uid, name):
    if name not in GIFTS: return "❌ اسم گیفت نامعتبر!"
    cost, st, tag, desc, rewards = GIFTS[name]
    cur = DB.cursor(); cur.execute("SELECT points FROM users WHERE user_id=?", (uid,)); pts = cur.fetchone()[0]
    if pts < cost: return f"❌ پوینت کافی نداری! نیاز: {cost}"
    cur.execute("UPDATE users SET points=points-?,gifts=gifts+1 WHERE user_id=?", (cost, uid)); DB.commit()
    item, amount = random.choice(rewards)
    if item == "points":
        cur.execute("UPDATE users SET points=points+? WHERE user_id=?", (amount, uid)); rew = f"⭐ {amount} پوینت"
    else:
        cur.execute("UPDATE users SET coins=coins+? WHERE user_id=?", (amount, uid)); rew = f"🪙 {amount} سکه"
    DB.commit()
    return f"{st} گیفت {name} باز شد!\n🏷 {tag}\n📝 {desc}\n\n🎉 جایزه: {rew}"

def lottery(uid):
    cur = DB.cursor(); cur.execute("SELECT coins FROM users WHERE user_id=?", (uid,)); c = cur.fetchone()[0]
    if c < 50: return "❌ حداقل ۵۰ سکه!"
    cur.execute("UPDATE users SET coins=coins-50 WHERE user_id=?", (uid,)); DB.commit()
    r = random.random()
    if r < 0.05: cur.execute("UPDATE users SET coins=coins+1000 WHERE user_id=?", (uid,)); DB.commit(); return "🎉 جکپات! ۱۰۰۰ سکه!"
    elif r < 0.25: cur.execute("UPDATE users SET coins=coins+200 WHERE user_id=?", (uid,)); DB.commit(); return "🎰 ۲۰۰ سکه بردی!"
    elif r < 0.6: cur.execute("UPDATE users SET coins=coins+80 WHERE user_id=?", (uid,)); DB.commit(); return "🎰 ۸۰ سکه بردی!"
    return "🎰 باختی!"

def work(uid):
    cur = DB.cursor(); cur.execute("CREATE TABLE IF NOT EXISTS works (user_id INTEGER PRIMARY KEY, last REAL)")
    cur.execute("SELECT last FROM works WHERE user_id=?", (uid,)); row = cur.fetchone(); now = time.time()
    if row and now - row[0] < 28800: return f"⏳ {int((28800 - (now - row[0])) // 3600)} ساعت مانده."
    gain = random.randint(30, 80)
    cur.execute("INSERT OR REPLACE INTO works VALUES (?,?)", (uid, now))
    cur.execute("UPDATE users SET coins=coins+? WHERE user_id=?", (gain, uid)); DB.commit()
    return f"💼 کار کردی و {gain} سکه گرفتی!"

PETS = ["🐶 سگ", "🐱 گربه", "🐰 خرگوش", "🦊 روباه", "🐼 پاندا", "🦁 شیر"]

def pet(uid):
    cur = DB.cursor(); cur.execute("CREATE TABLE IF NOT EXISTS pets (user_id INTEGER PRIMARY KEY, pet TEXT)")
    cur.execute("SELECT pet FROM pets WHERE user_id=?", (uid,)); row = cur.fetchone()
    if row: return f"🐾 حیوان خانگی تو: {row[0]}"
    cur.execute("SELECT hops FROM users WHERE user_id=?", (uid,)); h = cur.fetchone()[0]
    if h >= 50:
        p = random.choice(PETS); cur.execute("INSERT INTO pets VALUES (?,?)", (uid, p)); DB.commit()
        return f"🎉 حیوان خانگی جدیدت: {p}!"
    return f"🐾 باید {50 - h} هاپ دیگر بزنی."

@app.route("/", methods=["GET"])
def health(): return "HopHopBot is running!", 200

@app.route("/webhook", methods=["POST"])
def webhook():
    try:
        u = request.get_json(force=True)
        msg = u.get("message") or u.get("callback_query", {}).get("message")
        if not msg: return jsonify({"ok": True})
        chat_id = msg["chat"]["id"]; user = u.get("message", {}).get("from") or u.get("callback_query", {}).get("from")
        if not user: return jsonify({"ok": True})
        uid = user["id"]; name = user.get("first_name", "بازیکن")
        text = (u.get("message") or {}).get("text", "").strip()
        get_user(uid, name)
        if text.startswith("/start"):
            send(chat_id, "سلام! 🐰 به بات هاپ هاپ خوش اومدی!", kb())
        elif text in ("هاپ", "هاپ هاپ", "/hop"):
            send(chat_id, hop(uid, name), kb())
        elif text in ("پروفایل", "/profile", "👤 پروفایل"):
            send(chat_id, profile(uid), kb())
        elif text in ("هاپویی", "/top", "🏆 هاپویی"):
            send(chat_id, top(), kb())
        elif text in ("جایزه روزانه", "/daily", "🎁 جایزه روزانه"):
            send(chat_id, daily(uid), kb())
        elif text in ("گیفت باکس", "/gift", "🎁 گیفت باکس"):
            send(chat_id, gift_shop(uid), kb())
        elif text.startswith("گیفت "):
            send(chat_id, buy_gift(uid, text.split(" ", 1)[1].strip()), kb())
        elif text in ("قرعه‌کشی", "/lottery", "🎰 قرعه‌کشی"):
            send(chat_id, lottery(uid), kb())
        elif text in ("کار", "/work", "💼 کار"):
            send(chat_id, work(uid), kb())
        elif text in ("حیوان خانگی", "/pet", "🐾 حیوان خانگی"):
            send(chat_id, pet(uid), kb())
    except Exception as e:
        print("err:", e); traceback.print_exc()
    return jsonify({"ok": True})

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))
