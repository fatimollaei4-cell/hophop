import os
import json
import time
import sqlite3
import random
import traceback
from flask import Flask, request, jsonify
import urllib.request
import urllib.parse
import urllib.error

TOKEN = os.environ.get("BOT_TOKEN", "9082106805:AAETWDcT3VL2wQmiRNCXg_ZXtC_p4T1qjnc")
API_URL = "https://api.telegram.org/bot" + TOKEN + "/"
BACKUP_CHANNEL_ID = -1005785120296
app = Flask(__name__)
DB_PATH = "hophop.db"

def backup_db():
    if not os.path.exists(DB_PATH): return
    try:
        boundary = "----HopHopBoundary"
        with open(DB_PATH, "rb") as f: file_data = f.read()
        body = (f"--{boundary}\r\nContent-Disposition: form-data; name=\"chat_id\"\r\n\r\n{BACKUP_CHANNEL_ID}\r\n"
                f"--{boundary}\r\nContent-Disposition: form-data; name=\"document\"; filename=\"hophop.db\"\r\n"
                f"Content-Type: application/octet-stream\r\n\r\n").encode("utf-8") + file_data + f"\r\n--{boundary}--\r\n".encode("utf-8")
        req = urllib.request.Request(API_URL + "sendDocument", data=body, headers={"Content-Type": f"multipart/form-data; boundary={boundary}"})
        with urllib.request.urlopen(req, timeout=30) as r: print("بکاپ ارسال شد")
    except Exception as e: print("خطا در بکاپ:", e)

def restore_db():
    try:
        url = API_URL + "getUpdates?offset=-1"
        with urllib.request.urlopen(url, timeout=30) as r: result = json.loads(r.read().decode("utf-8"))
        if not result.get("ok"): return
        for u in result.get("result", []):
            msg = u.get("message") or u.get("channel_post") or {}
            doc = msg.get("document")
            if doc and doc.get("file_name") == "hophop.db":
                file_id = doc["file_id"]
                with urllib.request.urlopen(API_URL + f"getFile?file_id={file_id}", timeout=30) as r2:
                    file_path = json.loads(r2.read().decode("utf-8"))["result"]["file_path"]
                with urllib.request.urlopen(f"https://api.telegram.org/file/bot{TOKEN}/{file_path}", timeout=30) as r3:
                    data = r3.read()
                with open(DB_PATH, "wb") as f: f.write(data)
                print("دیتابیس از بکاپ برگشت"); return
    except Exception as e: print("خطا در بازگردانی بکاپ:", e)

if not os.path.exists(DB_PATH): restore_db()

DB = sqlite3.connect(DB_PATH, check_same_thread=False)
DB.execute("""CREATE TABLE IF NOT EXISTS users (
    user_id INTEGER PRIMARY KEY, name TEXT, points INTEGER DEFAULT 0, coins INTEGER DEFAULT 0,
    hops INTEGER DEFAULT 0, last_hop REAL DEFAULT 0, level INTEGER DEFAULT 1, energy INTEGER DEFAULT 100,
    last_energy REAL DEFAULT 0, multiplier REAL DEFAULT 1.0, invited_by INTEGER DEFAULT 0,
    invites INTEGER DEFAULT 0, last_daily TEXT DEFAULT '', pet TEXT DEFAULT '', pet_level INTEGER DEFAULT 1,
    last_work REAL DEFAULT 0, luck INTEGER DEFAULT 0, shield INTEGER DEFAULT 0, gifts_opened INTEGER DEFAULT 0
)""")
DB.commit()

def migrate_db():
    cursor = DB.cursor()
    cursor.execute("PRAGMA table_info(users)")
    cols = [row[1] for row in cursor.fetchall()]
    needed = {"level":"INTEGER DEFAULT 1","energy":"INTEGER DEFAULT 100","last_energy":"REAL DEFAULT 0",
              "multiplier":"REAL DEFAULT 1.0","invited_by":"INTEGER DEFAULT 0","invites":"INTEGER DEFAULT 0",
              "last_daily":"TEXT DEFAULT ''","pet":"TEXT DEFAULT ''","pet_level":"INTEGER DEFAULT 1",
              "last_work":"REAL DEFAULT 0","luck":"INTEGER DEFAULT 0","shield":"INTEGER DEFAULT 0",
              "gifts_opened":"INTEGER DEFAULT 0"}
    for col, definition in needed.items():
        if col not in cols: cursor.execute(f"ALTER TABLE users ADD COLUMN {col} {definition}")
    DB.commit()
