import json
import time
import sqlite3
import urllib.request
import urllib.parse
import urllib.error
import random
import traceback

TOKEN ="9082106805:AAETWDcT3VL2wQmiRNCXg_ZXtC_p4T1qjnc"
API_URL = "https://api.telegram.org/bot" + TOKEN + "/"

DB = sqlite3.connect("hophop.db", check_same_thread=False)


def migrate_db():
    cursor = DB.cursor()
    cursor.execute("PRAGMA table_info(users)")
    cols = [row[1] for row in cursor.fetchall()]
    needed = {
        "level": "INTEGER DEFAULT 1",
        "energy": "INTEGER DEFAULT 100",
        "last_energy": "REAL DEFAULT 0",
        "multiplier": "REAL DEFAULT 1.0",
        "invited_by": "INTEGER DEFAULT 0",
        "invites": "INTEGER DEFAULT 0",
        "last_daily": "TEXT DEFAULT ''"
    }
    for col, definition in needed.items():
        if col not in cols:
            cursor.execute(f"ALTER TABLE users ADD COLUMN {col} {definition}")
    DB.commit()


migrate_db()

DB.execute("""
CREATE TABLE IF NOT EXISTS users (
    user_id INTEGER PRIMARY KEY,
    name TEXT,
    points INTEGER DEFAULT 0,
    coins INTEGER DEFAULT 0,
    hops INTEGER DEFAULT 0,
    level INTEGER DEFAULT 1,
    energy INTEGER DEFAULT 100,
    last_hop REAL DEFAULT 0,
    last_energy REAL DEFAULT 0,
    multiplier REAL DEFAULT 1.0,
    invited_by INTEGER DEFAULT 0,
    invites INTEGER DEFAULT 0,
    last_daily TEXT DEFAULT ''
)
""")

DB.execute("""
CREATE TABLE IF NOT EXISTS missions (
    user_id INTEGER,
    day TEXT,
    hops_today INTEGER DEFAULT 0,
    claimed INTEGER DEFAULT 0,
    PRIMARY KEY (user_id, day)
)
""")

DB.execute("""
CREATE TABLE IF NOT EXISTS duels (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    challenger INTEGER,
    opponent INTEGER,
    challenger_score INTEGER DEFAULT 0,
    opponent_score INTEGER DEFAULT 0,
    status TEXT DEFAULT 'pending',
    created REAL
)
""")

DB.execute("""
CREATE TABLE IF NOT EXISTS challenges (
    user_id INTEGER PRIMARY KEY,
    start_time REAL,
    hops_count INTEGER DEFAULT 0,
    finished INTEGER DEFAULT 0
)
""")
DB.commit()


def api(method, data=None):
    if data is None:
        data = {}
    url = API_URL + method
    body = urllib.parse.urlencode(data).encode("utf-8")
    request = urllib.request.Request(
        url, data=body,
        headers={"User-Agent": "HopHopBot/2.0"}
    )
    try:
        with urllib.request.urlopen(request, timeout=40) as response:
            result = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        body_text = e.read().decode("utf-8", errors="replace")
        print("HTTPError در", method, ":", e.code, body_text)
        raise Exception(f"HTTP {e.code}: {body_text}")
    if not result.get("ok"):
        raise Exception(result.get("description", "Telegram API error"))
    return result["result"]


def send(chat_id, text, keyboard=None):
    try:
        data = {"chat_id": chat_id, "text": text}
        if keyboard:
            data["reply_markup"] = json.dumps(keyboard, ensure_ascii=False)
        api("sendMessage", data)
    except Exception as e:
        print("sendMessage خطا:", e)
        print("chat_id:", chat_id)
        print("متن:", repr(text[:120]))


def edit(chat_id, message_id, text, keyboard=None):
    data = {"chat_id": chat_id, "message_id": message_id, "text": text}
    if keyboard:
        data["reply_markup"] = json.dumps(keyboard, ensure_ascii=False)
    try:
        api("editMessageText", data)
    except Exception as e:
        print("editMessageText خطا:", e)
        send(chat_id, text, keyboard)


def answer_callback(callback_id, text=""):
    try:
        api("answerCallbackQuery", {"callback_query_id": callback_id, "text": text})
    except Exception:
        pass


