def profile(uid):
    refill_energy(uid); row = get_user_row(uid)
    if not row: return "هنوز پروفایلی نداری!"
    name, points, coins, hops, level, energy, mult, invites, _, pet, pet_level, _, luck, shield, go, achs = row
    pet_str = f"{pet} (سطح {pet_level})" if pet else "نداری"
    ach_list = json.loads(achs) if achs else []
    ach_str = "، ".join(ach_list) if ach_list else "نداری"
    return (f"🐰 پروفایل هاپ هاپ\n\n👤 نام: {name}\n🏅 سطح: {level}\n⭐ امتیاز: {points}\n"
            f"🪙 سکه: {coins}\n🐾 تعداد هاپ: {hops}\n🔋 انرژی: {energy}/100\n"
            f"⚡ ضریب: x{mult}\n👥 دعوت‌شده‌ها: {invites}\n🐕 حیوان خانگی: {pet_str}\n"
            f"🍀 شانس: {luck}\n🛡 سپر: {shield}\n🎁 گیفت‌های باز شده: {go}\n🏅 دستاوردها: {ach_str}")

def leaderboard():
    cur = DB.cursor(); cur.execute("SELECT name, points, level FROM users ORDER BY points DESC LIMIT 10")
    users = cur.fetchall()
    if not users: return "هنوز کسی امتیازی نگرفته!"
    result = "🏆 برترین‌های هاپویی:\n\n"
    for i, u in enumerate(users, 1): result += f"{i}. {u[0]} — {u[1]} امتیاز (سطح {u[2]})\n"
    return result

def daily(uid, chat_id):
    cur = DB.cursor(); today = time.strftime("%Y-%m-%d")
    cur.execute("SELECT last_daily FROM users WHERE user_id = ?", (uid,))
    row = cur.fetchone()
    if row and row[0] == today: return "🎁 جایزه امروزت رو قبلاً گرفتی!"
    cur.execute("UPDATE users SET coins = coins + 20, points = points + 10, last_daily = ? WHERE user_id = ?", (today, uid))
    DB.commit(); maybe_backup()
    return "🎁 جایزه روزانه!\n🪙 ۲۰ سکه و ⭐ ۱۰ امتیاز گرفتی!"

GIFT_BOXES = {
    "gift_normal": {"name": "📦 گیفت عادی", "cost": 100, "tag": "🟢 عادی", "sticker": "📦", "desc": "گیفت ساده با شانس کم. برای شروع خوبه."},
    "gift_special": {"name": "💎 گیفت ویژه", "cost": 300, "tag": "🔵 ویژه", "sticker": "💠", "desc": "شانس بیشتر برای جایزه‌های بهتر."},
    "gift_epic": {"name": "🔥 گیفت حماسی", "cost": 700, "tag": "🟣 حماسی", "sticker": "💥", "desc": "جایزه‌های حماسی با شانس بالا!"},
    "gift_awesome": {"name": "⚡ گیفت فوق‌العاده", "cost": 1500, "tag": "🟠 فوق‌العاده", "sticker": "🌋", "desc": "جایزه‌های خفن و نادر!"},
    "gift_legend": {"name": "👑 گیفت افسانه‌ای", "cost": 3000, "tag": "🔴 افسانه‌ای", "sticker": "🏆", "desc": "نادرترین گیفت با بهترین جایزه‌ها!"}
}
GIFT_REWARDS = {
    "gift_normal": [("points", 10, 50), ("points", 20, 30), ("coins", 20, 15), ("coins", 50, 5)],
    "gift_special": [("points", 30, 40), ("points", 60, 30), ("coins", 50, 20), ("coins", 100, 10)],
    "gift_epic": [("points", 100, 35), ("points", 200, 30), ("coins", 150, 20), ("coins", 300, 15)],
    "gift_awesome": [("points", 300, 30), ("points", 600, 25), ("coins", 500, 25), ("coins", 1000, 20)],
    "gift_legend": [("points", 1000, 30), ("points", 2000, 20), ("coins", 2000, 25), ("coins", 5000, 15), ("points", 5000, 10)]
}

def show_gift_shop(uid):
    points = get_user_row(uid)[1]
    text = f"🎁 فروشگاه گیفت باکس\n⭐ پوینت‌های تو: {points}\n\n"
    for key, g in GIFT_BOXES.items():
        text += f"{g['name']} {g['sticker']}\n🏷 تگ: {g['tag']}\n💰 قیمت: {g['cost']} پوینت\n📝 {g['desc']}\n\n"
    text += "برای خرید: گیفت <اسم>\nمثلاً: گیفت gift_normal یا گیفت گیفت_عادی"
    return text

def buy_gift(uid, key):
    if key not in GIFT_BOXES:
        return "❌ گیفت نامعتبر! اسم‌ها: gift_normal, gift_special, gift_epic, gift_awesome, gift_legend"
    cur = DB.cursor(); cur.execute("SELECT points FROM users WHERE user_id = ?", (uid,))
    points = cur.fetchone()[0]; cost = GIFT_BOXES[key]["cost"]
    if points < cost: return f"❌ پوینت کافی نداری! نیاز: {cost}"
    cur.execute("UPDATE users SET points = points - ?, gifts_opened = gifts_opened + 1 WHERE user_id = ?", (cost, uid)); DB.commit()
    rewards = GIFT_REWARDS[key]; tw = sum(w for _, _, w in rewards); r = random.uniform(0, tw); cum = 0; chosen = rewards[-1]
    for item, amount, w in rewards:
        cum += w
        if r <= cum: chosen = (item, amount, w); break
    item, amount, _ = chosen
    if item == "points":
        cur.execute("UPDATE users SET points = points + ? WHERE user_id = ?", (amount, uid)); reward_text = f"⭐ {amount} پوینت"
    else:
        cur.execute("UPDATE users SET coins = coins + ? WHERE user_id = ?", (amount, uid)); reward_text = f"🪙 {amount} سکه"
    DB.commit(); maybe_backup(); g = GIFT_BOXES[key]
    return f"{g['sticker']} {g['name']} باز شد!\n\n🏷 تگ: {g['tag']}\n📝 {g['desc']}\n\n🎉 جایزه‌ی تو: {reward_text}"

