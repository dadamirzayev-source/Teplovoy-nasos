"""Telegram-бот «Тепло-Подбор»: подбор теплового насоса и фанкоилов на объекте.
Работает на чистом Python 3.8+, без установки библиотек.

Запуск:
    export BOT_TOKEN=123456:ABC...      (Windows: set BOT_TOKEN=123456:ABC...)
    python bot.py
"""
import json
import os
import time
import urllib.parse
import urllib.request

import calc as C

HERE = os.path.dirname(os.path.abspath(__file__))
TOKEN_FILE = os.path.join(HERE, "token.txt")
TOKEN = os.environ.get("BOT_TOKEN", "").strip()
if not TOKEN and os.path.exists(TOKEN_FILE):
    with open(TOKEN_FILE, encoding="utf-8") as fh:
        TOKEN = fh.read().strip()
if not TOKEN:
    print("Вставьте токен бота от @BotFather (правая кнопка мыши — вставить) и нажмите Enter:")
    TOKEN = input("> ").strip()
    with open(TOKEN_FILE, "w", encoding="utf-8") as fh:
        fh.write(TOKEN)
API = f"https://api.telegram.org/bot{TOKEN}/"
DATA = os.path.join(HERE, "data.json")
QUICK = ["Гостиная", "Спальня", "Детская", "Кухня", "Кабинет", "Санузел", "Холл"]

try:
    with open(DATA, encoding="utf-8") as fh:
        users = json.load(fh)
except Exception:
    users = {}


def save():
    tmp = DATA + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(users, fh, ensure_ascii=False)
    os.replace(tmp, DATA)


def api(method, **params):
    data = urllib.parse.urlencode(
        {k: json.dumps(v, ensure_ascii=False) if isinstance(v, (dict, list)) else v for k, v in params.items()}
    ).encode()
    with urllib.request.urlopen(API + method, data=data, timeout=70) as r:
        return json.loads(r.read().decode())


def kb(rows):
    """rows: [[(текст, data), ...], ...]"""
    return {"inline_keyboard": [[{"text": t, "callback_data": d} for t, d in row] for row in rows]}


def chunk(items, n):
    return [items[i:i + n] for i in range(0, len(items), n)]


def send(chat, text, buttons=None):
    p = dict(chat_id=chat, text=text)
    if buttons:
        p["reply_markup"] = kb(buttons)
    api("sendMessage", **p)


QMENU = [[("⚡ Новый быстрый расчёт", "m:quick")], [("🏠 Подробно по комнатам", "m:new")]]
START = [[("⚡ Быстрый расчёт: дом целиком", "m:quick")], [("🌀 Фанкоилы: мощность и стоимость", "m:fc")],
         [("🏠 Подробно по комнатам", "m:new")]]
FMENU = [[("🌀 Новый расчёт фанкоилов", "m:fc")], [("💲 Мои цены", "m:prices"), ("⚡ Расчёт дома", "m:quick")]]
PRICE_HELP = ("Чтобы поменять цены, отправьте одним сообщением, например:\n"
              "/prices 1.5=180 2=200 2.6=230 3.4=260 4.2=300 5.2=340 6.4=400 8=480 10=560 монтаж=50 валюта=$\n"
              "Можно менять только часть, например: /prices 2.6=250 монтаж=70\n"
              "Цена — за один фанкоил без монтажа. Монтаж — за один фанкоил.")


def prices_of(u):
    p = dict(C.DEFAULT_PRICES)
    p.update(u.get("prices") or {})
    p["_user"] = set((u.get("prices") or {}).keys())
    return p


def prices_text(u):
    p = prices_of(u)
    rows = [f"{float(k):g} кВт — {float(v):,.0f} {p['cur']}".replace(",", " ")
            + ("" if k in p["_user"] else " (пример)") for k, v in p.items() if k[0].isdigit()]
    head = "Ваши цены:" if u.get("prices") else "Цены по умолчанию (примерные):"
    return head + "\n" + "\n".join(rows) + f"\nМонтаж — {float(p['mount']):,.0f} {p['cur']} за шт.".replace(",", " ") + "\n\n" + PRICE_HELP


def set_prices(u, text):
    p = u.setdefault("prices", {})
    bad = []
    for tok in text.split()[1:]:
        if "=" not in tok:
            bad.append(tok); continue
        k, v = tok.split("=", 1)
        k = k.strip().lower()
        if k in ("валюта", "val", "cur"):
            p["cur"] = v.strip()[:6]; continue
        try:
            val = float(v.replace(",", "."))
        except ValueError:
            bad.append(tok); continue
        if k in ("монтаж", "montaj", "mount"):
            p["mount"] = val
        else:
            try:
                kk = f"{float(k.replace(',', '.')):.1f}"
            except ValueError:
                bad.append(tok); continue
            if kk not in C.DEFAULT_PRICES:
                bad.append(tok); continue
            p[kk] = val
    p["custom"] = True
    save()
    return bad


