import json
import os
import telebot
from telebot import types

# ================= НАСТРОЙКИ =================
TOKEN = "9246140452:AAFVSTZXAS_Je67FYtaJobu3Xgb6AxcYRUI"
ADMINS = [1237585656]  # Замените на ваш цифровой ID из @userinfobot
DATA_FILE = "senator_data.json"
# =============================================

bot = telebot.TeleBot(TOKEN)

# split=True означает выбор между М и Ж (только мини-футбол, баскетбол, волейбол)
# label — подпись для видов спорта без разделения
SPORTS = {
    "minifootball": {"name": "Мини-футбол", "split": True, "label": ""},
    "gym": {"name": "Гимнастика", "split": False, "label": "только женская сборная"},
    "billiard": {"name": "Бильярд", "split": False, "label": "общий состав"},
    "badminton": {"name": "Бадминтон", "split": False, "label": "только смешанный состав"},
    "basket": {"name": "Баскетбол", "split": True, "label": ""},
    "power": {"name": "Пауэрлифтинг", "split": False, "label": "совместные соревнования"},
    "martial": {"name": "Единоборства", "split": False, "label": "только мужская сборная"},
    "handball": {"name": "Гандбол", "split": False, "label": "только женская сборная"},
    "tabletennis": {"name": "Настольный теннис", "split": False, "label": "общий состав"},
    "volley": {"name": "Волейбол", "split": True, "label": ""},
    "tennis": {"name": "Большой теннис", "split": False, "label": "общий состав"},
    "darts": {"name": "Дартс", "split": False, "label": "общий состав"},
    "swim": {"name": "Плавание", "split": False, "label": "общий состав"},
    "chess": {"name": "Шахматы", "split": False, "label": "общий состав"},
    "hockey": {"name": "Хоккей", "split": False, "label": "только мужская сборная"},
    "cybersport": {"name": "Киберспорт", "split": False, "label": "общий состав"},
    "arm": {"name": "Армрестлинг", "split": False, "label": "общий состав"},
    "cheer": {"name": "Чирлидинг", "split": False, "label": "общий состав"},
    "athletics": {"name": "Лёгкая атлетика", "split": False, "label": "общий состав"},
    "football8": {"name": "Футбол 8х8", "split": False, "label": "только мужская сборная"},
    "football11": {"name": "Футбол 11х11", "split": False, "label": "только мужская сборная"},
}

SECTIONS = {
    "reg": "📄 Регламенты",
    "prot": "📋 Протоколы",
    "links": "🔗 Ссылки на сайты",
    "sched": "📅 Расписание матчей",
    "res": "🏆 Результаты матчей",
    "users": "👤 Юзы ответственных",
    "try": "🔥 Отборы в сборные",
}

admin_state = {}


def load_data():
    if os.path.exists(DATA_FILE):
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            return json.load(f)

    data = {"links": "пока пусто"}
    for sec in ["reg", "prot", "sched", "res", "users", "try"]:
        data[sec] = {}
        for sp_key, sp_info in SPORTS.items():
            if sec == "users":
                if sp_info["split"]:
                    data[sec][sp_key] = (
                        "ЖЕНСКАЯ СБОРНАЯ:\n"
                        "менеджеры: пока пусто\n"
                        "медиа: пока пусто\n\n"
                        "МУЖСКАЯ СБОРНАЯ:\n"
                        "Менеджмент: пока пусто"
                    )
                else:
                    title = sp_info["label"].upper()
                    data[sec][sp_key] = (
                        f"{title}:\n"
                        "Менеджмент: пока пусто\n"
                        "медиа: пока пусто"
                    )
            elif sec == "try":
                template = (
                    "даты ближайших отборов в сборную: пока пусто\n"
                    "ответственные за отбор: пока пусто"
                )
                if sp_info["split"]:
                    data[sec][sp_key] = {"female": template, "male": template}
                else:
                    data[sec][sp_key] = {"single": template}
            else:
                if sp_info["split"]:
                    data[sec][sp_key] = {"female": "пока пусто", "male": "пока пусто"}
                else:
                    data[sec][sp_key] = {"single": "пока пусто"}

    save_data(data)
    return data


def save_data(data):
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=4)


db = load_data()


def main_menu_kb(is_admin=False):
    kb = types.InlineKeyboardMarkup(row_width=1)
    prefix = "adm_sec_" if is_admin else "usr_sec_"
    for key, title in SECTIONS.items():
        kb.add(types.InlineKeyboardButton(title, callback_data=f"{prefix}{key}"))
    return kb