SHOP_ITEMS = {
    "mult2": {"name": "ضریب دو برابر (دائمی)", "cost": 200, "desc": "امتیاز هر هاپ دو برابر می‌شود"},
    "energy": {"name": "پر کردن انرژی", "cost": 30, "desc": "انرژی را به ۱۰۰ می‌رساند"},
    "luck": {"name": "شانس +۱", "cost": 50, "desc": "شانس رویداد تصادفی را افزایش می‌دهد"},
    "shield": {"name": "سپر محافظ", "cost": 80, "desc": "در دوئل از تو محافظت می‌کند"}
}

def show_shop(uid):
    coins = get_user_row(uid)[2]
    text = f"🛒 فروشگاه هاپ هاپ\n🪙 سکه‌های تو: {coins}\n\n"
    for k, it in SHOP_ITEMS.items(): text += f"• {it['name']} — {it['cost']} سکه\n  {it['desc']}\n\n"
    text += "برای خرید: خرید mult2 یا energy یا luck یا shield"
    return text

def buy(uid, item):
    if item not in SHOP_ITEMS: return "آیتم نامعتبر!"
    cur = DB.cursor(); cur.execute("SELECT coins, multiplier, luck, shield FROM users WHERE user_id = ?", (uid,))
    coins, mult, luck, shield = cur.fetchone(); cost = SHOP_ITEMS[item]["cost"]
    if coins < cost: return f"❌ سکه کافی نداری! نیاز: {cost}"
    if item == "mult2":
        if mult >= 2.0: return "قبلاً ضریب دو برابر رو داری!"
        cur.execute("UPDATE users SET coins = coins - ?, multiplier = 2.0 WHERE user_id = ?", (cost, uid)); DB.commit(); maybe_backup(); return "✅ ضریب دو برابر فعال شد!"
    elif item == "energy":
        cur.execute("UPDATE users SET coins = coins - ?, energy = 100, last_energy = ? WHERE user_id = ?", (cost, time.time(), uid)); DB.commit(); maybe_backup(); return "✅ انرژی پر شد!"
    elif item == "luck":
        cur.execute("UPDATE users SET coins = coins - ?, luck = luck + 1 WHERE user_id = ?", (cost, uid)); DB.commit(); maybe_backup(); return f"✅ شانس تو شد {luck + 1}!"
    elif item == "shield":
        cur.execute("UPDATE users SET coins = coins - ?, shield = shield + 1 WHERE user_id = ?", (cost, uid)); DB.commit(); maybe_backup(); return f"✅ سپر تو شد {shield + 1}!"

def show_mission(uid):
    cur = DB.cursor(); today = time.strftime("%Y-%m-%d")
    cur.execute("SELECT hops_today, claimed FROM missions WHERE user_id = ? AND day = ?", (uid, today))
    row = cur.fetchone()
    if not row:
        cur.execute("INSERT INTO missions (user_id, day) VALUES (?, ?)", (uid, today)); DB.commit(); hops_today, claimed = 0, 0
    else: hops_today, claimed = row
    return f"🎯 مأموریت امروز:\n\n🐾 {hops_today}/10 هاپ انجام بده\n🎁 جایزه: ۵۰ سکه + ۲۰ امتیاز\n\n{'✅ انجام شده!' if hops_today >= 10 else 'هنوز کامل نشده'}"

def mission_hop_update(uid):
    cur = DB.cursor(); today = time.strftime("%Y-%m-%d")
    cur.execute("INSERT OR IGNORE INTO missions (user_id, day) VALUES (?, ?)", (uid, today))
    cur.execute("UPDATE missions SET hops_today = hops_today + 1 WHERE user_id = ? AND day = ?", (uid, today)); DB.commit()

def claim_mission(uid):
    cur = DB.cursor(); today = time.strftime("%Y-%m-%d")
    cur.execute("SELECT hops_today, claimed FROM missions WHERE user_id = ? AND day = ?", (uid, today))
    row = cur.fetchone()
    if not row: return "مأموریتی نداری!"
    hops_today, claimed = row
    if claimed: return "قبلاً جایزه مأموریت رو گرفتی!"
    if hops_today < 10: return f"هنوز کامل نشده! {hops_today}/10"
    cur.execute("UPDATE missions SET claimed = 1 WHERE user_id = ? AND day = ?", (uid, today))
    cur.execute("UPDATE users SET coins = coins + 50, points = points + 20 WHERE user_id = ?", (uid,)); DB.commit(); maybe_backup()
    return "🎁 جایزه مأموریت!\n🪙 ۵۰ سکه و ⭐ ۲۰ امتیاز گرفتی!"