migrate_db()

DB.execute("CREATE TABLE IF NOT EXISTS missions (user_id INTEGER, day TEXT, hops_today INTEGER DEFAULT 0, claimed INTEGER DEFAULT 0, PRIMARY KEY (user_id, day))")
DB.execute("CREATE TABLE IF NOT EXISTS duels (id INTEGER PRIMARY KEY AUTOINCREMENT, challenger INTEGER, opponent INTEGER, challenger_score INTEGER DEFAULT 0, opponent_score INTEGER DEFAULT 0, status TEXT DEFAULT 'pending', created REAL)")
DB.execute("CREATE TABLE IF NOT EXISTS challenges (user_id INTEGER PRIMARY KEY, start_time REAL, hops_count INTEGER DEFAULT 0, finished INTEGER DEFAULT 0)")
DB.commit()
last_backup_time = 0

def maybe_backup():
    global last_backup_time
    now = time.time()
    if now - last_backup_time > 60:
        last_backup_time = now; backup_db()

def api(method, data=None):
    if data is None: data = {}
    body = urllib.parse.urlencode(data).encode("utf-8")
    req = urllib.request.Request(API_URL + method, data=body, headers={"User-Agent": "HopHopBot/2.0"})
    try:
        with urllib.request.urlopen(req, timeout=40) as r: result = json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        body_text = e.read().decode("utf-8", errors="replace"); print("HTTPError در", method, ":", e.code, body_text); raise Exception(f"HTTP {e.code}: {body_text}")
    if not result.get("ok"): raise Exception(result.get("description", "Telegram API error"))
    return result["result"]

def send(chat_id, text, keyboard=None):
    try:
        data = {"chat_id": chat_id, "text": text}
        if keyboard: data["reply_markup"] = json.dumps(keyboard, ensure_ascii=False)
        api("sendMessage", data)
    except Exception as e: print("sendMessage خطا:", e)

def edit(chat_id, message_id, text, keyboard=None):
    data = {"chat_id": chat_id, "message_id": message_id, "text": text}
    if keyboard: data["reply_markup"] = json.dumps(keyboard, ensure_ascii=False)
    try: api("editMessageText", data)
    except Exception as e: print("editMessageText خطا:", e); send(chat_id, text, keyboard)

def answer_callback(callback_id, text=""):
    try: api("answerCallbackQuery", {"callback_query_id": callback_id, "text": text})
    except Exception: pass

def main_keyboard():
    return {"keyboard": [
        [{"text": "🐰 هاپ"}, {"text": "👤 پروفایل"}],
        [{"text": "🏆 هاپویی"}, {"text": "🎁 جایزه روزانه"}],
        [{"text": "🛒 فروشگاه"}, {"text": "🎯 مأموریت"}],
        [{"text": "⚔️ دوئل"}, {"text": "👥 دعوت دوستان"}],
        [{"text": "🎰 قرعه‌کشی"}, {"text": "💼 کار"}],
        [{"text": "🐾 حیوان خانگی"}, {"text": "🎁 گیفت باکس"}],
        [{"text": "⚡ چالش هاپویی"}]
    ], "resize_keyboard": True}

def get_user(user_id, name):
    cursor = DB.cursor()
    cursor.execute("SELECT * FROM users WHERE user_id = ?", (user_id,))
    if cursor.fetchone() is None:
        cursor.execute("INSERT INTO users (user_id, name) VALUES (?, ?)", (user_id, name)); DB.commit()
    else: cursor.execute("UPDATE users SET name = ? WHERE user_id = ?", (name, user_id)); DB.commit()

