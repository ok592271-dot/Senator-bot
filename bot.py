import json
import os
import time
import threading
from datetime import datetime
import telebot
from telebot import types

# ================= НАСТРОЙКИ ИЗ ПЕРЕМЕННЫХ ОКРУЖЕНИЯ =================
TOKEN = os.getenv("BOT_TOKEN")
ADMINS = [int(x.strip()) for x in os.getenv("ADMINS", "").split(",") if x.strip().isdigit()]
BACKUP_CHANNEL = os.getenv("BACKUP_CHANNEL", "").strip()

DATA_DIR = os.getenv("DATA_DIR", ".")
os.makedirs(DATA_DIR, exist_ok=True)
DATA_FILE = os.path.join(DATA_DIR, "senator_data.json")
LEGACY_DATA_FILE = "senator_data.json"
# =====================================================================

bot = telebot.TeleBot(TOKEN)
admin_state = {}
db_lock = threading.Lock()

SPORTS = {
    "minifootball": ("Мини-футбол", True, ""),
    "gym": ("Гимнастика", False, "женская сборная"),
    "billiard": ("Бильярд", False, ""),
    "badminton": ("Бадминтон", False, ""),
    "basket": ("Баскетбол", True, ""),
    "power": ("Пауэрлифтинг", False, ""),
    "martial": ("Единоборства", False, "мужская сборная"),
    "handball": ("Гандбол", False, "женская сборная"),
    "tabletennis": ("Настольный теннис", False, ""),
    "volley": ("Волейбол", True, ""),
    "tennis": ("Большой теннис", False, ""),
    "darts": ("Дартс", False, ""),
    "swim": ("Плавание", False, ""),
    "chess": ("Шахматы", False, ""),
    "hockey": ("Хоккей", False, "мужская сборная"),
    "cybersport": ("Киберспорт", False, ""),
    "arm": ("Армрестлинг", False, ""),
    "cheer": ("Чирлидинг", False, ""),
    "athletics": ("Лёгкая атлетика", False, ""),
    "football8": ("Футбол 8х8", False, "мужская сборная"),
    "football11": ("Футбол 11х11", False, "мужская сборная"),
}

SECTIONS = {
    "reg": "📄 Регламенты",
    "prot": "📋 Протоколы",
    "links": "🔗 Сайты сборных",
    "sched": "📅 Расписание матчей",
    "res": "🏆 Результаты матчей",
    "users": "👤 Контакты ответственных",
    "try": "🔥 Отборы в сборные",
}