def start_challenge(uid, name):
    cur = DB.cursor(); cur.execute("SELECT start_time, hops_count, finished FROM challenges WHERE user_id = ?", (uid,))
    row = cur.fetchone(); now = time.time()
    if row and not row[2] and now - row[0] < 60:
        return f"⏳ چالش فعاله! {row[1]}/10 هاپ در {int(60 - (now - row[0]))} ثانیه"
    cur.execute("INSERT OR REPLACE INTO challenges (user_id, start_time, hops_count, finished) VALUES (?, ?, 0, 0)", (uid, now)); DB.commit()
    return "⚡ چالش هاپویی شروع شد!\n\n🎯 در ۶۰ ثانیه، ۱۰ بار هاپ کن!\n🎁 جایزه: ۱۰۰ سکه + ۵۰ امتیاز\n\nسریع شروع کن! هر بار بنویس: هاپ"

def update_challenge(uid):
    cur = DB.cursor(); cur.execute("SELECT start_time, hops_count, finished FROM challenges WHERE user_id = ?", (uid,))
    row = cur.fetchone()
    if not row or row[2]: return None
    st, hc, _ = row; now = time.time()
    if now - st > 60:
        cur.execute("UPDATE challenges SET finished = 1 WHERE user_id = ?", (uid,)); DB.commit()
        if hc >= 10:
            cur.execute("UPDATE users SET coins = coins + 100, points = points + 50 WHERE user_id = ?", (uid,)); DB.commit(); maybe_backup()
            return "🎉 چالش رو بردی!\n🪙 ۱۰۰ سکه و ⭐ ۵۰ امتیاز!"
        return f"⏰ زمان تمام شد! فقط {hc}/10 هاپ زدی."
    hc += 1; cur.execute("UPDATE challenges SET hops_count = ? WHERE user_id = ?", (hc, uid)); DB.commit()
    if hc >= 10:
        cur.execute("UPDATE challenges SET finished = 1 WHERE user_id = ?", (uid,))
        cur.execute("UPDATE users SET coins = coins + 100, points = points + 50 WHERE user_id = ?", (uid,)); DB.commit(); maybe_backup()
        return "🎉 چالش رو بردی!\n🪙 ۱۰۰ سکه و ⭐ ۵۰ امتیاز!"
    return f"🐾 {hc}/10 هاپ — ادامه بده!"

def lottery(uid):
    cur = DB.cursor(); cur.execute("SELECT coins FROM users WHERE user_id = ?", (uid,))
    if cur.fetchone()[0] < 50: return "❌ حداقل ۵۰ سکه!"
    cur.execute("UPDATE users SET coins = coins - 50 WHERE user_id = ?", (uid,)); DB.commit()
    r = random.random()
    if r < 0.05: cur.execute("UPDATE users SET coins = coins + 1000 WHERE user_id = ?", (uid,)); DB.commit(); maybe_backup(); return "🎉 جکپات! ۱۰۰۰ سکه!"
    elif r < 0.2: cur.execute("UPDATE users SET coins = coins + 200 WHERE user_id = ?", (uid,)); DB.commit(); maybe_backup(); return "🎰 ۲۰۰ سکه بردی!"
    elif r < 0.5: cur.execute("UPDATE users SET coins = coins + 80 WHERE user_id = ?", (uid,)); DB.commit(); maybe_backup(); return "🎰 ۸۰ سکه بردی!"
    else: maybe_backup(); return "🎰 باختی!"

def work(uid):
    cur = DB.cursor(); cur.execute("SELECT last_work FROM users WHERE user_id = ?", (uid,))
    lw = cur.fetchone()[0]; now = time.time()
    if now - lw < 28800:
        rem = int(28800 - (now - lw)); return f"⏳ تا کار بعدی {rem // 3600} ساعت و {(rem % 3600) // 60} دقیقه."
    gain = random.randint(30, 80)
    cur.execute("UPDATE users SET coins = coins + ?, last_work = ? WHERE user_id = ?", (gain, now, uid)); DB.commit(); maybe_backup()
    return f"💼 کارت رو انجام دادی و {gain} سکه گرفتی!"

PETS = ["🐶 سگ", "🐱 گربه", "🐰 خرگوش", "🦊 روباه", "🐼 پاندا", "🦁 شیر"]

def pet_menu(uid):
    cur = DB.cursor(); cur.execute("SELECT pet, pet_level, hops FROM users WHERE user_id = ?", (uid,))
    pet, pl, hops = cur.fetchone()
    if pet: return f"🐾 حیوان خانگی: {pet} (سطح {pl})\nهر بار هاپ {pl} امتیاز اضافه می‌ده."
    if hops >= 50:
        np = random.choice(PETS); cur.execute("UPDATE users SET pet = ?, pet_level = 1 WHERE user_id = ?", (np, uid)); DB.commit(); maybe_backup()
        return f"🎉 حیوان خانگی جدیدت: {np}!"
    return f"🐾 هنوز حیوان خانگی نداری! باید {50 - hops} هاپ دیگر بزنی."

def feed_pet(uid):
    cur = DB.cursor(); cur.execute("SELECT pet, pet_level, coins FROM users WHERE user_id = ?", (uid,))
    pet, pl, coins = cur.fetchone()
    if not pet: return "اول باید حیوان خانگی بگیری!"
    if coins < 50: return "❌ حداقل ۵۰ سکه!"
    cur.execute("UPDATE users SET coins = coins - 50, pet_level = pet_level + 1 WHERE user_id = ?", (uid,)); DB.commit(); maybe_backup()
    return f"🍖 {pet} غذا خورد و سطحش شد {pl + 1}!"

def show_achievements(uid):
    row = get_user_row(uid); achs = json.loads(row[15]) if row[15] else []
    if not achs: return "🏅 هنوز دستاوردی نداری!"
    return "🏅 دستاوردهای تو:\n\n" + "\n".join("✅ " + a for a in achs)