def main_keyboard():
    return {
        "keyboard": [
            [{"text": "🐰 هاپ"}, {"text": "👤 پروفایل"}],
            [{"text": "🏆 هاپویی"}, {"text": "🎁 جایزه روزانه"}],
            [{"text": "🛒 فروشگاه"}, {"text": "🎯 مأموریت"}],
            [{"text": "⚔️ دوئل"}, {"text": "👥 دعوت دوستان"}],
            [{"text": "⚡ چالش هاپویی"}]
        ],
        "resize_keyboard": True
    }


def get_user(user_id, name):
    cursor = DB.cursor()
    cursor.execute("SELECT * FROM users WHERE user_id = ?", (user_id,))
    user = cursor.fetchone()
    if user is None:
        cursor.execute(
            "INSERT INTO users (user_id, name) VALUES (?, ?)",
            (user_id, name)
        )
        DB.commit()
    else:
        cursor.execute(
            "UPDATE users SET name = ? WHERE user_id = ?",
            (name, user_id)
        )
        DB.commit()


def get_user_row(user_id):
    cursor = DB.cursor()
    cursor.execute("""
        SELECT name, points, coins, hops, level, energy, multiplier,
               invites, last_daily
        FROM users WHERE user_id = ?
    """, (user_id,))
    return cursor.fetchone()


def refill_energy(user_id):
    cursor = DB.cursor()
    cursor.execute(
        "SELECT energy, last_energy FROM users WHERE user_id = ?",
        (user_id,)
    )
    row = cursor.fetchone()
    if not row:
        return
    energy, last = row
    now = time.time()
    if energy < 100:
        gained = int((now - last) / 30)
        if gained > 0:
            new_energy = min(100, energy + gained)
            cursor.execute(
                "UPDATE users SET energy = ?, last_energy = ? WHERE user_id = ?",
                (new_energy, now, user_id)
            )
            DB.commit()


def give_hop(user_id, name):
    get_user(user_id, name)
    refill_energy(user_id)
    cursor = DB.cursor()
    cursor.execute(
        "SELECT last_hop, energy, multiplier, level FROM users WHERE user_id = ?",
        (user_id,)
    )
    last_hop, energy, mult, level = cursor.fetchone()
    now = time.time()

    if now - last_hop < 3:
        return "⏳ یکم صبر کن و دوباره هاپ کن!"

    if energy < 5:
        return "🔋 انرژی کافی نداری! کمی صبر کن تا پر شود."

    gain = int(random.randint(1, 3) * mult)
    cursor.execute("""
        UPDATE users
        SET points = points + ?,
            coins = coins + ?,
            hops = hops + 1,
            energy = energy - 5,
            last_hop = ?,
            last_energy = CASE WHEN last_energy = 0 THEN ? ELSE last_energy END
        WHERE user_id = ?
    """, (gain, gain, now, now, user_id))

    cursor.execute("SELECT points FROM users WHERE user_id = ?", (user_id,))
    total_points = cursor.fetchone()[0]
    new_level = 1 + total_points // 50
    if new_level > level:
        cursor.execute(
            "UPDATE users SET level = ? WHERE user_id = ?",
            (new_level, user_id)
        )
        DB.commit()
        extra = f"\n🎉 سطحت شد {new_level}!"
        return (
            f"🐰 هاپ هاپ!\n⭐ {gain} امتیاز گرفتی!\n"
            f"🪙 {gain} سکه گرفتی!\n🔋 ۵ انرژی مصرف شد.{extra}"
        )

    DB.commit()
    return (
        f"🐰 هاپ هاپ!\n⭐ {gain} امتیاز گرفتی!\n"
        f"🪙 {gain} سکه گرفتی!\n🔋 ۵ انرژی مصرف شد."
    )


def profile(user_id):
    refill_energy(user_id)
    row = get_user_row(user_id)
    if not row:
        return "هنوز پروفایلی نداری!"
    name, points, coins, hops, level, energy, mult, invites, _ = row
    return (
        "🐰 پروفایل هاپ هاپ\n\n"
        f"👤 نام: {name}\n"
        f"🏅 سطح: {level}\n"
        f"⭐ امتیاز: {points}\n"
        f"🪙 سکه: {coins}\n"
        f"🐾 تعداد هاپ: {hops}\n"
        f"🔋 انرژی: {energy}/100\n"
        f"⚡ ضریب: x{mult}\n"
        f"👥 دعوت‌شده‌ها: {invites}"
    )


