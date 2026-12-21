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

def is_super_admin(uid):
    return uid in ADMINS

def get_user_sports(uid):
    if is_super_admin(uid):
        return list(SPORTS.keys())
    return db.get("managers", {}).get(str(uid), [])

def has_admin_access(uid):
    return is_super_admin(uid) or len(get_user_sports(uid)) > 0

def get_kb(mode, sec=None, sp=None, uid=None):
    kb = types.InlineKeyboardMarkup(row_width=2 if sec and not sp else 1)
    if not sec:
        for k, title in SECTIONS.items():
            kb.add(types.InlineKeyboardButton(title, callback_data=f"{mode}_s_{k}"))
        if mode == "usr":
            kb.add(types.InlineKeyboardButton("🔔 Мои подписки", callback_data="usr_mysubs"))
        elif mode == "adm" and is_super_admin(uid):
            kb.add(
                types.InlineKeyboardButton("👥 Управление менеджерами", callback_data="adm_mgr_list"),
                types.InlineKeyboardButton("🖼 Обложка приветствия (/start)", callback_data="adm_banner"),
            )
    elif not sp:
        allowed = get_user_sports(uid) if mode == "adm" else list(SPORTS.keys())
        kb.add(*[types.InlineKeyboardButton(SPORTS[k][0], callback_data=f"{mode}_p_{sec}_{k}") for k in allowed])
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

def format_val(raw_val):
    if raw_val.strip().lower() == "пока пусто":
        return "<i>ℹ️ Информация для этой сборной готовится менеджером и скоро появится здесь.</i>"
    return raw_val

def send_item(cid, title, item, back_cb, sub_key=None):
    kb = build_item_kb(back_cb, cid, sub_key)
    if isinstance(item, str) or item.get("t") == "text":
        val = format_val(item if isinstance(item, str) else item["v"])
        bot.send_message(cid, f"<b>{title}</b>\n\n{val}", parse_mode="HTML", reply_markup=kb)
    elif item["t"] == "document":
        cap = f"<b>{title}</b>\n{item.get('c', '')}".strip()[:950]
        bot.send_document(cid, item["v"], caption=cap, parse_mode="HTML", reply_markup=kb)
    elif item["t"] == "photo":
        cap = f"<b>{title}</b>\n{item.get('c', '')}".strip()[:950]
        bot.send_photo(cid, item["v"], caption=cap, parse_mode="HTML", reply_markup=kb)

def send_welcome(cid, uid):
    welcome_txt = (
        "🏛 <b>Добро пожаловать в цифровой хаб ССК «Сенатор»!</b>\n\n"
        "Здесь собрана вся актуальная информация по 21 сборной академии:\n"
        "• 📅 <b>Расписание игр</b> и мгновенные уведомления об изменениях\n"
        "• 🔥 <b>Даты отборов</b> и прямые контакты менеджеров\n"
        "• 📄 <b>Регламенты</b>, протоколы и турнирные результаты\n\n"
        "👇 <i>Выберите интересующий раздел:</i>"
    )
    kb = get_kb("usr", uid=uid)
    banner_id = db.get("welcome_banner")
    if banner_id:
        try:
            return bot.send_photo(cid, banner_id, caption=welcome_txt, parse_mode="HTML", reply_markup=kb)
        except Exception:
            pass
    bot.send_message(cid, welcome_txt, parse_mode="HTML", reply_markup=kb)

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
    admin_state.pop(m.from_user.id, None)
    if not is_super_admin(m.from_user.id):
        return bot.send_message(m.chat.id, "⛔ Доступно только членам созыва.")
    total_users = len(db.get("users_list", []))
    subs_dict = db.get("subs", {})
    total_subs = sum(len(v) for v in subs_dict.values())
    total_mgrs = len(db.get("managers", {}))
    report = [
        "📊 <b>Аналитика ССК «Сенатор»</b>\n",
        f"👥 Уникальных пользователей бота: <b>{total_users}</b>",
        f"🔔 Активных подписок на расписание: <b>{total_subs}</b>",
        f"🧑‍💼 Назначенных менеджеров сборных: <b>{total_mgrs}</b>\n",
        "🏆 <b>Подписчики по сборным:</b>",
    ]
    rating = []
    for k, (name, split, lbl) in SPORTS.items():
        if split:
            c_m = len(subs_dict.get(f"{k}_male", []))
            c_f = len(subs_dict.get(f"{k}_female", []))
            if c_m > 0: rating.append((c_m, f"• {name} (Мужская): <b>{c_m}</b>"))
            if c_f > 0: rating.append((c_f, f"• {name} (Женская): <b>{c_f}</b>"))
        else:
            c_s = len(subs_dict.get(f"{k}_single", []))
            if c_s > 0:
                suffix = f" ({lbl})" if lbl else ""
                rating.append((c_s, f"• {name}{suffix}: <b>{c_s}</b>"))
    rating.sort(key=lambda x: x[0], reverse=True)
    report.extend([line for _, line in rating] if rating else ["<i>Пока нет подписок.</i>"])
    bot.send_message(m.chat.id, "\n".join(report), parse_mode="HTML")
    @bot.message_handler(commands=["start", "admin"])