def invite_link(uid):
    return f"https://t.me/share/url?url=https://t.me/YOUR_BOT_USERNAME?start=ref_{uid}"

def handle_referral(uid, name, payload):
    if not payload.startswith("ref_"): return
    try: inviter = int(payload.replace("ref_", ""))
    except ValueError: return
    if inviter == uid: return
    cur = DB.cursor(); cur.execute("SELECT invited_by FROM users WHERE user_id = ?", (uid,))
    row = cur.fetchone()
    if row and row[0]: return
    cur.execute("UPDATE users SET invited_by = ? WHERE user_id = ?", (inviter, uid))
    cur.execute("UPDATE users SET coins = coins + 30, points = points + 15, invites = invites + 1 WHERE user_id = ?", (inviter,)); DB.commit(); maybe_backup()

def duel_menu(uid):
    cur = DB.cursor(); cur.execute("""SELECT id, opponent, challenger_score, status FROM duels
        WHERE (challenger = ? OR opponent = ?) AND status != 'done' ORDER BY id DESC LIMIT 5""", (uid, uid))
    rows = cur.fetchall(); text = "⚔️ دوئل‌ها\n\n"
    if not rows: text += "دوئلی نداری!\n"
    else:
        for r in rows: text += f"#{r[0]} — وضعیت: {r[3]}\n"
    text += "\nبرای شروع: دوئل <آیدی عددی>"
    return text

def start_duel(cid, cname, oid):
    if cid == oid: return "نمی‌تونی با خودت دوئل کنی!"
    cur = DB.cursor(); cur.execute("SELECT user_id FROM users WHERE user_id = ?", (oid,))
    if not cur.fetchone(): return "این کاربر در بات نیست!"
    cur.execute("INSERT INTO duels (challenger, opponent, challenger_score, opponent_score, created) VALUES (?, ?, 0, 0, ?)", (cid, oid, time.time())); DB.commit()
    return f"⚔️ دوئل با {oid} شروع شد!"

def handle_callback(cb):
    cid = cb["id"]; uid = cb["from"]["id"]; name = cb["from"].get("first_name", "بازیکن")
    chat_id = cb["message"]["chat"]["id"]; mid = cb["message"]["message_id"]; data = cb.get("data", "")
    get_user(uid, name)
    if data == "profile": edit(chat_id, mid, profile(uid), main_keyboard())
    elif data == "top": edit(chat_id, mid, leaderboard(), main_keyboard())
    elif data == "daily": edit(chat_id, mid, daily(uid, chat_id), main_keyboard())
    elif data == "shop": edit(chat_id, mid, show_shop(uid), main_keyboard())
    elif data == "mission": edit(chat_id, mid, show_mission(uid), main_keyboard())
    elif data == "duel": edit(chat_id, mid, duel_menu(uid), main_keyboard())
    elif data == "invite": edit(chat_id, mid, f"👥 دعوت دوستان\n\nلینک دعوت:\n{invite_link(uid)}", main_keyboard())
    elif data == "gift": edit(chat_id, mid, show_gift_shop(uid), main_keyboard())
    elif data == "hop":
        result = give_hop(uid, name); mission_hop_update(uid); cr = update_challenge(uid)
        edit(chat_id, mid, result, main_keyboard())
        if cr: send(chat_id, cr, main_keyboard())
    answer_callback(cid)
    def profile(uid):
    refill_energy(uid); row = get_user_row(uid)
    if not row: return "هنوز پروفایلی نداری!"
    name, points, coins, hops, level, energy, mult, invites, _, pet, pet_level, _, luck, shield, go, achs = row
    pet_str = f"{pet} (سطح {pet_level})" if pet else "نداری"
    ach_list = json.loads(achs) if achs else []
    ach_str = "، ".join(ach_list) if ach_list else "نداری"
    return (f"🐰 پروفایل هاپ هاپ\n\n👤 نام: {name}\n🏅 سطح: {level}\n⭐ امتیاز: {points}\n"
            f"🪙 سکه: {coins}\n🐾 تعداد هاپ: {hops}\n🔋 انرژی: {energy}/100\n"
            f"⚡ ضریب: x{mult}\n👥 دعوت‌شده‌ها: {invites}\n🐕 حیوان خانگی: {pet_str}\n"
            f"🍀 شانس: {luck}\n🛡 سپر: {shield}\n🎁 گیفت‌های باز شده: {go}\n🏅 دستاوردها: {ach_str}")

def leaderboard():
    cur = DB.cursor(); cur.execute("SELECT name, points, level FROM users ORDER BY points DESC LIMIT 10")
    users = cur.fetchall()
    if not users: return "هنوز کسی امتیازی نگرفته!"
    result = "🏆 برترین‌های هاپویی:\n\n"
    for i, u in enumerate(users, 1): result += f"{i}. {u[0]} — {u[1]} امتیاز (سطح {u[2]})\n"
    return result

def daily(uid, chat_id):
    cur = DB.cursor(); today = time.strftime("%Y-%m-%d")
    cur.execute("SELECT last_daily FROM users WHERE user_id = ?", (uid,))
    row = cur.fetchone()
    if row and row[0] == today: return "🎁 جایزه امروزت رو قبلاً گرفتی!"
    cur.execute("UPDATE users SET coins = coins + 20, points = points + 10, last_daily = ? WHERE user_id = ?", (today, uid))
    DB.commit(); maybe_backup()
    return "🎁 جایزه روزانه!\n🪙 ۲۰ سکه و ⭐ ۱۰ امتیاز گرفتی!"