def leaderboard():
    cursor = DB.cursor()
    cursor.execute("""
        SELECT name, points, level
        FROM users
        ORDER BY points DESC
        LIMIT 10
    """)
    users = cursor.fetchall()
    if not users:
        return "هنوز کسی امتیازی نگرفته!"
    result = "🏆 برترین‌های هاپویی:\n\n"
    for i, u in enumerate(users, start=1):
        result += f"{i}. {u[0]} — {u[1]} امتیاز (سطح {u[2]})\n"
    return result


def daily(user_id, chat_id):
    cursor = DB.cursor()
    today = time.strftime("%Y-%m-%d")
    cursor.execute(
        "SELECT last_daily FROM users WHERE user_id = ?",
        (user_id,)
    )
    row = cursor.fetchone()
    if row and row[0] == today:
        return "🎁 جایزه امروزت رو قبلاً گرفتی!"
    cursor.execute("""
        UPDATE users
        SET coins = coins + 20,
            points = points + 10,
            last_daily = ?
        WHERE user_id = ?
    """, (today, user_id))
    DB.commit()
    return "🎁 جایزه روزانه!\n🪙 ۲۰ سکه و ⭐ ۱۰ امتیاز گرفتی!"


SHOP_ITEMS = {
    "mult2": {"name": "ضریب دو برابر (دائمی)", "cost": 200, "desc": "امتیاز هر هاپ دو برابر می‌شود"},
    "energy": {"name": "پر کردن انرژی", "cost": 30, "desc": "انرژی را به ۱۰۰ می‌رساند"},
}


def show_shop(user_id):
    row = get_user_row(user_id)
    coins = row[2]
    text = f"🛒 فروشگاه هاپ هاپ\n🪙 سکه‌های تو: {coins}\n\n"
    for key, item in SHOP_ITEMS.items():
        text += f"• {item['name']} — {item['cost']} سکه\n  {item['desc']}\n\n"
    text += "برای خرید بنویس: خرید mult2 یا خرید energy"
    return text


def buy(user_id, item):
    if item not in SHOP_ITEMS:
        return "آیتم نامعتبر!"
    cursor = DB.cursor()
    cursor.execute(
        "SELECT coins, multiplier FROM users WHERE user_id = ?",
        (user_id,)
    )
    coins, mult = cursor.fetchone()
    cost = SHOP_ITEMS[item]["cost"]
    if coins < cost:
        return f"❌ سکه کافی نداری! نیاز: {cost}"
    if item == "mult2":
        if mult >= 2.0:
            return "قبلاً ضریب دو برابر رو داری!"
        cursor.execute(
            "UPDATE users SET coins = coins - ?, multiplier = 2.0 WHERE user_id = ?",
            (cost, user_id)
        )
        DB.commit()
        return "✅ ضریب دو برابر فعال شد!"
    elif item == "energy":
        cursor.execute(
            "UPDATE users SET coins = coins - ?, energy = 100, last_energy = ? WHERE user_id = ?",
            (cost, time.time(), user_id)
        )
        DB.commit()
        return "✅ انرژی پر شد!"


def show_mission(user_id):
    cursor = DB.cursor()
    today = time.strftime("%Y-%m-%d")
    cursor.execute("""
        SELECT hops_today, claimed FROM missions
        WHERE user_id = ? AND day = ?
    """, (user_id, today))
    row = cursor.fetchone()
    if not row:
        cursor.execute(
            "INSERT INTO missions (user_id, day) VALUES (?, ?)",
            (user_id, today)
        )
        DB.commit()
        hops_today, claimed = 0, 0
    else:
        hops_today, claimed = row
    return (
        f"🎯 مأموریت امروز:\n\n"
        f"🐾 {hops_today}/10 هاپ انجام بده\n"
        f"🎁 جایزه: ۵۰ سکه + ۲۰ امتیاز\n\n"
        f"{'✅ انجام شده!' if hops_today >= 10 else 'هنوز کامل نشده'}"
    )


def mission_hop_update(user_id):
    cursor = DB.cursor()
    today = time.strftime("%Y-%m-%d")
    cursor.execute("""
        INSERT OR IGNORE INTO missions (user_id, day) VALUES (?, ?)
    """, (user_id, today))
    cursor.execute("""
        UPDATE missions SET hops_today = hops_today + 1
        WHERE user_id = ? AND day = ?
    """, (user_id, today))
    DB.commit()