def get_user_row(user_id):
    cursor = DB.cursor()
    cursor.execute("""SELECT name, points, coins, hops, level, energy, multiplier, invites,
        last_daily, pet, pet_level, last_work, luck, shield, gifts_opened FROM users WHERE user_id = ?""", (user_id,))
    return cursor.fetchone()

def refill_energy(user_id):
    cursor = DB.cursor()
    cursor.execute("SELECT energy, last_energy FROM users WHERE user_id = ?", (user_id,))
    row = cursor.fetchone()
    if not row: return
    energy, last = row; now = time.time()
    if energy < 100:
        gained = int((now - last) / 30)
        if gained > 0:
            new_energy = min(100, energy + gained)
            cursor.execute("UPDATE users SET energy = ?, last_energy = ? WHERE user_id = ?", (new_energy, now, user_id)); DB.commit()

def give_hop(user_id, name):
    get_user(user_id, name); refill_energy(user_id); cursor = DB.cursor()
    cursor.execute("SELECT last_hop, energy, multiplier, level, pet, pet_level, luck, shield FROM users WHERE user_id = ?", (user_id,))
    last_hop, energy, mult, level, pet, pet_level, luck, shield = cursor.fetchone(); now = time.time()
    if now - last_hop < 60:
        remaining = int(60 - (now - last_hop)); return f"⏳ صبر کن! {remaining} ثانیه دیگر می‌تونی هاپ کنی."
    if energy < 5: return "🔋 انرژی کافی نداری! کمی صبر کن تا پر شود."
    gain = int(random.randint(1, 3) * mult); event_text = ""
    if random.random() < 0.15:
        if random.random() < 0.5: gain *= 2; event_text = "\n🌟 شهاب! امتیازت دو برابر شد!"
        else: cursor.execute("UPDATE users SET coins = coins + 10 WHERE user_id = ?", (user_id,)); event_text = "\n🎉 باران سکه! ۱۰ سکه هدیه گرفتی!"
    cursor.execute("""UPDATE users SET points = points + ?, coins = coins + ?, hops = hops + 1,
        energy = energy - 5, last_hop = ?, last_energy = CASE WHEN last_energy = 0 THEN ? ELSE last_energy END
        WHERE user_id = ?""", (gain, gain, now, now, user_id))
    if pet:
        cursor.execute("UPDATE users SET points = points + ? WHERE user_id = ?", (pet_level, user_id))
        event_text += f"\n🐾 {pet} به تو {pet_level} امتیاز اضافه داد!"
    cursor.execute("SELECT points FROM users WHERE user_id = ?", (user_id,))
    total_points = cursor.fetchone()[0]; new_level = 1 + total_points // 50
    if new_level > level:
        cursor.execute("UPDATE users SET level = ? WHERE user_id = ?", (new_level, user_id)); DB.commit(); maybe_backup()
        return f"🐰 هاپ هاپ!\n⭐ {gain} امتیاز گرفتی!\n🪙 {gain} سکه گرفتی!\n🔋 ۵ انرژی مصرف شد.{event_text}\n🎉 سطحت شد {new_level}!"
    DB.commit(); maybe_backup()
    return f"🐰 هاپ هاپ!\n⭐ {gain} امتیاز گرفتی!\n🪙 {gain} سکه گرفتی!\n🔋 ۵ انرژی مصرف شد.{event_text}"

def profile(user_id):
    refill_energy(user_id); row = get_user_row(user_id)
    if not row: return "هنوز پروفایلی نداری!"
    name, points, coins, hops, level, energy, mult, invites, last_daily, pet, pet_level, last_work, luck, shield, gifts_opened = row
    pet_str = f"{pet} (سطح {pet_level})" if pet else "نداری"
    return (f"🐰 پروفایل هاپ هاپ\n\n👤 نام: {name}\n🏅 سطح: {level}\n⭐ امتیاز: {points}\n"
            f"🪙 سکه: {coins}\n🐾 تعداد هاپ: {hops}\n🔋 انرژی: {energy}/100\n"
            f"⚡ ضریب: x{mult}\n👥 دعوت‌شده‌ها: {invites}\n🐕 حیوان خانگی: {pet_str}\n"
            f"🍀 شانس: {luck}\n🛡 سپر: {shield}\n🎁 گیفت‌های باز شده: {gifts_opened}")