def start_cmd(m):
    uid = m.from_user.id
    track_user(uid)
    admin_state.pop(uid, None)
    if m.text == "/admin":
        if not has_admin_access(uid):
            return bot.send_message(m.chat.id, "⛔ Нет прав доступа.")
        role = "Созыв ССК Сенатор" if is_super_admin(uid) else "Менеджер сборной"
        bot.send_message(m.chat.id, f"⚙️ <b>Панель управления ({role}):</b>", parse_mode="HTML", reply_markup=get_kb("adm", uid=uid))
    else:
        send_welcome(m.chat.id, uid)

def safe_edit(cid, mid, text, kb):
    try:
        bot.edit_message_text(text, cid, mid, parse_mode="HTML", reply_markup=kb)
    except Exception:
        bot.send_message(cid, text, parse_mode="HTML", reply_markup=kb)

@bot.callback_query_handler(func=lambda c: True)
def cb_handler(c):
    uid = c.from_user.id
    track_user(uid)
    mode, act, *args = c.data.split("_")
    if mode == "adm" and not has_admin_access(uid):
        return bot.answer_callback_query(c.id, "⛔ Доступ ограничен.", show_alert=True)
    cid, mid = c.message.chat.id, c.message.message_id

    try:
        if act == "main":
            admin_state.pop(uid, None)
            if mode == "usr":
                send_welcome(cid, uid)
            else:
                bot.send_message(cid, "⚙️ <b>Панель управления:</b>", parse_mode="HTML", reply_markup=get_kb("adm", uid=uid))
        elif act == "mysubs":
            user_subs = [k for k, u_list in db.get("subs", {}).items() if cid in u_list]
            kb = types.InlineKeyboardMarkup(row_width=1)
            if not user_subs:
                txt = "🔔 <b>Мои подписки</b>\n\n<i>Вы пока не отслеживаете расписание ни одной сборной. Перейдите в раздел «📅 Расписание матчей» и нажмите кнопку подписки под нужной командой.</i>"
            else:
                txt = "🔔 <b>Мои подписки</b>\n\nНажмите на сборную ниже, чтобы отключить уведомления:"
                for sk in user_subs:
                    sp, gen = sk.split("_")
                    if sp in SPORTS:
                        name, _, lbl = SPORTS[sp]
                        g_lbl = "Мужская" if gen == "male" else ("Женская" if gen == "female" else lbl)
                        suffix = f" ({g_lbl})" if g_lbl else ""
                        kb.add(types.InlineKeyboardButton(f"🔕 Отписаться: {name}{suffix}", callback_data=f"usr_unsub_{sk}"))
            kb.add(types.InlineKeyboardButton("⬅️ В меню", callback_data="usr_main"))
            safe_edit(cid, mid, txt, kb)
        elif act == "unsub":
            sk = "_".join(args)
            subs = db.get("subs", {}).get(sk, [])
            if cid in subs:
                subs.remove(cid)
                save_db(db)
            bot.answer_callback_query(c.id, "🔕 Подписка отключена.", show_alert=True)
            c.data = "usr_mysubs"
            return cb_handler(c)
        elif act == "banner":
            if not is_super_admin(uid):
                return bot.answer_callback_query(c.id, "⛔ Только для членов созыва.", show_alert=True)
            admin_state[uid] = ("set_banner",)
            bot.send_message(cid, "🖼 Отправьте картинку для обложки приветствия <code>/start</code> (или отправьте слово <b>удалить</b>, чтобы убрать текущую обложку):", parse_mode="HTML")
        elif act == "mgr":
            if not is_super_admin(uid):
                return bot.answer_callback_query(c.id, "⛔ Только для членов созыва.", show_alert=True)
            sub_act = args[0]
            if sub_act == "list":
                kb = types.InlineKeyboardMarkup(row_width=2)
                kb.add(*[types.InlineKeyboardButton(v[0], callback_data=f"adm_mgr_sp_{k}") for k, v in SPORTS.items()])
                kb.add(types.InlineKeyboardButton("⬅️ В меню", callback_data="adm_main"))
                safe_edit(cid, mid, "👥 <b>Выберите вид спорта для управления менеджерами:</b>", kb)
            elif sub_act == "sp":
                sp = args[1]
                mgrs = [u for u, sps in db.get("managers", {}).items() if sp in sps]
                names = db.get("mgr_names", {})
                lines = [f"• {names.get(u, 'Пользователь')} (ID: <code>{u}</code>)" for u in mgrs]
                txt = f"🧑‍💼 <b>Менеджеры — {SPORTS[sp][0]}:</b>\n\n" + ("\n".join(lines) if lines else "<i>Никто не назначен</i>")
                kb = types.InlineKeyboardMarkup(row_width=1)
                kb.add(types.InlineKeyboardButton("➕ Назначить менеджера", callback_data=f"adm_mgr_add_{sp}"))
                for u in mgrs:
                    kb.add(types.InlineKeyboardButton(f"❌ Удалить {names.get(u, u)}", callback_data=f"adm_mgr_del_{sp}_{u}"))
                kb.add(types.InlineKeyboardButton("⬅️ К видам спорта", callback_data="adm_mgr_list"))
                safe_edit(cid, mid, txt, kb)
            elif sub_act == "add":
                sp = args[1]
                admin_state[uid] = ("add_mgr", sp)
                bot.send_message(cid, f"👇 Перешлите любое сообщение от будущего менеджера (<b>{SPORTS[sp][0]}</b>) или отправьте его цифровой Telegram ID (узнать ID можно в @userinfobot):", parse_mode="HTML")
            elif sub_act == "del":
                sp, target_u = args[1], args[2]
                mgrs_dict = db.get("managers", {})
                if target_u in mgrs_dict and sp in mgrs_dict[target_u]:
                    mgrs_dict[target_u].remove(sp)
                    if not mgrs_dict[target_u]:
                        del mgrs_dict[target_u]
                    save_db(db)
                bot.answer_callback_query(c.id, "✅ Права менеджера сняты.", show_alert=True)
                c.data = f"adm_mgr_sp_{sp}"
                return cb_handler(c)
        elif act == "s":
            sec = args[0]
            safe_edit(cid, mid, f"<b>{SECTIONS[sec]}</b>\nВыберите вид спорта:", get_kb(mode, sec, uid=uid))
        elif act == "p":
            sec, sp = args
            if mode == "adm" and sp not in get_user_sports(uid):
                return bot.answer_callback_query(c.id, "⛔ Нет прав на этот вид спорта.", show_alert=True)
            name, split, lbl = SPORTS[sp]
            if sec == "users":
                if mode == "adm":
                    admin_state[uid] = ("users", sp)
                    bot.send_message(cid, f"👇 Отправьте новый текст или файл для <b>{name}</b>:", parse_mode="HTML")
                else:
                    send_item(cid, f"👤 Контакты ответственных — {name}", db["users"][sp], f"usr_s_{sec}")
            elif split:
                safe_edit(cid, mid, f"<b>{SECTIONS[sec]} — {name}</b>\nВыберите сборную:", get_kb(mode, sec, sp, uid=uid))
            else:
                suffix = f" ({lbl})" if lbl else ""
                if mode == "adm":
                    admin_state[uid] = (sec, sp, "single")
                    bot.send_message(cid, f"👇 Отправьте текст, документ или фото (<b>{name}{suffix}</b>):", parse_mode="HTML")
                else:
                    sub_key = f"{sp}_single" if sec == "sched" else None
                    send_item(cid, f"{SECTIONS[sec]} — {name}{suffix}", db[sec][sp]["single"], f"usr_s_{sec}", sub_key)
        elif act == "g":
            sec, sp, gen = args
            if mode == "adm" and sp not in get_user_sports(uid):
                return bot.answer_callback_query(c.id, "⛔ Нет прав на этот вид спорта.", show_alert=True)
            name = SPORTS[sp][0]
            g_lbl = "Мужская" if gen == "male" else "Женская"
            if mode == "adm":
                admin_state[uid] = (sec, sp, gen)
                bot.send_message(cid, f"👇 Отправьте текст, документ или фото (<b>{name} — {g_lbl}</b>):", parse_mode="HTML")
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
    except Exception as e:
        print(f"Callback error: {e}")
    finally:
        try:
            bot.answer_callback_query(c.id)
        except Exception:
            pass