def claim_mission(user_id):
    cursor = DB.cursor()
    today = time.strftime("%Y-%m-%d")
    cursor.execute("""
        SELECT hops_today, claimed FROM missions
        WHERE user_id = ? AND day = ?
    """, (user_id, today))
    row = cursor.fetchone()
    if not row:
        return "مأموریتی نداری!"
    hops_today, claimed = row
    if claimed:
        return "قبلاً جایزه مأموریت رو گرفتی!"
    if hops_today < 10:
        return f"هنوز کامل نشده! {hops_today}/10"
    cursor.execute("""
        UPDATE missions SET claimed = 1
        WHERE user_id = ? AND day = ?
    """, (user_id, today))
    cursor.execute("""
        UPDATE users SET coins = coins + 50, points = points + 20
        WHERE user_id = ?
    """, (user_id,))
    DB.commit()
    return "🎁 جایزه مأموریت!\n🪙 ۵۰ سکه و ⭐ ۲۰ امتیاز گرفتی!"


def start_challenge(user_id, name):
    cursor = DB.cursor()
    cursor.execute(
        "SELECT start_time, hops_count, finished FROM challenges WHERE user_id = ?",
        (user_id,)
    )
    row = cursor.fetchone()
    now = time.time()

    if row and not row[2] and now - row[0] < 60:
        remaining = int(60 - (now - row[0]))
        return (
            f"⏳ چالش هاپویی فعاله!\n"
            f"🐾 {row[1]}/10 هاپ در {remaining} ثانیه باقی‌مانده\n"
            f"سریع‌تر هاپ کن!"
        )

    cursor.execute("""
        INSERT OR REPLACE INTO challenges (user_id, start_time, hops_count, finished)
        VALUES (?, ?, 0, 0)
    """, (user_id, now))
    DB.commit()
    return (
        "⚡ چالش هاپویی شروع شد!\n\n"
        "🎯 در ۶۰ ثانیه، ۱۰ بار هاپ کن!\n"
        "🎁 جایزه: ۱۰۰ سکه + ۵۰ امتیاز\n\n"
        "سریع شروع کن! هر بار بنویس: هاپ یا هاپ هاپ"
    )


def update_challenge(user_id):
    cursor = DB.cursor()
    cursor.execute(
        "SELECT start_time, hops_count, finished FROM challenges WHERE user_id = ?",
        (user_id,)
    )
    row = cursor.fetchone()
    if not row or row[2]:
        return None
    start_time, hops_count, _ = row
    now = time.time()

    if now - start_time > 60:
        cursor.execute(
            "UPDATE challenges SET finished = 1 WHERE user_id = ?",
            (user_id,)
        )
        DB.commit()
        if hops_count >= 10:
            cursor.execute("""
                UPDATE users SET coins = coins + 100, points = points + 50
                WHERE user_id = ?
            """, (user_id,))
            DB.commit()
            return "🎉 چالش هاپویی رو بردی!\n🪙 ۱۰۰ سکه و ⭐ ۵۰ امتیاز گرفتی!"
        return f"⏰ زمان تمام شد! فقط {hops_count}/10 هاپ زدی."

    hops_count += 1
    cursor.execute(
        "UPDATE challenges SET hops_count = ? WHERE user_id = ?",
        (hops_count, user_id)
    )
    DB.commit()

    if hops_count >= 10:
        cursor.execute(
            "UPDATE challenges SET finished = 1 WHERE user_id = ?",
            (user_id,)
        )
        cursor.execute("""
            UPDATE users SET coins = coins + 100, points = points + 50
            WHERE user_id = ?
        """, (user_id,))
        DB.commit()
        return "🎉 چالش هاپویی رو بردی!\n🪙 ۱۰۰ سکه و ⭐ ۵۰ امتیاز گرفتی!"

    return f"🐾 {hops_count}/10 هاپ — ادامه بده!"


def invite_link(user_id):
    return f"https://t.me/share/url?url=https://t.me/YOUR_BOT_USERNAME?start=ref_{user_id}"