def leaderboard():
    cursor = DB.cursor()
    cursor.execute("SELECT name, points, level FROM users ORDER BY points DESC LIMIT 10")
    users = cursor.fetchall()
    if not users: return "هنوز کسی امتیازی نگرفته!"
    result = "🏆 برترین‌های هاپویی:\n\n"
    for i, u in enumerate(users, start=1): result += f"{i}. {u[0]} — {u[1]} امتیاز (سطح {u[2]})\n"
    return result

def daily(user_id, chat_id):
    cursor = DB.cursor(); today = time.strftime("%Y-%m-%d")
    cursor.execute("SELECT last_daily FROM users WHERE user_id = ?", (user_id,))
    row = cursor.fetchone()
    if row and row[0] == today: return "🎁 جایزه امروزت رو قبلاً گرفتی!"
    cursor.execute("UPDATE users SET coins = coins + 20, points = points + 10, last_daily = ? WHERE user_id = ?", (today, user_id))
    DB.commit(); maybe_backup()
    return "🎁 جایزه روزانه!\n🪙 ۲۰ سکه و ⭐ ۱۰ امتیاز گرفتی!"

# ---------- گیفت باکس‌ها ----------
GIFT_BOXES = {
    "gift_normal": {"name": "🎁 گیفت عادی", "cost": 100, "tag": "🟢 عادی", "sticker": "📦",
                    "desc": "یک گیفت ساده با شانس کم. برای شروع خوبه."},
    "gift_special": {"name": "💎 گیفت ویژه", "cost": 300, "tag": "🔵 ویژه", "sticker": "💠",
                     "desc": "شانس بیشتر برای جایزه‌های بهتر."},
    "gift_epic": {"name": "🔥 گیفت حماسی", "cost": 700, "tag": "🟣 حماسی", "sticker": "💥",
                  "desc": "جایزه‌های حماسی با شانس بالا!"},
    "gift_awesome": {"name": "⚡ گیفت فوق‌العاده", "cost": 1500, "tag": "🟠 فوق‌العاده", "sticker": "🌋",
                     "desc": "جایزه‌های خفن و نادر!"},
    "gift_legend": {"name": "👑 گیفت افسانه‌ای", "cost": 3000, "tag": "🔴 افسانه‌ای", "sticker": "🏆",
                    "desc": "نادرترین گیفت با بهترین جایزه‌ها!"}
}

# جایزه‌های هر گیفت: (آیتم، تعداد، وزن)
GIFT_REWARDS = {
    "gift_normal": [
        ("points", 10, 50), ("points", 20, 30), ("coins", 20, 15), ("coins", 50, 5)
    ],
    "gift_special": [
        ("points", 30, 40), ("points", 60, 30), ("coins", 50, 20), ("coins", 100, 10)
    ],
    "gift_epic": [
        ("points", 100, 35), ("points", 200, 30), ("coins", 150, 20), ("coins", 300, 15)
    ],
    "gift_awesome": [
        ("points", 300, 30), ("points", 600, 25), ("coins", 500, 25), ("coins", 1000, 20)
    ],
    "gift_legend": [
        ("points", 1000, 30), ("points", 2000, 20), ("coins", 2000, 25), ("coins", 5000, 15), ("points", 5000, 10)
    ]
}

def show_gift_shop(user_id):
    row = get_user_row(user_id); points = row[1]
    text = f"🎁 فروشگاه گیفت باکس\n⭐ پوینت‌های تو: {points}\n\n"
    for key, g in GIFT_BOXES.items():
        text += f"{g['name']} {g['sticker']}\n🏷 تگ: {g['tag']}\n💰 قیمت: {g['cost']} پوینت\n📝 {g['desc']}\n\n"
    text += "برای خرید بنویس: گیفت <اسم>\nمثلاً: گیفت گیفت_عادی یا گیفت عادی"
    return text