def save_db(d):
    with db_lock:
        tmp_file = f"{DATA_FILE}.tmp"
        with open(tmp_file, "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False, indent=2)
        os.replace(tmp_file, DATA_FILE)

def send_backup_async(user, action_desc):
    if not BACKUP_CHANNEL:
        return
    def _worker():
        try:
            uname = f"@{user.username}" if user.username else user.first_name
            now_str = datetime.now().strftime("%d.%m.%Y %H:%M:%S")
            caption = (
                f"🛡 Бэкап базы ССК «Сенатор»\n"
                f"👤 Изменил: {uname} (ID: {user.id})\n"
                f"📌 Раздел: {action_desc}\n"
                f"🕒 Время: {now_str}"
            )
            with db_lock:
                with open(DATA_FILE, "rb") as f:
                    bot.send_document(BACKUP_CHANNEL, f, caption=caption, visible_file_name="senator_data_backup.json")
        except Exception as e:
            print(f"Ошибка отправки бэкапа: {e}")
    threading.Thread(target=_worker, daemon=True).start()

def load_db():
    if not os.path.exists(DATA_FILE) and os.path.exists(LEGACY_DATA_FILE):
        with open(LEGACY_DATA_FILE, "r", encoding="utf-8") as f:
            legacy_data = json.load(f)
        save_db(legacy_data)
        return legacy_data

    if os.path.exists(DATA_FILE):
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            return json.load(f)

    d = {}
    for sec in ["reg", "prot", "links", "sched", "res", "users", "try"]:
        d[sec] = {}
        for k, (name, split, lbl) in SPORTS.items():
            if sec == "users":
                title = lbl.upper() if lbl else name.upper()
                txt = (
                    "ЖЕНСКАЯ:\nменеджеры: пусто\nмедиа: пусто\n\nМУЖСКАЯ:\nМенеджмент: пусто"
                    if split else f"{title}:\nМенеджмент: пусто\nмедиа: пусто"
                )
                d[sec][k] = {"t": "text", "v": txt}
            else:
                txt = "даты отборов: пока пусто\nответственные: пока пусто" if sec == "try" else "пока пусто"
                d[sec][k] = (
                    {"female": {"t": "text", "v": txt}, "male": {"t": "text", "v": txt}}
                    if split else {"single": {"t": "text", "v": txt}}
                )
    save_db(d)
    return d

db = load_db()

def get_kb(mode, sec=None, sp=None):
    kb = types.InlineKeyboardMarkup(row_width=2 if sec and not sp else 1)
    if not sec:
        for k, title in SECTIONS.items():
            kb.add(types.InlineKeyboardButton(title, callback_data=f"{mode}_s_{k}"))
    elif not sp:
        kb.add(*[types.InlineKeyboardButton(v[0], callback_data=f"{mode}_p_{sec}_{k}") for k, v in SPORTS.items()])
        kb.add(types.InlineKeyboardButton("⬅️ В меню", callback_data=f"{mode}_main"))
    else:
        kb.add(
            types.InlineKeyboardButton("👨 Мужская", callback_data=f"{mode}_g_{sec}_{sp}_male"),
            types.InlineKeyboardButton("👩 Женская", callback_data=f"{mode}_g_{sec}_{sp}_female"),
            types.InlineKeyboardButton("⬅️ К видам спорта", callback_data=f"{mode}_s_{sec}"),
        )
    return kb

def build_item_kb(back_cb, cid=None, sub_key=None):
    kb = types.InlineKeyboardMarkup(row_width=1)
    if sub_key:
        is_sub = cid in db.get("subs", {}).get(sub_key, [])
        btn_txt = "🔕 Отписаться от расписания" if is_sub else "🔔 Отслеживать расписание матчей"
        kb.add(types.InlineKeyboardButton(btn_txt, callback_data=f"usr_sub_{sub_key}"))
    kb.add(types.InlineKeyboardButton("⬅️ Назад", callback_data=back_cb))
    return kb

def send_item(cid, title, item, back_cb, sub_key=None):
    kb = build_item_kb(back_cb, cid, sub_key)
    if isinstance(item, str) or item.get("t") == "text":
        val = item if isinstance(item, str) else item["v"]
        bot.send_message(cid, f"{title}\n\n{val}", reply_markup=kb)
    elif item["t"] == "document":
        bot.send_document(cid, item["v"], caption=f"{title}\n{item.get('c', '')}".strip(), reply_markup=kb)
    elif item["t"] == "photo":
        bot.send_photo(cid, item["v"], caption=f"{title}\n{item.get('c', '')}".strip(), reply_markup=kb)

def notify_subscribers_async(sp, gen, item):
    sub_key = f"{sp}_{gen}"
    subs = list(db.get("subs", {}).get(sub_key, []))
    if not subs:
        return

    name, _, lbl = SPORTS[sp]
    g_lbl = "Мужская" if gen == "male" else ("Женская" if gen == "female" else lbl)
    suffix = f" ({g_lbl})" if g_lbl else ""
    notif_title = f"🔔 Обновилось расписание матчей — {name}{suffix}"

    def _broadcast():
        blocked_users = []
        for uid in subs:
            try:
                send_item(uid, notif_title, item, "usr_main", sub_key)
                time.sleep(0.05)
            except telebot.apihelper.ApiTelegramException as e:
                if e.error_code in (403, 400):
                    blocked_users.append(uid)
            except Exception as e:
                print(f"Ошибка уведомления для {uid}: {e}")

        if blocked_users:
            with db_lock:
                current_subs = db.get("subs", {}).get(sub_key, [])
                db["subs"][sub_key] = [u for u in current_subs if u not in blocked_users]
            save_db(db)

    threading.Thread(target=_broadcast, daemon=True).start()
def track_user(uid):
    users = db.setdefault("users_list", [])
    if uid not in users:
        users.append(uid)
        save_db(db)

@bot.message_handler(commands=["stats"])
def stats_cmd(m):
    if m.from_user.id not in ADMINS:
        return bot.send_message(m.chat.id, "⛔ Доступно только членам созыва")

    total_users = len(db.get("users_list", []))
    subs_dict = db.get("subs", {})
    total_subs = sum(len(v) for v in subs_dict.values())

    report = [
        "📊 <b>Аналитика ССК «Сенатор»</b>\n",
        f"👥 Уникальных пользователей бота: <b>{total_users}</b>",
        f"🔔 Активных подписок на расписание: <b>{total_subs}</b>\n",
        "🏆 <b>Подписчики по сборным:</b>",
    ]

    rating = []
    for k, (name, split, lbl) in SPORTS.items():
        if split:
            c_m = len(subs_dict.get(f"{k}_male", []))
            c_f = len(subs_dict.get(f"{k}_female", []))
            if c_m > 0:
                rating.append((c_m, f"• {name} (Мужская): <b>{c_m}</b>"))
            if c_f > 0:
                rating.append((c_f, f"• {name} (Женская): <b>{c_f}</b>"))
        else:
            c_s = len(subs_dict.get(f"{k}_single", []))
            if c_s > 0:
                suffix = f" ({lbl})" if lbl else ""
                rating.append((c_s, f"• {name}{suffix}: <b>{c_s}</b>"))

    rating.sort(key=lambda x: x[0], reverse=True)
    if rating:
        report.extend([line for _, line in rating])
    else:
        report.append("<i>Пока нет ни одной подписки на расписание.</i>")

    bot.send_message(m.chat.id, "\n".join(report), parse_mode="HTML")

@bot.message_handler(commands=["start", "admin"])
def start_cmd(m):
    track_user(m.from_user.id)
    admin_state.pop(m.from_user.id, None)
    if m.text == "/admin":
        if m.from_user.id not in ADMINS:
            return bot.send_message(m.chat.id, "⛔ Нет прав доступа.")
        bot.send_message(m.chat.id, "⚙️ Панель менеджера ССК Сенатор:", reply_markup=get_kb("adm"))
    else:
        bot.send_message(m.chat.id, "🏛 Чат-бот ССК Сенатор менеджмент:", reply_markup=get_kb("usr"))

@bot.callback_query_handler(func=lambda c: True)
def cb_handler(c):
    track_user(c.from_user.id)
    mode, act, *args = c.data.split("_")
    if mode == "adm" and c.from_user.id not in ADMINS:
        return bot.answer_callback_query(c.id, "⛔ Доступ ограничен.", show_alert=True)
    cid, mid = c.message.chat.id, c.message.message_id

    if act == "main":
        admin_state.pop(c.from_user.id, None)
        bot.send_message(cid, "🏛 Выберите раздел:", reply_markup=get_kb(mode))
    elif act == "s":
        sec = args[0]
        bot.edit_message_text(f"{SECTIONS[sec]}\nВыберите вид спорта:", cid, mid, reply_markup=get_kb(mode, sec))
    elif act == "p":
        sec, sp = args
        name, split, lbl = SPORTS[sp]
        if sec == "users":
            if mode == "adm":
                admin_state[c.from_user.id] = ("users", sp)
                bot.send_message(cid, f"👇 Отправьте новый текст или файл для ({name}):")
            else:
                send_item(cid, f"👤 Контакты ответственных — {name}", db["users"][sp], f"usr_s_{sec}")
        elif split:
            bot.edit_message_text(f"{SECTIONS[sec]} — {name}\nВыберите сборную:", cid, mid, reply_markup=get_kb(mode, sec, sp))
        else:
            suffix = f" ({lbl})" if lbl else ""
            if mode == "adm":
                admin_state[c.from_user.id] = (sec, sp, "single")
                bot.send_message(cid, f"👇 Отправьте текст, документ или фото ({name}{suffix}):")
            else:
                sub_key = f"{sp}_single" if sec == "sched" else None
                send_item(cid, f"{SECTIONS[sec]} — {name}{suffix}", db[sec][sp]["single"], f"usr_s_{sec}", sub_key)
    elif act == "g":
        sec, sp, gen = args
        name = SPORTS[sp][0]
        g_lbl = "Мужская" if gen == "male" else "Женская"
        if mode == "adm":
            admin_state[c.from_user.id] = (sec, sp, gen)
            bot.send_message(cid, f"👇 Отправьте текст, документ или фото ({name} — {g_lbl}):")
        else:
            sub_key = f"{sp}_{gen}" if sec == "sched" else None
            send_item(cid, f"{SECTIONS[sec]} — {name} ({g_lbl})", db[sec][sp][gen], f"usr_p_{sec}_{sp}", sub_key)
    elif act == "sub":
        sp, gen = args
        sub_key = f"{sp}_{gen}"
        subs = db.setdefault("subs", {}).setdefault(sub_key, [])
        if cid in subs:
            subs.remove(cid)
            alert_txt = "🔕 Вы отписались от уведомлений об изменении расписания."
        else:
            subs.append(cid)
            alert_txt = "🔔 Подписка оформлена! Бот пришлёт уведомление, как только расписание обновится."
        save_db(db)
        bot.answer_callback_query(c.id, alert_txt, show_alert=True)
        back_cb = "usr_s_sched" if gen == "single" else f"usr_p_sched_{sp}"
        bot.edit_message_reply_markup(cid, mid, reply_markup=build_item_kb(back_cb, cid, sub_key))

@bot.message_handler(content_types=["text", "document", "photo"], func=lambda m: m.from_user.id in admin_state)
def save_input(m):
    st = admin_state.pop(m.from_user.id)
    val = m.document.file_id if m.content_type == "document" else (m.photo[-1].file_id if m.content_type == "photo" else m.text)
    item = {"t": m.content_type, "v": val, "c": m.caption or ""}

    if len(st) == 2:
        sec, sp = st
        db["users"][sp] = item
        desc = f"{SECTIONS[sec]} → {SPORTS[sp][0]}"
    else:
        sec, sp, gen = st
        db[sec][sp][gen] = item
        g_txt = f" ({'Мужская' if gen == 'male' else 'Женская'})" if gen in ("male", "female") else ""
        desc = f"{SECTIONS[sec]} → {SPORTS[sp][0]}{g_txt}"

    save_db(db)
    send_backup_async(m.from_user, desc)

    if len(st) == 3 and st[0] == "sched":
        notify_subscribers_async(st[1], st[2], item)
        subs_count = len(db.get("subs", {}).get(f"{st[1]}_{st[2]}", []))
        bot.send_message(
            m.chat.id,
            f"✅ Расписание сохранено! Уведомления отправляются подписчикам в фоновом режиме (подписчиков: {subs_count}).\n\nНажмите /admin для продолжения или /start для проверки.",
        )
    else:
        bot.send_message(m.chat.id, "✅ Сохранено! Резервная копия отправлена в канал президиума.\n\nНажмите /admin для продолжения или /start для проверки.")

if __name__ == "__main__":
    print("Бот ССК Сенатор менеджмент запущен (режим повышенной устойчивости)...")
    while True:
        try:
            bot.infinity_polling(skip_pending=True, timeout=30, long_polling_timeout=25)
        except Exception as e:
            print(f"Сетевой сбой, перезапуск через 3 секунды: {e}")
            time.sleep(3)