@bot.message_handler(content_types=["text", "document", "photo"], func=lambda m: m.from_user.id in admin_state)
def save_input(m):
    if m.content_type == "text" and m.text.startswith("/"):
        admin_state.pop(m.from_user.id, None)
        if m.text == "/stats":
            return stats_cmd(m)
        return start_cmd(m)

    st = admin_state.pop(m.from_user.id)
    if st[0] == "set_banner":
        if m.content_type == "photo":
            db["welcome_banner"] = m.photo[-1].file_id
            save_db(db)
            send_backup_async(m.from_user, "Обновлена обложка приветствия (/start)")
            return bot.send_message(m.chat.id, "✅ Обложка приветствия установлена! Нажмите /start, чтобы посмотреть, как она выглядит.")
        elif m.content_type == "text" and m.text.strip().lower() == "удалить":
            db.pop("welcome_banner", None)
            save_db(db)
            return bot.send_message(m.chat.id, "🗑 Обложка удалена. Теперь /start будет открываться текстовой карточкой.")
        else:
            admin_state[m.from_user.id] = st
            return bot.send_message(m.chat.id, "⚠️ Пожалуйста, отправьте именно картинку (фото) или напишите слово <b>удалить</b>.", parse_mode="HTML")

    if st[0] == "add_mgr":
        sp = st[1]
        target_id = None
        target_name = None
        if getattr(m, "forward_from", None):
            target_id = str(m.forward_from.id)
            target_name = f"@{m.forward_from.username}" if m.forward_from.username else m.forward_from.first_name
        elif m.text and m.text.strip().isdigit():
            target_id = m.text.strip()
            target_name = f"ID {target_id}"
        else:
            admin_state[m.from_user.id] = st
            return bot.send_message(m.chat.id, "⚠️ Не удалось определить ID (у пользователя закрыта пересылка аккаунта). Попросите его отправить /start боту @userinfobot и пришлите сюда его цифровой ID:", parse_mode="HTML")

        mgrs = db.setdefault("managers", {}).setdefault(target_id, [])
        if sp not in mgrs:
            mgrs.append(sp)
        db.setdefault("mgr_names", {})[target_id] = target_name
        save_db(db)
        send_backup_async(m.from_user, f"Назначен менеджер {target_name} → {SPORTS[sp][0]}")
        return bot.send_message(m.chat.id, f"✅ {target_name} назначен менеджером на <b>{SPORTS[sp][0]}</b>!\nНажмите /admin для продолжения.", parse_mode="HTML")

    val = m.document.file_id if m.content_type == "document" else (m.photo[-1].file_id if m.content_type == "photo" else m.text)
    item = {"t": m.content_type, "v": val, "c": (m.caption or "")[:900]}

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
        bot.send_message(m.chat.id, f"✅ Расписание сохранено! Уведомления отправляются в фоне (подписчиков: {subs_count}).\n\nНажмите /admin или /start.")
    else:
        bot.send_message(m.chat.id, "✅ Сохранено! Резервная копия отправлена в канал.\n\nНажмите /admin или /start.")

if __name__ == "__main__":
    print("Бот ССК Сенатор менеджмент запущен (финальная сборка)...")
    while True:
        try:
            bot.infinity_polling(skip_pending=True, timeout=30, long_polling_timeout=25)
        except Exception as e:
            print(f"Сетевой сбой, перезапуск через 3 секунды: {e}")
            time.sleep(3)