def handle_referral(user_id, name, payload):
    if not payload.startswith("ref_"):
        return
    try:
        inviter = int(payload.replace("ref_", ""))
    except ValueError:
        return
    if inviter == user_id:
        return
    cursor = DB.cursor()
    cursor.execute(
        "SELECT invited_by FROM users WHERE user_id = ?",
        (user_id,)
    )
    row = cursor.fetchone()
    if row and row[0]:
        return
    cursor.execute(
        "UPDATE users SET invited_by = ? WHERE user_id = ?",
        (inviter, user_id)
    )
    cursor.execute("""
        UPDATE users SET coins = coins + 30, points = points + 15, invites = invites + 1
        WHERE user_id = ?
    """, (inviter,))
    DB.commit()


def duel_menu(user_id):
    cursor = DB.cursor()
    cursor.execute("""
        SELECT id, opponent, challenger_score, status
        FROM duels
        WHERE (challenger = ? OR opponent = ?) AND status != 'done'
        ORDER BY id DESC LIMIT 5
    """, (user_id, user_id))
    rows = cursor.fetchall()
    text = "⚔️ دوئل‌ها\n\n"
    if not rows:
        text += "دوئلی نداری!\n"
    else:
        for r in rows:
            text += f"#{r[0]} — وضعیت: {r[3]}\n"
    text += "\nبرای شروع دوئل: دوئل <آیدی عددی حریف>"
    return text


def start_duel(challenger_id, challenger_name, opponent_id):
    if challenger_id == opponent_id:
        return "نمی‌تونی با خودت دوئل کنی!"
    cursor = DB.cursor()
    cursor.execute(
        "SELECT user_id FROM users WHERE user_id = ?",
        (opponent_id,)
    )
    if not cursor.fetchone():
        return "این کاربر در بات نیست!"
    cursor.execute("""
        INSERT INTO duels (challenger, opponent, challenger_score, opponent_score, created)
        VALUES (?, ?, 0, 0, ?)
    """, (challenger_id, opponent_id, time.time()))
    DB.commit()
    return f"⚔️ دوئل با {opponent_id} شروع شد!"


def handle_callback(callback):
    cid = callback["id"]
    user_id = callback["from"]["id"]
    name = callback["from"].get("first_name", "بازیکن")
    chat_id = callback["message"]["chat"]["id"]
    message_id = callback["message"]["message_id"]
    data = callback.get("data", "")

    get_user(user_id, name)

    if data == "profile":
        edit(chat_id, message_id, profile(user_id), main_keyboard())
        answer_callback(cid)
    elif data == "top":
        edit(chat_id, message_id, leaderboard(), main_keyboard())
        answer_callback(cid)
    elif data == "daily":
        edit(chat_id, message_id, daily(user_id, chat_id), main_keyboard())
        answer_callback(cid)
    elif data == "shop":
        edit(chat_id, message_id, show_shop(user_id), main_keyboard())
        answer_callback(cid)
    elif data == "mission":
        edit(chat_id, message_id, show_mission(user_id), main_keyboard())
        answer_callback(cid)
    elif data == "duel":
        edit(chat_id, message_id, duel_menu(user_id), main_keyboard())
        answer_callback(cid)
    elif data == "invite":
        text = f"👥 دعوت دوستان\n\nلینک دعوت:\n{invite_link(user_id)}"
        edit(chat_id, message_id, text, main_keyboard())
        answer_callback(cid)
    elif data == "hop":
        result = give_hop(user_id, name)
        mission_hop_update(user_id)
        challenge_result = update_challenge(user_id)
        answer_callback(cid, result)
        edit(chat_id, message_id, result, main_keyboard())
        if challenge_result:
            send(chat_id, challenge_result, main_keyboard())
    else:
        answer_callback(cid)