def sports_kb(sec_key, is_admin=False):
    kb = types.InlineKeyboardMarkup(row_width=2)
    prefix = "adm_sp_" if is_admin else "usr_sp_"
    buttons = [
        types.InlineKeyboardButton(info["name"], callback_data=f"{prefix}{sec_key}_{sp_key}")
        for sp_key, info in SPORTS.items()
    ]
    kb.add(*buttons)
    back_cb = "adm_main" if is_admin else "usr_main"
    kb.add(types.InlineKeyboardButton("⬅️ Назад в меню", callback_data=back_cb))
    return kb


def gender_kb(sec_key, sp_key, is_admin=False):
    kb = types.InlineKeyboardMarkup(row_width=2)
    prefix = "adm_gen_" if is_admin else "usr_gen_"
    kb.add(
        types.InlineKeyboardButton("👨 Мужская сборная", callback_data=f"{prefix}{sec_key}_{sp_key}_male"),
        types.InlineKeyboardButton("👩 Женская сборная", callback_data=f"{prefix}{sec_key}_{sp_key}_female"),
    )
    back_prefix = "adm_sec_" if is_admin else "usr_sec_"
    kb.add(types.InlineKeyboardButton("⬅️ К видам спорта", callback_data=f"{back_prefix}{sec_key}"))
    return kb


@bot.message_handler(commands=["start"])
def cmd_start(message):
    admin_state.pop(message.from_user.id, None)
    bot.send_message(
        message.chat.id,
        "🏛 Чат-бот ССК Сенатор менеджмент\n\nВыберите нужный раздел:",
        reply_markup=main_menu_kb(is_admin=False),
    )


@bot.message_handler(commands=["admin"])
def cmd_admin(message):
    if message.from_user.id not in ADMINS:
        bot.send_message(message.chat.id, "⛔ У вас нет прав администратора.")
        return
    admin_state.pop(message.from_user.id, None)
    bot.send_message(
        message.chat.id,
        "⚙️ Панель менеджера ССК Сенатор\n\nВыберите раздел, который хотите обновить:",
        reply_markup=main_menu_kb(is_admin=True),
    )
@bot.callback_query_handler(func=lambda c: c.data.startswith("usr_"))
def handle_user_callbacks(call):
    data = call.data

    if data == "usr_main":
        bot.edit_message_text(
            "🏛 Чат-бот ССК Сенатор менеджмент\n\nВыберите нужный раздел:",
            call.message.chat.id,
            call.message.message_id,
            reply_markup=main_menu_kb(is_admin=False),
        )

    elif data.startswith("usr_sec_"):
        sec_key = data.replace("usr_sec_", "")
        if sec_key == "links":
            kb = types.InlineKeyboardMarkup()
            kb.add(types.InlineKeyboardButton("⬅️ Назад в меню", callback_data="usr_main"))
            bot.edit_message_text(
                f"🔗 Ссылки на сайты:\n\n{db['links']}",
                call.message.chat.id,
                call.message.message_id,
                reply_markup=kb,
            )
        else:
            bot.edit_message_text(
                f"{SECTIONS[sec_key]}\n\nВыберите вид спорта:",
                call.message.chat.id,
                call.message.message_id,
                reply_markup=sports_kb(sec_key, is_admin=False),
            )

    elif data.startswith("usr_sp_"):
        _, _, sec_key, sp_key = data.split("_")
        sp_info = SPORTS[sp_key]

        if sec_key == "users":
            kb = types.InlineKeyboardMarkup()
            kb.add(types.InlineKeyboardButton("⬅️ К видам спорта", callback_data=f"usr_sec_{sec_key}"))
            text = f"👤 Юзы ответственных — {sp_info['name']}\n\n{db['users'][sp_key]}"
            bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=kb)
            return

        if sp_info["split"]:
            bot.edit_message_text(
                f"{SECTIONS[sec_key]} — {sp_info['name']}\n\nВыберите сборную:",
                call.message.chat.id,
                call.message.message_id,
                reply_markup=gender_kb(sec_key, sp_key, is_admin=False),
            )
        else:
            kb = types.InlineKeyboardMarkup()
            kb.add(types.InlineKeyboardButton("⬅️ К видам спорта", callback_data=f"usr_sec_{sec_key}"))
            content = db[sec_key][sp_key]["single"]
            text = f"{SECTIONS[sec_key]} — {sp_info['name']} ({sp_info['label']})\n\n{content}"
            bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=kb)

    elif data.startswith("usr_gen_"):
        _, _, sec_key, sp_key, gender = data.split("_")
        sp_name = SPORTS[sp_key]["name"]
        gen_name = "Мужская сборная" if gender == "male" else "Женская сборная"
        content = db[sec_key][sp_key][gender]

        kb = types.InlineKeyboardMarkup()
        kb.add(types.InlineKeyboardButton("⬅️ Назад", callback_data=f"usr_sp_{sec_key}_{sp_key}"))
        text = f"{SECTIONS[sec_key]} — {sp_name} ({gen_name})\n\n{content}"
        bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=kb)