def start_fc(chat, u):
    u["step"] = "fins"; save()
    send(chat, "Расчёт фанкоилов. Какое утепление дома?",
         [[(f"{n} (~{qc} Вт/м²)", f"s:fins:{i}")] for i, (n, qc, _) in enumerate(C.FC_LEVELS)])
MENU = [[("➕ Добавить комнату", "m:add"), ("📋 Итог", "m:sum")],
        [("↩ Удалить последнюю", "m:undo"), ("🆕 Новый объект", "m:new")]]


# ---------- вопросы ----------
def ask(chat, u):
    st, o = u["step"], u["obj"]
    r = u.get("room")
    if st == "name":
        send(chat, "Новый объект. Напишите название или адрес (например: «Юнусабад, Ахмедов»).")
    elif st == "city":
        send(chat, "Город:", chunk([(c, f"s:city:{c}") for c in C.CITIES], 3) + [[("Другой — введу температуры", "s:city:_")]])
    elif st == "temps":
        send(chat, "Напишите расчётные температуры зимой и летом через пробел, например: -15 42")
    elif st == "qA":
        send(chat, "Сторона A дома, м (например 12):")
    elif st == "qB":
        send(chat, "Сторона B дома, м (например 10):")
    elif st == "qfl":
        send(chat, "Сколько этажей?", [[(str(i), f"s:qfl:{i}") for i in range(1, 5)]])
    elif st == "qwall":
        send(chat, "Изоляция стен:", [[(n, f"s:qwall:{i}")] for i, (n, _) in enumerate(C.WALLS)])
    elif st == "qwin":
        send(chat, "Общая площадь всех окон и наружных дверей, м² (например 30):")
    elif st == "wall":
        send(chat, "Стены дома:", [[(n, f"s:wall:{i}")] for i, (n, _) in enumerate(C.WALLS)])
    elif st == "winT":
        send(chat, "Окна:", [[(n, f"s:winT:{i}")] for i, (n, _) in enumerate(C.WINS)])
    elif st == "mode":
        send(chat, "Что нужно?", [[("Отопление + охлаждение", "s:mode:hc")], [("Только отопление", "s:mode:h")]])
    elif st == "hpT":
        send(chat, "Тип теплового насоса:", [[("Воздух–вода", "s:hpT:aw"), ("Грунт–вода", "s:hpT:gw")]])
    elif st == "dhw":
        send(chat, "Сколько человек живёт (для горячей воды)? 0 — без ГВС.",
             [[(str(i), f"s:dhw:{i}") for i in range(0, 7)]])
    elif st == "rname":
        send(chat, f"Комната №{len(o['rooms']) + 1}. Выберите или напишите название:",
             chunk([(q, f"s:rname:{q}") for q in QUICK], 3))
    elif st == "size":
        send(chat, f"{r['name']}: размеры в метрах — длина ширина [высота].\nНапример: 5 4  или  5 4 3,2\n(высота по умолчанию {C.f(r['H'])} м)")
    elif st == "ext":
        send(chat, "Сколько наружных стен?", [[(str(i), f"s:ext:{i}") for i in range(5)]])
    elif st == "win":
        send(chat, "Площадь окон и наружных дверей, м² (например 2,4):", [[("Окон нет", "s:win:0")]])
    elif st == "orient":
        send(chat, "Куда выходят окна?", chunk([(n, f"s:orient:{i}") for i, (n, *_ ) in enumerate(C.OR[:8])], 4))
    elif st == "shade":
        send(chat, "Защита окон от солнца:", [[(n, f"s:shade:{i}")] for i, (n, _) in enumerate(C.SHADE)])
    elif st == "floor":
        send(chat, "Что под комнатой?", [[(n, f"s:floor:{i}")] for i, (n, _) in enumerate(C.FLOORS)])
    elif st == "roof":
        send(chat, "Что над комнатой?", [[(n, f"s:roof:{i}")] for i, (n, _) in enumerate(C.ROOFS)])


def num(text):
    return float(text.replace(",", ".").strip())