def handle_message(message):
    chat_id = message["chat"]["id"]
    user = message.get("from", {})
    user_id = user.get("id")
    if user_id is None:
        return
    name = user.get("first_name", "بازیکن")
    text = message.get("text", "").strip()
    print("پیام از", user_id, ":", repr(text))

    get_user(user_id, name)

    if text.startswith("/start"):
        parts = text.split()
        if len(parts) > 1:
            handle_referral(user_id, name, parts[1])
        send(
            chat_id,
            "سلام! 🐰 به بات هاپ هاپ خوش اومدی!\n\n"
            "از دکمه‌های زیر استفاده کن:",
            main_keyboard()
        )

    elif text == "/help":
        send(
            chat_id,
            "🐰 راهنمای هاپ هاپ\n\n"
            "🐰 هاپ — گرفتن امتیاز و سکه\n"
            "🐰 هاپ هاپ — همان هاپ\n"
            "🏆 هاپویی — جدول برترین‌ها\n"
            "⚡ چالش هاپویی — چالش ۶۰ ثانیه‌ای\n"
            "👤 پروفایل — اطلاعات تو\n"
            "🎁 جایزه روزانه\n"
            "🛒 فروشگاه — خرید آیتم\n"
            "🎯 مأموریت — مأموریت روزانه\n"
            "⚔️ دوئل — مسابقه با کاربران\n"
            "👥 دعوت دوستان\n\n"
            "دستورها:\n"
            "هاپ یا هاپ هاپ — گرفتن امتیاز\n"
            "هاپویی — جدول برترین‌ها\n"
            "چالش هاپویی — شروع چالش\n"
            "خرید <آیتم> — خرید از فروشگاه\n"
            "دوئل <آیدی> — شروع دوئل\n"
            "جایزه — گرفتن جایزه مأموریت",
            main_keyboard()
        )

    elif text in ("هاپ", "هاپ هاپ", "/hop", "🐰 هاپ"):
        result = give_hop(user_id, name)
        mission_hop_update(user_id)
        challenge_result = update_challenge(user_id)
        send(chat_id, result, main_keyboard())
        if challenge_result:
            send(chat_id, challenge_result, main_keyboard())

    elif text in ("هاپویی", "/leaderboard", "🏆 هاپویی", "🏆 برترین‌ها", "/top"):
        send(chat_id, leaderboard(), main_keyboard())

    elif text in ("چالش هاپویی", "/challenge", "⚡ چالش هاپویی"):
        send(chat_id, start_challenge(user_id, name), main_keyboard())

    elif text == "/profile" or text == "👤 پروفایل":
        send(chat_id, profile(user_id), main_keyboard())

    elif text == "/daily" or text == "🎁 جایزه روزانه":
        send(chat_id, daily(user_id, chat_id), main_keyboard())

    elif text == "/shop" or text == "🛒 فروشگاه":
        send(chat_id, show_shop(user_id), main_keyboard())

    elif text == "/mission" or text == "🎯 مأموریت":
        send(chat_id, show_mission(user_id), main_keyboard())

    elif text == "جایزه" or text == "/claim":
        send(chat_id, claim_mission(user_id), main_keyboard())

    elif text == "⚔️ دوئل" or text == "/duel":
        send(chat_id, duel_menu(user_id), main_keyboard())

    elif text.startswith("دوئل "):
        try:
            opponent = int(text.split()[1])
        except (ValueError, IndexError):
            send(chat_id, "فرمت درست: دوئل <آیدی عددی>")
            return
        send(chat_id, start_duel(user_id, name, opponent), main_keyboard())

    elif text.startswith("خرید "):
        item = text.split()[1] if len(text.split()) > 1 else ""
        send(chat_id, buy(user_id, item), main_keyboard())

    elif text == "/invite" or text == "👥 دعوت دوستان":
        send(chat_id, f"👥 دعوت دوستان\n\nلینک دعوت:\n{invite_link(user_id)}", main_keyboard())

    else:
        pass


def main():
    if TOKEN == "توکن_بات_خودت" or not TOKEN.strip():
        print("اول توکن بات را داخل TOKEN قرار بده!")
        return

    print("🐰 بات هاپ هاپ ۲.۰ در حال اتصال است...")
    try:
        api("deleteWebhook", {"drop_pending_updates": "true"})
        offset = 0
        print("بات آماده است!")

        while True:
            try:
                updates = api("getUpdates", {"offset": offset, "timeout": 25})
                if updates:
                    print("دریافت شد", len(updates), "آپدیت")
                for update in updates:
                    offset = update["update_id"] + 1
                    if "message" in update:
                        try:
                            handle_message(update["message"])
                        except Exception as e:
                            print("خطا در پیام:", e)
                            traceback.print_exc()
                    elif "callback_query" in update:
                        try:
                            handle_callback(update["callback_query"])
                        except Exception as e:
                            print("خطا در callback:", e)
                            traceback.print_exc()
            except Exception as e:
                print("خطای اتصال:", e)
                time.sleep(5)
    except KeyboardInterrupt:
        print("بات متوقف شد.")
    except Exception as e:
        print("خطای اصلی:", e)
        traceback.print_exc()


if __name__ == "__main__":
    main()