def buy_gift(user_id, key):
    if key not in GIFT_BOXES:
        return "❌ گیفت نامعتبر! اسم‌های مجاز: gift_normal, gift_special, gift_epic, gift_awesome, gift_legend"
    cursor = DB.cursor()
    cursor.execute("SELECT points, gifts_opened FROM users WHERE user_id = ?", (user_id,))
    points, opened = cursor.fetchone()
    cost = GIFT_BOXES[key]["cost"]
    if points < cost:
        return f"❌ پوینت کافی نداری! نیاز: {cost}"
    cursor.execute("UPDATE users SET points = points - ?, gifts_opened = gifts_opened + 1 WHERE user_id = ?", (cost, user_id))
    DB.commit()
    rewards = GIFT_REWARDS[key]
    total_w = sum(w for _, _, w in rewards)
    r = random.uniform(0, total_w)
    cum = 0
    chosen = rewards[-1]
    for item, amount, w in rewards:
        cum += w
        if r <= cum: chosen = (item, amount, w); break
    item, amount, _ = chosen
    if item == "points":
        cursor.execute("UPDATE users SET points = points + ? WHERE user_id = ?", (amount, user_id))
        reward_text = f"⭐ {amount} پوینت"
    else:
        cursor.execute("UPDATE users SET coins = coins + ? WHERE user_id = ?", (amount, user_id))
        reward_text = f"🪙 {amount} سکه"
    DB.commit(); maybe_backup()
    g = GIFT_BOXES[key]
    return (f"{g['sticker']} {g['name']} باز شد!\n\n"
            f"🏷 تگ: {g['tag']}\n"
            f"📝 {g['desc']}\n\n"
            f"🎉 جایزه‌ی تو: {reward_text}")

SHOP_ITEMS = {
    "mult2": {"name": "ضریب دو برابر (دائمی)", "cost": 200, "desc": "امتیاز هر هاپ دو برابر می‌شود"},
    "energy": {"name": "پر کردن انرژی", "cost": 30, "desc": "انرژی را به ۱۰۰ می‌رساند"},
    "luck": {"name": "شانس +۱", "cost": 50, "desc": "شانس رویداد تصادفی را افزایش می‌دهد"},
    "shield": {"name": "سپر محافظ", "cost": 80, "desc": "در دوئل از تو محافظت می‌کند"}
}

def show_shop(user_id):
    row = get_user_row(user_id); coins = row[2]
    text = f"🛒 فروشگاه هاپ هاپ\n🪙 سکه‌های تو: {coins}\n\n"
    for key, item in SHOP_ITEMS.items():
        text += f"• {item['name']} — {item['cost']} سکه\n  {item['desc']}\n\n"
    text += "برای خرید بنویس: خرید mult2 یا خرید energy یا خرید luck یا خرید shield"
    return text

def buy(user_id, item):
    if item not in SHOP_ITEMS: return "آیتم نامعتبر!"
    cursor = DB.cursor()
    cursor.execute("SELECT coins, multiplier, luck, shield FROM users WHERE user_id = ?", (user_id,))
    coins, mult, luck, shield = cursor.fetchone(); cost = SHOP_ITEMS[item]["cost"]
    if coins < cost: return f"❌ سکه کافی نداری! نیاز: {cost}"
    if item == "mult2":
        if mult >= 2.0: return "قبلاً ضریب دو برابر رو داری!"
        cursor.execute("UPDATE users SET coins = coins - ?, multiplier = 2.0 WHERE user_id = ?", (cost, user_id))
        DB.commit(); maybe_backup(); return "✅ ضریب دو برابر فعال شد!"
    elif item == "energy":
        cursor.execute("UPDATE users SET coins = coins - ?, energy = 100, last_energy = ? WHERE user_id = ?", (cost, time.time(), user_id))
        DB.commit(); maybe_backup(); return "✅ انرژی پر شد!"
    elif item == "luck":
        cursor.execute("UPDATE users SET coins = coins - ?, luck = luck + 1 WHERE user_id = ?", (cost, user_id))
        DB.commit(); maybe_backup(); return f"✅ شانس تو شد {luck + 1}!"
    elif item == "shield":
        cursor.execute("UPDATE users SET coins = coins - ?, shield = shield + 1 WHERE user_id = ?", (cost, user_id))
        DB.commit(); maybe_backup(); return f"✅ سپر تو شد {shield + 1}!"