def next_step(chat, u, st, val):
    """Сохраняет ответ на шаг st и задаёт следующий вопрос. Возвращает текст ошибки или None."""
    o = u["obj"]
    r = u.get("room")
    if st == "name":
        o["name"] = val[:60]; u["step"] = "city"
    elif st == "city":
        if val == "_":
            o["city"] = "Другой"; u["step"] = "temps"
        else:
            o["city"] = val; o["tdes"], o["tsum"] = C.CITIES[val]; u["step"] = "qA" if u.get("quick") else "wall"
    elif st == "temps":
        a = val.replace(",", ".").split()
        if len(a) != 2:
            return "Нужно два числа, например: -15 42"
        o["tdes"], o["tsum"] = float(a[0]), float(a[1]); u["step"] = "qA" if u.get("quick") else "wall"
    elif st == "fins":
        u["flevel"] = int(val); u["step"] = "frooms"; save()
        send(chat, "Напишите комнаты и размеры, каждую с новой строки или через запятую с пробелом:\n"
                   "Зал 6x5\nСпальня 4x3,5\nКухня 12\n(одно число — это площадь в м²)")
        return None
    elif st == "frooms":
        rooms = C.parse_rooms(val)
        if not rooms:
            return "Не нашёл размеры. Пример: Зал 6x5, Спальня 4x3,5"
        u["step"] = "fdone"; save()
        send(chat, C.fc_rooms_report(u.get("flevel", 1), rooms, prices_of(u)), FMENU)
        return None
    elif st in ("qA", "qB", "qwin"):
        v = num(val)
        if v <= 0 and st != "qwin":
            return "Нужно число больше нуля, например 12"
        u[st] = v
        u["step"] = {"qA": "qB", "qB": "qfl"}.get(st)
        if st == "qwin":
            o["winT"] = 2
            save()
            send(chat, C.house_report(o, u["qA"], u["qB"], u["qfl"], v), QMENU)
            u["step"] = "qdone"; save()
            return None
    elif st == "qfl":
        u["qfl"] = int(num(val)); u["step"] = "qwall"
    elif st == "qwall":
        o["wall"] = int(val); u["step"] = "qwin"
    elif st in ("wall", "winT"):
        o[st] = int(val); u["step"] = "winT" if st == "wall" else "mode"
    elif st == "mode":
        o["mode"] = val; u["step"] = "hpT"
    elif st == "hpT":
        o["hpT"] = val; u["step"] = "dhw"
    elif st == "dhw":
        o["dhw"] = int(num(val)); u["step"] = "rname"
    elif st == "rname":
        u["room"] = C.new_room(val[:40]); u["step"] = "size"
    elif st == "size":
        a = [num(x) for x in val.replace("х", " ").replace("x", " ").replace("*", " ").split()]
        if len(a) < 2 or min(a) <= 0:
            return "Напишите длину и ширину через пробел, например: 5 4"
        r["L"], r["W"] = a[0], a[1]
        if len(a) > 2:
            r["H"] = a[2]
        u["step"] = "ext"
    elif st == "ext":
        r["ext"] = int(val)
        u["step"] = "win" if r["ext"] > 0 else "floor"
        if r["ext"] == 0:
            r["win"] = 0; r["orient"] = 8
    elif st == "win":
        r["win"] = num(val)
        if r["win"] <= 0:
            r["win"] = 0; r["orient"] = 8; u["step"] = "floor"
        else:
            u["step"] = "orient"
    elif st == "orient":
        r["orient"] = int(val); u["step"] = "shade" if o["mode"] == "hc" else "floor"
    elif st == "shade":
        r["shade"] = int(val); u["step"] = "floor"
    elif st == "floor":
        r["floor"] = int(val); u["step"] = "roof"
    elif st == "roof":
        r["roof"] = int(val)
        o["rooms"].append(r); u["room"] = None; u["step"] = "menu"
        save()
        send(chat, C.room_text(o, r) + f"\n\nИтого насос сейчас: {C.total(o)['hp']:g} кВт", MENU)
        return None
    save()
    ask(chat, u)
    return None


def start_quick(chat, u):
    u["obj"] = C.new_obj(); u["room"] = None; u["quick"] = True; u["step"] = "city"
    save(); ask(chat, u)


def start_obj(chat, u):
    u["obj"] = C.new_obj(); u["room"] = None; u["quick"] = False; u["step"] = "name"
    save(); ask(chat, u)