GIFT_BOXES = {
    "gift_normal": {"name": "📦 گیفت عادی", "cost": 100, "tag": "🟢 عادی", "sticker": "📦", "desc": "گیفت ساده با شانس کم. برای شروع خوبه."},
    "gift_special": {"name": "💎 گیفت ویژه", "cost": 300, "tag": "🔵 ویژه", "sticker": "💠", "desc": "شانس بیشتر برای جایزه‌های بهتر."},
    "gift_epic": {"name": "🔥 گیفت حماسی", "cost": 700, "tag": "🟣 حماسی", "sticker": "💥", "desc": "جایزه‌های حماسی با شانس بالا!"},
    "gift_awesome": {"name": "⚡ گیفت فوق‌العاده", "cost": 1500, "tag": "🟠 فوق‌العاده", "sticker": "🌋", "desc": "جایزه‌های خفن و نادر!"},
    "gift_legend": {"name": "👑 گیفت افسانه‌ای", "cost": 3000, "tag": "🔴 افسانه‌ای", "sticker": "🏆", "desc": "نادرترین گیفت با بهترین جایزه‌ها!"}
}
GIFT_REWARDS = {
    "gift_normal": [("points", 10, 50), ("points", 20, 30), ("coins", 20, 15), ("coins", 50, 5)],
    "gift_special": [("points", 30, 40), ("points", 60, 30), ("coins", 50, 20), ("coins", 100, 10)],
    "gift_epic": [("points", 100, 35), ("points", 200, 30), ("coins", 150, 20), ("coins", 300, 15)],
    "gift_awesome": [("points", 300, 30), ("points", 600, 25), ("coins", 500, 25), ("coins", 1000, 20)],
    "gift_legend": [("points", 1000, 30), ("points", 2000, 20), ("coins", 2000, 25), ("coins", 5000, 15), ("points", 5000, 10)]
}

def show_gift_shop(uid):
    points = get_user_row(uid)[1]
    text = f"🎁 فروشگاه گیفت باکس\n⭐ پوینت‌های تو: {points}\n\n"
    for key, g in GIFT_BOXES.items():
        text += f"{g['name']} {g['sticker']}\n🏷 تگ: {g['tag']}\n💰 قیمت: {g['cost']} پوینت\n📝 {g['desc']}\n\n"
    text += "برای خرید: گیفت <اسم>\nمثلاً: گیفت gift_normal یا گیفت گیفت_عادی"
    return text

def buy_gift(uid, key):
    if key not in GIFT_BOXES:
        return "❌ گیفت نامعتبر! اسم‌ها: gift_normal, gift_special, gift_epic, gift_awesome, gift_legend"
    cur = DB.cursor(); cur.execute("SELECT points FROM users WHERE user_id = ?", (uid,))
    points = cur.fetchone()[0]; cost = GIFT_BOXES[key]["cost"]
    if points < cost: return f"❌ پوینت کافی نداری! نیاز: {cost}"
    cur.execute("UPDATE users SET points = points - ?, gifts_opened = gifts_opened + 1 WHERE user_id = ?", (cost, uid)); DB.commit()
    rewards = GIFT_REWARDS[key]; tw = sum(w for _, _, w in rewards); r = random.uniform(0, tw); cum = 0; chosen = rewards[-1]
    for item, amount, w in rewards:
        cum += w
        if r <= cum: chosen = (item, amount, w); break
    item, amount, _ = chosen
    if item == "points":
        cur.execute("UPDATE users SET points = points + ? WHERE user_id = ?", (amount, uid)); reward_text = f"⭐ {amount} پوینت"
    else:
        cur.execute("UPDATE users SET coins = coins + ? WHERE user_id = ?", (amount, uid)); reward_text = f"🪙 {amount} سکه"
    DB.commit(); maybe_backup(); g = GIFT_BOXES[key]
    return f"{g['sticker']} {g['name']} باز شد!\n\n🏷 تگ: {g['tag']}\n📝 {g['desc']}\n\n🎉 جایزه‌ی تو: {reward_text}"

SHOP_ITEMS = {
    "mult2": {"name": "ضریب دو برابر (دائمی)", "cost": 200, "desc": "امتیاز هر هاپ دو برابر می‌شود"},
    "energy": {"name": "پر کردن انرژی", "cost": 30, "desc": "انرژی را به ۱۰۰ می‌رساند"},
    "luck": {"name": "شانس +۱", "cost": 50, "desc": "شانس رویداد تصادفی را افزایش می‌دهد"},
    "shield": {"name": "سپر محافظ", "cost": 80, "desc": "در دوئل از تو محافظت می‌کند"}
}

def show_shop(uid):
    coins = get_user_row(uid)[2]
    text = f"🛒 فروشگاه هاپ هاپ\n🪙 سکه‌های تو: {coins}\n\n"
    for k, it in SHOP_ITEMS.items(): text += f"• {it['name']} — {it['cost']} سکه\n  {it['desc']}\n\n"
    text += "برای خرید: خرید mult2 یا energy یا luck یا shield"
    return text

