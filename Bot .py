            invites = invites + 1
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

    message_text = "⚔️ دوئل‌ها\n\n"
    if not rows:
        message_text += "دوئلی نداری!\n"
    else:
        for row in rows:
            message_text += f"#{row[0]} — وضعیت: {row[3]}\n"

    message_text += "\nبرای شروع دوئل: دوئل <آیدی عددی حریف>"
    return message_text


def start_duel(challenger_id, challenger_name, opponent_id):
    if challenger_id == opponent_id:
        return "نمی‌تونی با خودت دوئل کنی!"

    cursor = DB.cursor()
    cursor.execute(
        "SELECT user_id FROM users WHERE user_id = ?",
        (opponent_id,)
    )
    if not cursor.fetchone():
        return "این کاربر هنوز در بات ثبت‌نام نکرده!"

    cursor.execute("""
        INSERT INTO duels
        (challenger, opponent, challenger_score, opponent_score, created)
        VALUES (?, ?, 0, 0, ?)
    """, (challenger_id, opponent_id, time.time()))
    DB.commit()
    return f"⚔️ درخواست دوئل برای کاربر {opponent_id} ثبت شد!"


def handle_callback(callback):
    callback_id = callback["id"]
    user_id = callback["from"]["id"]
    name = callback["from"].get("first_name", "بازیکن")
    message = callback.get("message", {})
    chat_id = message.get("chat", {}).get("id")
    message_id = message.get("message_id")
    data = callback.get("data", "")

    get_user(user_id, name)

    if data == "profile":
        result = profile(user_id)
    elif data == "top":
        result = leaderboard()
    elif data == "daily":
        result = daily(user_id, chat_id)
    elif data == "shop":
        result = show_shop(user_id)
    elif data == "mission":
        result = show_mission(user_id)
    elif data == "duel":
        result = duel_menu(user_id)
    elif data == "invite":
        result = f"👥 دعوت دوستان\n\nلینک دعوت:\n{invite_link(user_id)}"
    elif data == "hop":
        result, success = give_hop(user_id, name)
        if success:
            mission_hop_update(user_id)
            challenge_result = update_challenge(user_id)
            if challenge_result and chat_id:
                send(chat_id, challenge_result, main_keyboard())
    else:
        result = "دستور ناشناخته."

    answer_callback(callback_id)
    if chat_id and message_id:
        edit(chat_id, message_id, result, main_keyboard())


def handle_message(message):
    chat_id = message["chat"]["id"]
    user = message.get("from", {})
    user_id = user.get("id")
    if user_id is None:
        return

    name = user.get("first_name", "بازیکن")
    message_text = message.get("text", "").strip()
    print("پیام از", user_id, ":", repr(message_text))

    get_user(user_id, name)

    if message_text.startswith("/start"):
        parts = message_text.split(maxsplit=1)
        if len(parts) > 1:
            handle_referral(user_id, name, parts[1])

        send(
            chat_id,
            "سلام! 🐰 به بات هاپویی خوش اومدی!\n\n"
            "هر ۶۰ ثانیه یک بار هاپ کن و امتیاز و سکه بگیر.\n"
            "از دکمه‌های زیر استفاده کن:",
            main_keyboard()
        )

    elif message_text == "/help":
        send(
            chat_id,
            "🐰 راهنمای هاپویی\n\n"
            "🐰 هاپ — گرفتن امتیاز و سکه (هر ۶۰ ثانیه)\n"
            "🏆 هاپویی — جدول برترین‌ها\n"
            "⚡ چالش هاپویی — چالش ۱۰ دقیقه‌ای\n"
            "👤 پروفایل — اطلاعات تو\n"
            "🎁 جایزه روزانه\n"
            "🛒 فروشگاه — خرید آیتم\n"
            "🎯 مأموریت — مأموریت روزانه\n"
            "⚔️ دوئل — ثبت درخواست دوئل\n"
            "👥 دعوت دوستان\n\n"
            "دستور خرید: خرید mult2 یا خرید energy\n"
            "دستور دوئل: دوئل <آیدی عددی>",
            main_keyboard()
        )

    elif message_text in ("هاپ", "هاپ هاپ", "/hop", "🐰 هاپ"):
        result, success = give_hop(user_id, name)
        send(chat_id, result, main_keyboard())
        if success:
            mission_hop_update(user_id)
            challenge_result = update_challenge(user_id)
            if challenge_result:
                send(chat_id, challenge_result, main_keyboard())

    elif message_text in ("هاپویی", "/leaderboard", "🏆 هاپویی", "🏆 برترین‌ها", "/top"):
        send(chat_id, leaderboard(), main_keyboard())

    elif message_text in ("چالش هاپویی", "/challenge", "⚡ چالش هاپویی"):
        send(chat_id, start_challenge(user_id, name), main_keyboard())

    elif message_text in ("/profile", "👤 پروفایل"):
        send(chat_id, profile(user_id), main_keyboard())

    elif message_text in ("/daily", "🎁 جایزه روزانه"):
        send(chat_id, daily(user_id, chat_id), main_keyboard())

    elif message_text in ("/shop", "🛒 فروشگاه"):
        send(chat_id, show_shop(user_id), main_keyboard())

    elif message_text in ("/mission", "🎯 مأموریت"):
        send(chat_id, show_mission(user_id), main_keyboard())

    elif message_text in ("جایزه", "/claim"):
        send(chat_id, claim_mission(user_id), main_keyboard())

    elif message_text in ("⚔️ دوئل", "/duel"):
        send(chat_id, duel_menu(user_id), main_keyboard())

    elif message_text.startswith("دوئل "):
        try:
            opponent_id = int(message_text.split()[1])
        except (ValueError, IndexError):
            send(chat_id, "فرمت درست: دوئل <آیدی عددی>", main_keyboard())
            return
        send(
            chat_id,
            start_duel(user_id, name, opponent_id),
            main_keyboard()
        )

    elif message_text.startswith("خرید "):
        parts = message_text.split()
        item = parts[1] if len(parts) > 1 else ""
        send(chat_id, buy(user_id, item), main_keyboard())

    elif message_text in ("/invite", "👥 دعوت دوستان"):
        send(
            chat_id,
            f"👥 دعوت دوستان\n\nلینک دعوت:\n{invite_link(user_id)}",
            main_keyboard()
        )


def main():
    if not TOKEN:
        print("❌ متغیر BOT_TOKEN در Render تنظیم نشده است.")
        return

    print("🐰 بات هاپویی در حال اتصال است...")

    try:
        me = api("getMe")
        print("بات متصل شد:", me.get("username", "unknown"))
        api("deleteWebhook", {"drop_pending_updates": "true"})

        offset = 0
        print("✅ بات آماده دریافت پیام است!")

        while True:
            try:
                updates = api(
                    "getUpdates",
                    {"offset": offset, "timeout": 25}
                )

                for update in updates:
                    offset = update["update_id"] + 1

                    if "message" in update:
                        try:
                            handle_message(update["message"])
                        except Exception as error:
                            print("خطا در پیام:", error)
                            traceback.print_exc()

                    elif "callback_query" in update:
                        try:
                            handle_callback(update["callback_query"])
                        except Exception as error:
                            print("خطا در callback:", error)
                            traceback.print_exc()

            except Exception as error:
                print("خطای اتصال:", error)
                time.sleep(5)

    except KeyboardInterrupt:
        print("بات متوقف شد.")
    except Exception as error:
        print("خطای اصلی:", error)
        traceback.print_exc()


BOT_USERNAME = os.getenv("BOT_USERNAME", "").strip().lstrip("@")

if __name__ == "__main__":
    main()