def handle_text(chat, text):
    u = users.setdefault(str(chat), {"step": None, "obj": None, "room": None})
    t = text.strip()
    if t == "/start":
        return send(chat, "Здравствуйте! Я подберу тепловой насос и фанкоилы.\n"
                          "Быстрый расчёт — 6 вопросов про дом целиком. Подробный — по каждой комнате.\n"
                          "Команды: /quick — расчёт дома, /fc — фанкоилы и стоимость, /prices — цены, /rooms — по комнатам.", START)
    if t.startswith("/prices"):
        if len(t.split()) == 1:
            return send(chat, prices_text(u))
        bad = set_prices(u, t)
        return send(chat, ("Не понял: " + " ".join(bad) + "\n\n" if bad else "Сохранено ✅\n\n") + prices_text(u), FMENU)
    if t in ("/fc", "/fankoil"):
        return start_fc(chat, u)
    if t == "/quick":
        return start_quick(chat, u)
    if t in ("/new", "/rooms"):
        return start_obj(chat, u)
    if t == "/help":
        return send(chat, "Отвечайте на вопросы кнопками или числами. Дробные числа — через запятую или точку.\n"
                          "Расчёт предварительный: мощности фанкоилов и насоса сверяйте с каталогом.")
    if u.get("obj") is None and u.get("step") not in ("frooms", "fins", "fdone"):
        return send(chat, "Выберите расчёт:", START)
    if t == "/result":
        return menu_action(chat, u, "sum")
    if t == "/undo":
        return menu_action(chat, u, "undo")
    st = u.get("step")
    if st in ("name", "temps", "rname", "size", "win", "dhw", "qA", "qB", "qwin", "qfl", "frooms"):
        try:
            err = next_step(chat, u, st, t)
        except ValueError:
            err = "Не понял число. Пример: 4,5"
        if err:
            send(chat, err)
    elif st == "menu":
        send(chat, "Выберите действие:", MENU)
    elif st == "fdone":
        send(chat, "Выберите:", FMENU)
    elif st == "qdone":
        send(chat, "Выберите:", QMENU)
    else:
        send(chat, "Нажмите одну из кнопок выше 👆")


def menu_action(chat, u, a):
    if a == "quick":
        return start_quick(chat, u)
    if a == "fc":
        return start_fc(chat, u)
    if a == "prices":
        return send(chat, prices_text(u))
    if a == "new":
        return start_obj(chat, u)
    o = u["obj"]
    if a == "add":
        u["step"] = "rname"; save(); ask(chat, u)
    elif a == "sum":
        if not o["rooms"]:
            return send(chat, "Пока нет ни одной комнаты.", MENU)
        send(chat, C.report(o), MENU)
    elif a == "undo":
        if o["rooms"]:
            r = o["rooms"].pop(); save()
            send(chat, f"Удалил: {r['name']}.", MENU)
        else:
            send(chat, "Комнат нет.", MENU)
    elif a == "new":
        start_obj(chat, u)


def handle_cb(cb):
    chat = cb["message"]["chat"]["id"]
    api("answerCallbackQuery", callback_query_id=cb["id"])
    u = users.setdefault(str(chat), {"step": None, "obj": None, "room": None})
    parts = cb.get("data", "").split(":", 2)
    if parts[0] == "m" and (u.get("obj") or parts[1] in ("quick", "new", "fc", "prices")):
        return menu_action(chat, u, parts[1])
    if parts[0] == "s" and len(parts) == 3 and u.get("step") == parts[1]:
        # убрать кнопки у отвеченного вопроса
        try:
            api("editMessageReplyMarkup", chat_id=chat, message_id=cb["message"]["message_id"])
        except Exception:
            pass
        return next_step(chat, u, parts[1], parts[2])


def main():
    if not TOKEN:
        raise SystemExit("Укажите токен: BOT_TOKEN=... (получить у @BotFather)")
    try:
        me = api("getMe")["result"]
    except Exception as e:
        if os.path.exists(TOKEN_FILE):
            os.remove(TOKEN_FILE)
        raise SystemExit(f"Токен не подошёл или нет интернета ({e}). Запустите снова и вставьте токен заново.")
    print(f"Бот @{me['username']} запущен. Не закрывайте это окно. Остановить: Ctrl+C")
    offset = 0
    while True:
        try:
            res = api("getUpdates", offset=offset, timeout=50)
            for upd in res.get("result", []):
                offset = upd["update_id"] + 1
                try:
                    if "message" in upd and "text" in upd["message"]:
                        handle_text(upd["message"]["chat"]["id"], upd["message"]["text"])
                    elif "callback_query" in upd:
                        handle_cb(upd["callback_query"])
                except Exception as e:
                    print("Ошибка обработки:", e)
        except Exception as e:
            print("Нет связи с Telegram:", e)
            time.sleep(5)


if __name__ == "__main__":
    main()