def buy(uid, item):
    if item not in SHOP_ITEMS: return "آیتم نامعتبر!"
    cur = DB.cursor(); cur.execute("SELECT coins, multiplier, luck, shield FROM users WHERE user_id = ?", (uid,))
    coins, mult, luck, shield = cur.fetchone(); cost = SHOP_ITEMS[item]["cost"]
    if coins < cost: return f"❌ سکه کافی نداری! نیاز: {cost}"
    if item == "mult2":
        if mult >= 2.0: return "قبلاً ضریب دو برابر رو داری!"
        cur.execute("UPDATE users SET coins = coins - ?, multiplier = 2.0 WHERE user_id = ?", (cost, uid)); DB.commit(); maybe_backup(); return "✅ ضریب دو برابر فعال شد!"
    elif item == "energy":
        cur.execute("UPDATE users SET coins = coins - ?, energy = 100, last_energy = ? WHERE user_id = ?", (cost, time.time(), uid)); DB.commit(); maybe_backup(); return "✅ انرژی پر شد!"
    elif item == "luck":
        cur.execute("UPDATE users SET coins = coins - ?, luck = luck + 1 WHERE user_id = ?", (cost, uid)); DB.commit(); maybe_backup(); return f"✅ شانس تو شد {luck + 1}!"
    elif item == "shield":
        cur.execute("UPDATE users SET coins = coins - ?, shield = shield + 1 WHERE user_id = ?", (cost, uid)); DB.commit(); maybe_backup(); return f"✅ سپر تو شد {shield + 1}!"

def show_mission(uid):
    cur = DB.cursor(); today = time.strftime("%Y-%m-%d")
    cur.execute("SELECT hops_today, claimed FROM missions WHERE user_id = ? AND day = ?", (uid, today))
    row = cur.fetchone()
    if not row:
        cur.execute("INSERT INTO missions (user_id, day) VALUES (?, ?)", (uid, today)); DB.commit(); hops_today, claimed = 0, 0
    else: hops_today, claimed = row
    return f"🎯 مأموریت امروز:\n\n🐾 {hops_today}/10 هاپ انجام بده\n🎁 جایزه: ۵۰ سکه + ۲۰ امتیاز\n\n{'✅ انجام شده!' if hops_today >= 10 else 'هنوز کامل نشده'}"

def mission_hop_update(uid):
    cur = DB.cursor(); today = time.strftime("%Y-%m-%d")
    cur.execute("INSERT OR IGNORE INTO missions (user_id, day) VALUES (?, ?)", (uid, today))
    cur.execute("UPDATE missions SET hops_today = hops_today + 1 WHERE user_id = ? AND day = ?", (uid, today)); DB.commit()

def claim_mission(uid):
    cur = DB.cursor(); today = time.strftime("%Y-%m-%d")
    cur.execute("SELECT hops_today, claimed FROM missions WHERE user_id = ? AND day = ?", (uid, today))
    row = cur.fetchone()
    if not row: return "مأموریتی نداری!"
    hops_today, claimed = row
    if claimed: return "قبلاً جایزه مأموریت رو گرفتی!"
    if hops_today < 10: return f"هنوز کامل نشده! {hops_today}/10"
    cur.execute("UPDATE missions SET claimed = 1 WHERE user_id = ? AND day = ?", (uid, today))
    cur.execute("UPDATE users SET coins = coins + 50, points = points + 20 WHERE user_id = ?", (uid,)); DB.commit(); maybe_backup()
    return "🎁 جایزه مأموریت!\n🪙 ۵۰ سکه و ⭐ ۲۰ امتیاز گرفتی!"

def start_challenge(uid, name):
    cur = DB.cursor(); cur.execute("SELECT start_time, hops_count, finished FROM challenges WHERE user_id = ?", (uid,))
    row = cur.fetchone(); now = time.time()
    if row and not row[2] and now - row[0] < 60:
        return f"⏳ چالش فعاله! {row[1]}/10 هاپ در {int(60 - (now - row[0]))} ثانیه"
    cur.execute("INSERT OR REPLACE INTO challenges (user_id, start_time, hops_count, finished) VALUES (?, ?, 0, 0)", (uid, now)); DB.commit()
    return "⚡ چالش هاپویی شروع شد!\n\n🎯 در ۶۰ ثانیه، ۱۰ بار هاپ کن!\n🎁 جایزه: ۱۰۰ سکه + ۵۰ امتیاز\n\nسریع شروع کن! هر بار بنویس: هاپ"

def update_challenge(uid):
    cur = DB.cursor(); cur.execute("SELECT start_time, hops_count, finished FROM challenges WHERE user_id = ?", (uid,))
    row = cur.fetchone()
    if not row or row[2]: return None
    st, hc, _ = row; now = time.time()
    if now - st > 60:
        cur.execute("UPDATE challenges SET finished = 1 WHERE user_id = ?", (uid,)); DB.commit()
        if hc >= 10:
            cur.execute("UPDATE users SET coins = coins + 100, points = points + 50 WHERE user_id = ?", (uid,)); DB.commit(); maybe_backup()
            return "🎉 چالش رو بردی!\n🪙 ۱۰۰ سکه و ⭐ ۵۰ امتیاز!"
        return f"⏰ زمان تمام شد! فقط {hc}/10 هاپ زدی."
    hc += 1; cur.execute("UPDATE challenges SET hops_count = ? WHERE user_id = ?", (hc, uid)); DB.commit()
    if hc >= 10:
        cur.execute("UPDATE challenges SET finished = 1 WHERE user_id = ?", (uid,))
        cur.execute("UPDATE users SET coins = coins + 100, points = points + 50 WHERE user_id = ?", (uid,)); DB.commit(); maybe_backup()
        return "🎉 چالش رو بردی!\n🪙 ۱۰۰ سکه و ⭐ ۵۰ امتیاز!"
    return f"🐾 {hc}/10 هاپ — ادامه بده!"

