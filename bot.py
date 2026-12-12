import json, os, telebot
from telebot import types

TOKEN = "9246140452:AAFVSTZXAS_Je67FYtaJobu3Xgb6AxcYRUI"
ADMINS = [1237585656]
DATA_FILE = "senator_data.json"
bot = telebot.TeleBot(TOKEN)
admin_state = {}

SPORTS = {
    "minifootball": ("Мини-футбол", True, ""),
    "gym": ("Гимнастика", False, "только женская сборная"),
    "billiard": ("Бильярд", False, "общий состав"),
    "badminton": ("Бадминтон", False, "только смешанный состав"),
    "basket": ("Баскетбол", True, ""),
    "power": ("Пауэрлифтинг", False, "совместные соревнования"),
    "martial": ("Единоборства", False, "только мужская сборная"),
    "handball": ("Гандбол", False, "только женская сборная"),
    "tabletennis": ("Настольный теннис", False, "общий состав"),
    "volley": ("Волейбол", True, ""),
    "tennis": ("Большой теннис", False, "общий состав"),
    "darts": ("Дартс", False, "общий состав"),
    "swim": ("Плавание", False, "общий состав"),
    "chess": ("Шахматы", False, "общий состав"),
    "hockey": ("Хоккей", False, "только мужская сборная"),
    "cybersport": ("Киберспорт", False, "общий состав"),
    "arm": ("Армрестлинг", False, "общий состав"),
    "cheer": ("Чирлидинг", False, "общий состав"),
    "athletics": ("Лёгкая атлетика", False, "общий состав"),
    "football8": ("Футбол 8х8", False, "только мужская сборная"),
    "football11": ("Футбол 11х11", False, "только мужская сборная"),
}

SECTIONS = {
    "reg": "📄 Регламенты", "prot": "📋 Протоколы",
    "links": "🔗 Ссылки на сайты", "sched": "📅 Расписание матчей",
    "res": "🏆 Результаты матчей", "users": "👤 Юзы ответственных",
    "try": "🔥 Отборы в сборные",
}

def save_db(d):
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=2)
def load_db():
    if os.path.exists(DATA_FILE):
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    d = {"links": {"t": "text", "v": "пока пусто"}}
    for sec in ["reg", "prot", "sched", "res", "users", "try"]:
        d[sec] = {}
        for k, (name, split, lbl) in SPORTS.items():
            if sec == "users":
                txt = f"ЖЕНСКАЯ:\nменеджеры: пусто\nмедиа: пусто\n\nМУЖСКАЯ:\nМенеджмент: пусто" if split else f"{lbl.upper()}:\nМенеджмент: пусто\nмедиа: пусто"
                d[sec][k] = {"t": "text", "v": txt}
            else:
                txt = "даты отборов: пока пусто\nответственные: пока пусто" if sec == "try" else "пока пусто"
                d[sec][k] = {"female": {"t": "text", "v": txt}, "male": {"t": "text", "v": txt}} if split else {"single": {"t": "text", "v": txt}}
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

def send_item(cid, title, item, back_cb):
    kb = types.InlineKeyboardMarkup().add(types.InlineKeyboardButton("⬅️ Назад", callback_data=back_cb))
    if isinstance(item, str) or item.get("t") == "text":
        val = item if isinstance(item, str) else item["v"]
        bot.send_message(cid, f"{title}\n\n{val}", reply_markup=kb)
    elif item["t"] == "document":
        bot.send_document(cid, item["v"], caption=f"{title}\n{item.get('c', '')}".strip(), reply_markup=kb)
    elif item["t"] == "photo":
        bot.send_photo(cid, item["v"], caption=f"{title}\n{item.get('c', '')}".strip(), reply_markup=kb)

@bot.message_handler(commands=["start", "admin"])
def start_cmd(m):
    admin_state.pop(m.from_user.id, None)
    if m.text == "/admin":
        if m.from_user.id not in ADMINS:
            return bot.send_message(m.chat.id, "⛔ Нет прав.")
        bot.send_message(m.chat.id, "⚙️ Панель менеджера:", reply_markup=get_kb("adm"))
    else:
        bot.send_message(m.chat.id, "🏛 Чат-бот ССК Сенатор менеджмент:", reply_markup=get_kb("usr"))
@bot.callback_query_handler(func=lambda c: True)
def cb_handler(c):
    mode, act, *args = c.data.split("_")
    if mode == "adm" and c.from_user.id not in ADMINS:
        return
    cid, mid = c.message.chat.id, c.message.message_id

    if act == "main":
        admin_state.pop(c.from_user.id, None)
        bot.send_message(cid, "🏛 Выберите раздел:", reply_markup=get_kb(mode))
    elif act == "s":
        sec = args[0]
        if sec == "links":
            if mode == "adm":
                admin_state[c.from_user.id] = ("links",)
                bot.send_message(cid, "👇 Отправьте текст, файл или фото для раздела Ссылки:")
            else:
                send_item(cid, "🔗 Ссылки на сайты", db["links"], "usr_main")
        else:
            bot.edit_message_text(f"{SECTIONS[sec]}\nВыберите вид спорта:", cid, mid, reply_markup=get_kb(mode, sec))
    elif act == "p":
        sec, sp = args
        name, split, lbl = SPORTS[sp]
        if sec == "users":
            if mode == "adm":
                admin_state[c.from_user.id] = ("users", sp)
                bot.send_message(cid, f"👇 Отправьте новый текст или файл для ({name}):")
            else:
                send_item(cid, f"👤 Ответственные — {name}", db["users"][sp], f"usr_s_{sec}")
        elif split:
            bot.edit_message_text(f"{SECTIONS[sec]} — {name}\nВыберите сборную:", cid, mid, reply_markup=get_kb(mode, sec, sp))
        else:
            if mode == "adm":
                admin_state[c.from_user.id] = (sec, sp, "single")
                bot.send_message(cid, f"👇 Отправьте текст, документ или фото ({name} — {lbl}):")
            else:
                send_item(cid, f"{SECTIONS[sec]} — {name} ({lbl})", db[sec][sp]["single"], f"usr_s_{sec}")
    elif act == "g":
        sec, sp, gen = args
        name = SPORTS[sp][0]
        g_lbl = "Мужская" if gen == "male" else "Женская"
        if mode == "adm":
            admin_state[c.from_user.id] = (sec, sp, gen)
            bot.send_message(cid, f"👇 Отправьте текст, документ или фото ({name} — {g_lbl}):")
        else:
            send_item(cid, f"{SECTIONS[sec]} — {name} ({g_lbl})", db[sec][sp][gen], f"usr_p_{sec}_{sp}")

@bot.message_handler(content_types=["text", "document", "photo"], func=lambda m: m.from_user.id in admin_state)
def save_input(m):
    st = admin_state.pop(m.from_user.id)
    val = m.document.file_id if m.content_type == "document" else (m.photo[-1].file_id if m.content_type == "photo" else m.text)
    item = {"t": m.content_type, "v": val, "c": m.caption or ""}
    if len(st) == 1:
        db["links"] = item
    elif len(st) == 2:
        db["users"][st[1]] = item
    else:
        db[st[0]][st[1]][st[2]] = item
    save_db(db)
    bot.send_message(m.chat.id, "✅ Сохранено! Нажмите /admin для продолжения или /start для проверки.")

if __name__ == "__main__":
    print("Бот запущен...")
    bot.infinity_polling(skip_pending=True)