def show_mission(user_id):
    cursor = DB.cursor(); today = time.strftime("%Y-%m-%d")
    cursor.execute("SELECT hops_today, claimed FROM missions WHERE user_id = ? AND day = ?", (user_id, today))
    row = cursor.fetchone()
    if not row:
        cursor.execute("INSERT INTO missions (user_id, day) VALUES (?, ?)", (user_id, today)); DB.commit(); hops_today, claimed = 0, 0
    else: hops_today, claimed = row
    return (f"🎯 مأموریت امروز:\n\n🐾 {hops_today}/10 هاپ انجام بده\n🎁 جایزه: ۵۰ سکه + ۲۰ امتیاز\n\n"
            f"{'✅ انجام شده!' if hops_today >= 10 else 'هنوز کامل نشده'}")

def mission_hop_update(user_id):
    cursor = DB.cursor(); today = time.strftime("%Y-%m-%d")
    cursor.execute("INSERT OR IGNORE INTO missions (user_id, day) VALUES (?, ?)", (user_id, today))
    cursor.execute("UPDATE missions SET hops_today = hops_today + 1 WHERE user_id = ? AND day = ?", (user_id, today))
    DB.commit()

def claim_mission(user_id):
    cursor = DB.cursor(); today = time.strftime("%Y-%m-%d")
    cursor.execute("SELECT hops_today, claimed FROM missions WHERE user_id = ? AND day = ?", (user_id, today))
    row = cursor.fetchone()
    if not row: return "مأموریتی نداری!"
    hops_today, claimed = row
    if claimed: return "قبلاً جایزه مأموریت رو گرفتی!"
    if hops_today < 10: return f"هنوز کامل نشده! {hops_today}/10"
    cursor.execute("UPDATE missions SET claimed = 1 WHERE user_id = ? AND day = ?", (user_id, today))
    cursor.execute("UPDATE users SET coins = coins + 50, points = points + 20 WHERE user_id = ?", (user_id,))
    DB.commit(); maybe_backup(); return "🎁 جایزه مأموریت!\n🪙 ۵۰ سکه و ⭐ ۲۰ امتیاز گرفتی!"

def start_challenge(user_id, name):
    cursor = DB.cursor()
    cursor.execute("SELECT start_time, hops_count, finished FROM challenges WHERE user_id = ?", (user_id,))
    row = cursor.fetchone(); now = time.time()
    if row and not row[2] and now - row[0] < 60:
        remaining = int(60 - (now - row[0])); return f"⏳ چالش هاپویی فعاله!\n🐾 {row[1]}/10 هاپ در {remaining} ثانیه باقی‌مانده"
    cursor.execute("INSERT OR REPLACE INTO challenges (user_id, start_time, hops_count, finished) VALUES (?, ?, 0, 0)", (user_id, now))
    DB.commit()
    return ("⚡ چالش هاپویی شروع شد!\n\n🎯 در ۶۰ ثانیه، ۱۰ بار هاپ کن!\n"
            "🎁 جایزه: ۱۰۰ سکه + ۵۰ امتیاز\n\nسریع شروع کن! هر بار بنویس: هاپ یا هاپ هاپ")

def update_challenge(user_id):
    cursor = DB.cursor()
    cursor.execute("SELECT start_time, hops_count, finished FROM challenges WHERE user_id = ?", (user_id,))
    row = cursor.fetchone()
    if not row or row[2]: return None
    start_time, hops_count, _ = row; now = time.time()
    if now - start_time > 60:
        cursor.execute("UPDATE challenges SET finished = 1 WHERE user_id = ?", (user_id,)); DB.commit()
        if hops_count >= 10:
            cursor.execute("UPDATE users SET coins = coins + 100, points = points + 50 WHERE user_id = ?", (user_id,))
            DB.commit(); maybe_backup(); return "🎉 چالش هاپویی رو بردی!\n🪙 ۱۰۰ سکه و ⭐ ۵۰ امتیاز گرفتی!"
        return f"⏰ زمان تمام شد! فقط {hops_count}/10 هاپ زدی."
    hops_count += 1
    cursor.execute("UPDATE challenges SET hops_count = ? WHERE user_id = ?", (hops_count, user_id)); DB.commit()
    if hops_count >= 10:
        cursor.execute("UPDATE challenges SET finished = 1 WHERE user_id = ?", (user_id,))
        cursor.execute("UPDATE users SET coins = coins + 100, points = points + 50 WHERE user_id = ?", (user_id,))
        DB.commit(); maybe_backup(); return "🎉 چالش هاپویی رو بردی!\n🪙 ۱۰۰ سکه و ⭐ ۵۰ امتیاز گرفتی!"
    return f"🐾 {hops_count}/10 هاپ — ادامه بده!"