def lottery(uid):
    cur = DB.cursor(); cur.execute("SELECT coins FROM users WHERE user_id = ?", (uid,))
    if cur.fetchone()[0] < 50: return "❌ حداقل ۵۰ سکه!"
    cur.execute("UPDATE users SET coins = coins - 50 WHERE user_id = ?", (uid,)); DB.commit()
    r = random.random()
    if r < 0.05: cur.execute("UPDATE users SET coins = coins + 1000 WHERE user_id = ?", (uid,)); DB.commit(); maybe_backup(); return "🎉 جکپات! ۱۰۰۰ سکه!"
    elif r < 0.2: cur.execute("UPDATE users SET coins = coins + 200 WHERE user_id = ?", (uid,)); DB.commit(); maybe_backup(); return "🎰 ۲۰۰ سکه بردی!"
    elif r < 0.5: cur.execute("UPDATE users SET coins = coins + 80 WHERE user_id = ?", (uid,)); DB.commit(); maybe_backup(); return "🎰 ۸۰ سکه بردی!"
    else: maybe_backup(); return "🎰 باختی!"

def work(uid):
    cur = DB.cursor(); cur.execute("SELECT last_work FROM users WHERE user_id = ?", (uid,))
    lw = cur.fetchone()[0]; now = time.time()
    if now - lw < 28800:
        rem = int(28800 - (now - lw)); return f"⏳ تا کار بعدی {rem // 3600} ساعت و {(rem % 3600) // 60} دقیقه."
    gain = random.randint(30, 80)
    cur.execute("UPDATE users SET coins = coins + ?, last_work = ? WHERE user_id = ?", (gain, now, uid)); DB.commit(); maybe_backup()
    return f"💼 کارت رو انجام دادی و {gain} سکه گرفتی!"

PETS = ["🐶 سگ", "🐱 گربه", "🐰 خرگوش", "🦊 روباه", "🐼 پاندا", "🦁 شیر"]

def pet_menu(uid):
    cur = DB.cursor(); cur.execute("SELECT pet, pet_level, hops FROM users WHERE user_id = ?", (uid,))
    pet, pl, hops = cur.fetchone()
    if pet: return f"🐾 حیوان خانگی: {pet} (سطح {pl})\nهر بار هاپ {pl} امتیاز اضافه می‌ده."
    if hops >= 50:
        np = random.choice(PETS); cur.execute("UPDATE users SET pet = ?, pet_level = 1 WHERE user_id = ?", (np, uid)); DB.commit(); maybe_backup()
        return f"🎉 حیوان خانگی جدیدت: {np}!"
    return f"🐾 هنوز حیوان خانگی نداری! باید {50 - hops} هاپ دیگر بزنی."

def feed_pet(uid):
    cur = DB.cursor(); cur.execute("SELECT pet, pet_level, coins FROM users WHERE user_id = ?", (uid,))
    pet, pl, coins = cur.fetchone()
    if not pet: return "اول باید حیوان خانگی بگیری!"
    if coins < 50: return "❌ حداقل ۵۰ سکه!"
    cur.execute("UPDATE users SET coins = coins - 50, pet_level = pet_level + 1 WHERE user_id = ?", (uid,)); DB.commit(); maybe_backup()
    return f"🍖 {pet} غذا خورد و سطحش شد {pl + 1}!"

def show_achievements(uid):
    row = get_user_row(uid); achs = json.loads(row[15]) if row[15] else []
    if not achs: return "🏅 هنوز دستاوردی نداری!"
    return "🏅 دستاوردهای تو:\n\n" + "\n".join("✅ " + a for a in achs)

def invite_link(uid):
    return f"https://t.me/share/url?url=https://t.me/YOUR_BOT_USERNAME?start=ref_{uid}"

def handle_referral(uid, name, payload):
    if not payload.startswith("ref_"): return
    try: inviter = int(payload.replace("ref_", ""))
    except ValueError: return
    if inviter == uid: return
    cur = DB.cursor(); cur.execute("SELECT invited_by FROM users WHERE user_id = ?", (uid,))
    row = cur.fetchone()
    if row and row[0]: return
    cur.execute("UPDATE users SET invited_by = ? WHERE user_id = ?", (inviter, uid))
    cur.execute("UPDATE users SET coins = coins + 30, points = points + 15, invites = invites + 1 WHERE user_id = ?", (inviter,)); DB.commit(); maybe_backup()

def duel_menu(uid):
    cur = DB.cursor(); cur.execute("""SELECT id, opponent, challenger_score, status FROM duels
        WHERE (challenger = ? OR opponent = ?) AND status != 'done' ORDER BY id DESC LIMIT 5""", (uid, uid))
    rows = cur.fetchall(); text = "⚔️ دوئل‌ها\n\n"
    if not rows: text += "دوئلی نداری!\n"
    else:
        for r in rows: text += f"#{r[0]} — وضعیت: {r[3]}\n"
    text += "\nبرای شروع: دوئل <آیدی عددی>"
    return text

def start_duel(cid, cname, oid):
    if cid == oid: return "نمی‌تونی با خودت دوئل کنی!"
    cur = DB.cursor(); cur.execute("SELECT user_id FROM users WHERE user_id = ?", (oid,))
    if not cur.fetchone(): return "این کاربر در بات نیست!"
    cur.execute("INSERT INTO duels (challenger, opponent, challenger_score, opponent_score, created) VALUES (?, ?, 0, 0, ?)", (cid, oid, time.time())); DB.commit()
    return f"⚔️ دوئل با {oid} شروع شد!"