@bot.callback_query_handler(func=lambda c: c.data.startswith("adm_"))
def handle_admin_callbacks(call):
    if call.from_user.id not in ADMINS:
        return
    data = call.data

    if data == "adm_main":
        admin_state.pop(call.from_user.id, None)
        bot.edit_message_text(
            "⚙️ Панель менеджера ССК Сенатор\n\nВыберите раздел для редактирования:",
            call.message.chat.id,
            call.message.message_id,
            reply_markup=main_menu_kb(is_admin=True),
        )

    elif data.startswith("adm_sec_"):
        sec_key = data.replace("adm_sec_", "")
        if sec_key == "links":
            admin_state[call.from_user.id] = {"sec": "links"}
            bot.edit_message_text(
                f"✏️ Редактирование раздела: Ссылки на сайты\n\nТекущий текст:\n{db['links']}\n\n👇 Отправьте новым сообщением актуальные ссылки:",
                call.message.chat.id,
                call.message.message_id,
            )
        else:
            bot.edit_message_text(
                f"⚙️ Редактирование: {SECTIONS[sec_key]}\n\nВыберите вид спорта:",
                call.message.chat.id,
                call.message.message_id,
                reply_markup=sports_kb(sec_key, is_admin=True),
            )

    elif data.startswith("adm_sp_"):
        _, _, sec_key, sp_key = data.split("_")
        sp_info = SPORTS[sp_key]

        if sec_key == "users":
            admin_state[call.from_user.id] = {"sec": "users", "sp": sp_key}
            current = db["users"][sp_key]
            bot.edit_message_text(
                f"✏️ Редактирование: Юзы ответственных — {sp_info['name']}\n\nТекущий текст (скопируйте, заполните и отправьте обратно):\n\n{current}",
                call.message.chat.id,
                call.message.message_id,
            )
            return

        if sp_info["split"]:
            bot.edit_message_text(
                f"⚙️ {SECTIONS[sec_key]} — {sp_info['name']}\n\nВыберите сборную:",
                call.message.chat.id,
                call.message.message_id,
                reply_markup=gender_kb(sec_key, sp_key, is_admin=True),
            )
        else:
            admin_state[call.from_user.id] = {"sec": sec_key, "sp": sp_key, "gen": "single"}
            current = db[sec_key][sp_key]["single"]
            bot.edit_message_text(
                f"✏️ Редактирование: {SECTIONS[sec_key]} — {sp_info['name']} ({sp_info['label']})\n\nТекущий текст:\n{current}\n\n👇 Отправьте новый текст следующим сообщением:",
                call.message.chat.id,
                call.message.message_id,
            )

    elif data.startswith("adm_gen_"):
        _, _, sec_key, sp_key, gender = data.split("_")
        admin_state[call.from_user.id] = {"sec": sec_key, "sp": sp_key, "gen": gender}
        sp_name = SPORTS[sp_key]["name"]
        gen_name = "Мужская" if gender == "male" else "Женская"
        current = db[sec_key][sp_key][gender]

        bot.edit_message_text(
            f"✏️ Редактирование: {SECTIONS[sec_key]} — {sp_name} ({gen_name})\n\nТекущий текст:\n{current}\n\n👇 Отправьте новый текст следующим сообщением:",
            call.message.chat.id,
            call.message.message_id,
        )


@bot.message_handler(func=lambda m: m.from_user.id in admin_state)
def save_admin_input(message):
    uid = message.from_user.id
    state = admin_state.pop(uid)
    new_text = message.text

    sec = state["sec"]
    if sec == "links":
        db["links"] = new_text
    elif sec == "users":
        db["users"][state["sp"]] = new_text
    else:
        db[sec][state["sp"]][state["gen"]] = new_text

    save_data(db)
    bot.send_message(
        message.chat.id,
        "✅ Данные успешно обновлены!\n\nНажмите /admin, чтобы изменить что-то еще, или /start для проверки меню.",
    )


if __name__ == "__main__":
    print("Бот ССК Сенатор менеджмент запущен...")
    bot.infinity_polling(skip_pending=True)