def lottery(user_id):
    cursor = DB.cursor()
    cursor.execute("SELECT coins FROM users WHERE user_id = ?", (user_id,))
    coins = cursor.fetchone()[0]
    if coins < 50: return "❌ حداقل ۵۰ سکه برای قرعه‌کشی نیاز است!"
    cursor.execute("UPDATE users SET coins = coins - 50 WHERE user_id = ?", (user_id,)); DB.commit()
    roll = random.random()
    if roll < 0.05:
        cursor.execute("UPDATE users SET coins = coins + 1000 WHERE user_id = ?", (user_id,)); DB.commit(); maybe_backup(); return "🎉 برنده‌ی جکپات! ۱۰۰۰ سکه گرفتی!"
    elif roll < 0.2:
        cursor.execute("UPDATE users SET coins = coins + 200 WHERE user_id = ?", (user_id,)); DB.commit(); maybe_backup(); return "🎰 بردی! ۲۰۰ سکه گرفتی!"
    elif roll < 0.5:
        cursor.execute("UPDATE users SET coins = coins + 80 WHERE user_id = ?", (user_id,)); DB.commit(); maybe_backup(); return "🎰 بردی! ۸۰ سکه گرفتی!"
    else: maybe_backup(); return "🎰 باختی! دفعه بعد شانس بیار."

def work(user_id):
    cursor = DB.cursor()
    cursor.execute("SELECT last_work, coins FROM users WHERE user_id = ?", (user_id,))
    last_work, coins = cursor.fetchone(); now = time.time()
    if now - last_work < 28800:
        remaining = int(28800 - (now - last_work)); hours = remaining // 3600; minutes = (remaining % 3600) // 60
        return f"⏳ تا کار بعدی {hours} ساعت و {minutes} دقیقه مانده."
    gain = random.randint(30, 80)
    cursor.execute("UPDATE users SET coins = coins + ?, last_work = ? WHERE user_id = ?", (gain, now, user_id))
    DB.commit(); maybe_backup(); return f"💼 کارت رو انجام دادی و {gain} سکه گرفتی!"

PETS = ["🐶 سگ", "🐱 گربه", "🐰 خرگوش", "🦊 روباه", "🐼 پاندا", "🦁 شیر"]

def pet_menu(user_id):
    cursor = DB.cursor()
    cursor.execute("SELECT pet, pet_level, hops FROM users WHERE user_id = ?", (user_id,))
    pet, pet_level, hops = cursor.fetchone()
    if pet: return f"🐾 حیوان خانگی تو: {pet} (سطح {pet_level})\nهر بار هاپ {pet_level} امتیاز اضافه می‌ده."
    if hops >= 50:
        new_pet = random.choice(PETS)
        cursor.execute("UPDATE users SET pet = ?, pet_level = 1 WHERE user_id = ?", (new_pet, user_id))
        DB.commit(); maybe_backup(); return f"🎉 تبریک! حیوان خانگی جدیدت: {new_pet}!"
    return f"🐾 هنوز حیوان خانگی نداری! باید {50 - hops} هاپ دیگر بزنی."