def handle_callback(cb):
    cid = cb["id"]; uid = cb["from"]["id"]; name = cb["from"].get("first_name", "بازیکن")
    chat_id = cb["message"]["chat"]["id"]; mid = cb["message"]["message_id"]; data = cb.get("data", "")
    get_user(uid, name)
    if data == "profile": edit(chat_id, mid, profile(uid), main_keyboard())
    elif data == "top": edit(chat_id, mid, leaderboard(), main_keyboard())
    elif data == "daily": edit(chat_id, mid, daily(uid, chat_id), main_keyboard())
    elif data == "shop": edit(chat_id, mid, show_shop(uid), main_keyboard())
    elif data == "mission": edit(chat_id, mid, show_mission(uid), main_keyboard())
    elif data == "duel": edit(chat_id, mid, duel_menu(uid), main_keyboard())
    elif data == "invite": edit(chat_id, mid, f"👥 دعوت دوستان\n\nلینک دعوت:\n{invite_link(uid)}", main_keyboard())
    elif data == "gift": edit(chat_id, mid, show_gift_shop(uid), main_keyboard())
    elif data == "hop":
        result = give_hop(uid, name); mission_hop_update(uid); cr = update_challenge(uid)
        edit(chat_id, mid, result, main_keyboard())
        if cr: send(chat_id, cr, main_keyboard())
    answer_callback(cid)
    def handle_message(message):
    chat_id = message["chat"]["id"]; user = message.get("from", {})
    uid = user.get("id")
    if uid is None: return
    name = user.get("first_name", "بازیکن"); text = message.get("text", "").strip()
    print("پیام از", uid, ":", repr(text)); get_user(uid, name)

    if text.startswith("/start"):
        parts = text.split()
        if len(parts) > 1: handle_referral(uid, name, parts[1])
        send(chat_id, "سلام! 🐰 به بات هاپ هاپ خوش اومدی!\n\nاز دکمه‌های زیر استفاده کن:", main_keyboard())

    elif text == "/help":
        send(chat_id, "🐰 راهنمای هاپ هاپ\n\n🐰 هاپ\n🏆 هاپویی\n⚡ چالش هاپویی\n👤 پروفایل\n🎁 جایزه روزانه\n🛒 فروشگاه\n🎯 مأموریت\n⚔️ دوئل\n👥 دعوت دوستان\n🎰 قرعه‌کشی\n💼 کار\n🐾 حیوان خانگی\n🎁 گیفت باکس\n🏅 دستاوردها", main_keyboard())

    elif text in ("هاپ", "هاپ هاپ", "/hop"):
        result = give_hop(uid, name); mission_hop_update(uid); cr = update_challenge(uid)
        send(chat_id, result, main_keyboard())
        if cr: send(chat_id, cr, main_keyboard())

    elif text in ("هاپویی", "/leaderboard", "🏆 هاپویی", "🏆 برترین‌ها", "/top"):
        send(chat_id, leaderboard(), main_keyboard())

    elif text in ("چالش هاپویی", "/challenge", "⚡ چالش هاپویی"):
        send(chat_id, start_challenge(uid, name), main_keyboard())

    elif text == "/profile" or text == "👤 پروفایل":
        send(chat_id, profile(uid), main_keyboard())

    elif text == "/daily" or text == "🎁 جایزه روزانه":
        send(chat_id, daily(uid, chat_id), main_keyboard())

    elif text == "/shop" or text == "🛒 فروشگاه":
        send(chat_id, show_shop(uid), main_keyboard())

    elif text == "/mission" or text == "🎯 مأموریت":
        send(chat_id, show_mission(uid), main_keyboard())

    elif text == "جایزه" or text == "/claim":
        send(chat_id, claim_mission(uid), main_keyboard())

    elif text == "⚔️ دوئل" or text == "/duel":
        send(chat_id, duel_menu(uid), main_keyboard())

    elif text.startswith("دوئل "):
        try: opponent = int(text.split()[1])
        except: send(chat_id, "فرمت درست: دوئل <آیدی عددی>"); return
        send(chat_id, start_duel(uid, name, opponent), main_keyboard())

    elif text.startswith("خرید "):
        item = text.split()[1] if len(text.split()) > 1 else ""
        send(chat_id, buy(uid, item), main_keyboard())

    elif text.startswith("گیفت "):
        key = text.split()[1] if len(text.split()) > 1 else ""
        send(chat_id, buy_gift(uid, key), main_keyboard())

    elif text == "🎰 قرعه‌کشی" or text == "/lottery":
        send(chat_id, lottery(uid), main_keyboard())

    elif text == "💼 کار" or text == "/work":
        send(chat_id, work(uid), main_keyboard())

    elif text == "🐾 حیوان خانگی" or text == "/pet":
        send(chat_id, pet_menu(uid), main_keyboard())

    elif text == "🍖 غذا" or text == "/feed":
        send(chat_id, feed_pet(uid), main_keyboard())

    elif text == "🎁 گیفت باکس" or text == "/gift":
        send(chat_id, show_gift_shop(uid), main_keyboard())

    elif text == "🏅 دستاوردها" or text == "/achievements":
        send(chat_id, show_achievements(uid), main_keyboard())

    elif text == "/invite" or text == "👥 دعوت دوستان":
        send(chat_id, f"👥 دعوت دوستان\n\nلینک دعوت:\n{invite_link(uid)}", main_keyboard())


@app.route("/", methods=["GET"])
def health():
    return "HopHopBot is running!", 200


@app.route("/webhook", methods=["POST"])
def webhook():
    try:
        update = request.get_json(force=True)
        if "message" in update: handle_message(update["message"])
        elif "callback_query" in update: handle_callback(update["callback_query"])
    except Exception as e:
        print("خطا در webhook:", e); traceback.print_exc()
    return jsonify({"ok": True}), 200


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)