def feed_pet(user_id):
    cursor = DB.cursor()
    cursor.execute("SELECT pet, pet_level, coins FROM users WHERE user_id = ?", (user_id,))
    pet, pet_level, coins = cursor.fetchone()
    if not pet: return "اول باید حیوان خانگی بگیری!"
    if coins < 50: return "❌ حداقل ۵۰ سکه برای غذا نیاز است!"
    cursor.execute("UPDATE users SET coins = coins - 50, pet_level = pet_level + 1 WHERE user_id = ?", (user_id,))
    DB.commit(); maybe_backup(); return f"🍖 {pet} غذا خورد و سطحش شد {pet_level + 1}!"

def invite_link(user_id):
    return f"https://t.me/share/url?url=https://t.me/YOUR_BOT_USERNAME?start=ref_{user_id}"

def handle_referral(user_id, name, payload):
    if not payload.startswith("ref_"): return
    try: inviter = int(payload.replace("ref_", ""))
    except ValueError: return
    if inviter == user_id: return
    cursor = DB.cursor()
    cursor.execute("SELECT invited_by FROM users WHERE user_id = ?", (user_id,))
    row = cursor.fetchone()
    if row and row[0]: return
    cursor.execute("UPDATE users SET invited_by = ? WHERE user_id = ?", (inviter, user_id))
    cursor.execute("UPDATE users SET coins = coins + 30, points = points + 15, invites = invites + 1 WHERE user_id = ?", (inviter,))
    DB.commit(); maybe_backup()

def duel_menu(user_id):
    cursor = DB.cursor()
    cursor.execute("""SELECT id, opponent, challenger_score, status FROM duels
        WHERE (challenger = ? OR opponent = ?) AND status != 'done' ORDER BY id DESC LIMIT 5""", (user_id, user_id))
    rows = cursor.fetchall(); text = "⚔️ دوئل‌ها\n\n"
    if not rows: text += "دوئلی نداری!\n"
    else:
        for r in rows: text += f"#{r[0]} — وضعیت: {r[3]}\n"
    text += "\nبرای شروع دوئل: دوئل <آیدی عددی حریف>"
    return text

def start_duel(challenger_id, challenger_name, opponent_id):
    if challenger_id == opponent_id: return "نمی‌تونی با خودت دوئل کنی!"
    cursor = DB.cursor()
    cursor.execute("SELECT user_id FROM users WHERE user_id = ?", (opponent_id,))
    if not cursor.fetchone(): return "این کاربر در بات نیست!"
    cursor.execute("INSERT INTO duels (challenger, opponent, challenger_score, opponent_score, created) VALUES (?, ?, 0, 0, ?)", (challenger_id, opponent_id, time.time()))
    DB.commit(); return f"⚔️ دوئل با {opponent_id} شروع شد!"

def handle_callback(callback):
    cid = callback["id"]; user_id = callback["from"]["id"]; name = callback["from"].get("first_name", "بازیکن")
    chat_id = callback["message"]["chat"]["id"]; message_id = callback["message"]["message_id"]; data = callback.get("data", "")
    get_user(user_id, name)
    if data == "profile": edit(chat_id, message_id, profile(user_id), main_keyboard())
    elif data == "top": edit(chat_id, message_id, leaderboard(), main_keyboard())
    elif data == "daily": edit(chat_id, message_id, daily(user_id, chat_id), main_keyboard())
    elif data == "shop": edit(chat_id, message_id, show_shop(user_id), main_keyboard())
    elif data == "mission": edit(chat_id, message_id, show_mission(user_id), main_keyboard())
    elif data == "duel": edit(chat_id, message_id, duel_menu(user_id), main_keyboard())
    elif data == "invite": edit(chat_id, message_id, f"👥 دعوت دوستان\n\nلینک دعوت:\n{invite_link(user_id)}", main_keyboard())
    elif data == "gift": edit(chat_id, message_id, show_gift_shop(user_id), main_keyboard())
    elif data == "hop":
        result = give_hop(user_id, name); mission_hop_update(user_id); challenge_result = update_challenge(user_id)
        edit(chat_id, message_id, result, main_keyboard())
        if challenge_result: send(chat_id, challenge_result, main_keyboard())
    answer_callback(cid)

def handle_message(message):
    chat_id = message["chat"]["id"]; user = message.get("from", {}
