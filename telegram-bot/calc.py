"""Расчёт теплопотерь, теплопритоков, фанкоилов и теплового насоса.
Тот же расчёт, что в приложении (index.html)."""

CITIES = {"Ташкент": (-12, 40), "Самарканд": (-13, 38), "Бухара": (-12, 42), "Фергана": (-13, 39),
          "Андижан": (-14, 39), "Наманган": (-13, 39), "Джизак": (-13, 41), "Карши": (-10, 42),
          "Термез": (-6, 45), "Нукус": (-20, 41), "Ургенч": (-17, 41), "Навои": (-12, 41), "Гулистан": (-13, 41)}
WALLS = [("Кирпич 38 см без утепления", 1.5), ("Кирпич 51 см без утепления", 1.2), ("Газоблок 30 см", 0.55),
         ("Кирпич/блок + 5 см утеплителя", 0.5), ("Кирпич/блок + 10 см утеплителя", 0.3),
         ("Сэндвич-панель 10 см", 0.4), ("Саман / старый дом", 1.3), ("Бетонная панель без утепления", 2.0)]
WINS = [("Одинарное стекло", 5.0), ("Двойная деревянная рама", 2.8), ("Однокамерный стеклопакет", 2.7),
        ("Двухкамерный стеклопакет", 1.8), ("Энергосберегающий стеклопакет", 1.2)]
FLOORS = [("Отапливаемое снизу", 0), ("Грунт, без утепления", 0.4), ("Грунт, утеплён", 0.2),
          ("Холодный подвал", 0.5)]
ROOFS = [("Отапливаемое сверху", 0), ("Холодный чердак, без утепления", 1.2), ("Чердак/кровля утеплены", 0.3),
         ("Плоская кровля без утепления", 1.5)]
# название, надбавка зимой, солнце летом Вт/м² окна
OR = [("С", 1.1, 60), ("СВ", 1.1, 150), ("В", 1.1, 250), ("ЮВ", 1.05, 250), ("Ю", 1, 200), ("ЮЗ", 1, 300),
      ("З", 1.05, 350), ("СЗ", 1.1, 200), ("нет окон", 1, 0)]
SHADE = [("Нет защиты", 1), ("Шторы / жалюзи", 0.65), ("Ролеты, козырёк, тень", 0.35)]
WATER = [("45/40 °C", 1.0), ("50/45 °C", 1.2), ("35/30 °C", 0.6)]
FC = [1.5, 2.0, 2.6, 3.4, 4.2, 5.2, 6.4, 8.0, 10.0]
HP = [4, 6, 8, 9, 10, 12, 14, 16, 18, 20, 22, 25, 30, 35, 40, 45, 50, 60]


def new_obj(name="Объект"):
    return dict(name=name, city="Ташкент", tdes=-12, tsum=40, tin=21, tins=24, wall=0, winT=2, vent=0.5,
                water=0, mode="hc", hpT="aw", dhw=4, rooms=[])


def new_room(name="Комната"):
    return dict(name=name, L=4, W=4, H=2.8, ext=1, win=2, orient=4, shade=1, floor=1, roof=2, ppl=2)


def room(o, r):
    L, W, H, ext = float(r["L"]), float(r["W"]), float(r["H"]), int(r["ext"])
    A, V = L * W, L * W * H
    length = [0, max(L, W), L + W, 2 * max(L, W) + min(L, W), 2 * (L + W)][ext]
    win = min(float(r["win"]), length * H)
    wall = max(0.0, length * H - win)
    Uw, Uo = WALLS[o["wall"]][1], WINS[o["winT"]][1]
    Uf, Ur, ori = FLOORS[r["floor"]][1], ROOFS[r["roof"]][1], OR[r["orient"]]
    dT, dS = o["tin"] - o["tdes"], o["tsum"] - o["tins"]
    add = (ori[1] if ext > 0 else 1) + (0.05 if ext >= 2 else 0)
    heat = (Uw * wall + Uo * win) * dT * add + Uf * A * dT + Ur * A * dT + 0.34 * o["vent"] * V * dT
    if o["mode"] == "h":
        cool = 0.0
    else:
        cool = (win * ori[2] * SHADE[r["shade"]][1] + Uw * wall * (dS + 5) + Uo * win * dS
                + Ur * A * (dS + 15) + r["ppl"] * 120 + A * 10 + 0.34 * o["vent"] * V * dS * 1.3)
    hf = WATER[o["water"]][1]
    need = max(cool, heat / hf) / 1000
    units = 1
    while need / units > FC[-1]:
        units += 1
    fc = next((c for c in FC if c >= need / units - 1e-9), None)
    return dict(A=A, heat=max(0, heat) / 1000, cool=max(0, cool) / 1000, fc=fc, units=units)


def total(o):
    rs = [room(o, r) for r in o["rooms"]]
    H = sum(x["heat"] for x in rs)
    C = sum(x["cool"] for x in rs) * 0.85
    A = sum(x["A"] for x in rs)
    dhw = o["dhw"] * 0.25
    t = o["tdes"]
    if o["hpT"] == "gw":
        der = 1
    else:
        der = 0.9 if t >= -7 else 0.75 if t >= -12 else 0.68 if t >= -15 else 0.6 if t >= -20 else 0.5
    need = max((H + dhw) / der, C / 0.9)
    hp = next((x for x in HP if x >= need), -(-need // 1))
    return dict(rs=rs, H=H, C=C, A=A, dhw=dhw, der=der, need=need, hp=hp)


def f(x, d=1):
    return f"{x:,.{d}f}".replace(",", " ").replace(".", ",")


def fc_name(x):
    if x["fc"] is None:
        return "—"
    return (f"{x['units']} × " if x["units"] > 1 else "") + f(x["fc"]) + " кВт"


def room_text(o, r):
    x = room(o, r)
    s = f"🏠 {r['name']}, {f(x['A'])} м²\nТеплопотери: {f(x['heat'], 2)} кВт ({f(x['heat'] * 1000 / (x['A'] or 1), 0)} Вт/м²)"
    if o["mode"] == "hc":
        s += f"\nТеплоприток: {f(x['cool'], 2)} кВт ({f(x['cool'] * 1000 / (x['A'] or 1), 0)} Вт/м²)"
    return s + f"\nФанкоил: {fc_name(x)}"


def report(o):
    R = total(o)
    L = [f"Объект: {o['name']}", f"Город: {o['city']}, зима {o['tdes']} °C, лето {o['tsum']} °C",
         f"Стены: {WALLS[o['wall']][0]}; окна: {WINS[o['winT']][0]}", f"Площадь: {f(R['A'])} м²", "",
         "Комнаты (тепло / холод / фанкоил):"]
    for r, x in zip(o["rooms"], R["rs"]):
        cool = "—" if o["mode"] == "h" else f(x["cool"], 2) + " кВт"
        L.append(f"• {r['name']}, {f(x['A'])} м²: {f(x['heat'], 2)} кВт / {cool} / фанкоил {fc_name(x)}")
    L += ["", f"Теплопотери дома: {f(R['H'])} кВт", f"ГВС: {f(R['dhw'])} кВт"]
    if o["mode"] == "hc":
        L.append(f"Холод: {f(R['C'])} кВт")
    kind = "грунт–вода" if o["hpT"] == "gw" else "воздух–вода"
    L.append(f"ТЕПЛОВОЙ НАСОС: {R['hp']:g} кВт ({kind}{', реверсивный' if o['mode'] == 'hc' else ''})")
    if o["hpT"] == "aw" and o["tdes"] <= -15:
        L.append("⚠ Сильный мороз: нужен низкотемпературный насос (EVI) или резервный ТЭН.")
    L += ["", "Расчёт предварительный, мощности сверить с каталогом производителя."]
    return "\n".join(L)


# ---------- Быстрый расчёт: дом целиком ----------
FLOOR_H = 3.0          # высота этажа с перекрытием, м
FC_AREA = 25           # примерно 1 фанкоил на 25 м²


def house(o, A, B, floors, win):
    """Дом целиком: стороны A и B (м), этажей, площадь всех окон (м²)."""
    S1 = A * B                     # площадь этажа
    S = S1 * floors                # общая площадь
    H = FLOOR_H * floors
    V = S1 * (FLOOR_H - 0.2) * floors
    win = min(win, 2 * (A + B) * H)
    wall = max(0.0, 2 * (A + B) * H - win)
    Uw, Uo = WALLS[o["wall"]][1], WINS[o["winT"]][1]
    Ur = 0.3 if Uw <= 0.6 else 1.2          # кровля: утеплена, если утеплены стены
    Uf = 0.2 if Uw <= 0.6 else 0.4          # пол на грунте
    dT, dS = o["tin"] - o["tdes"], o["tsum"] - o["tins"]
    heat = (Uw * wall + Uo * win) * dT * 1.07 + (Uf + Ur) * S1 * dT + 0.34 * o["vent"] * V * dT
    cool = 0.0
    if o["mode"] == "hc":
        cool = (win * 200 * 0.65 + Uw * wall * (dS + 5) + Uo * win * dS + Ur * S1 * (dS + 15)
                + o["dhw"] * 120 + S * 10 + 0.34 * o["vent"] * V * dS * 1.3)
    heat, cool = heat / 1000, cool / 1000
    dhw = o["dhw"] * 0.25
    t = o["tdes"]
    der = 1 if o["hpT"] == "gw" else 0.9 if t >= -7 else 0.75 if t >= -12 else 0.68 if t >= -15 else 0.6 if t >= -20 else 0.5
    need = max((heat + dhw) / der, cool / 0.9)
    hp = next((x for x in HP if x >= need), -(-need // 1))
    # фанкоилы: примерно один на 25 м², одинаковые
    hf = WATER[o["water"]][1]
    per = max(cool, heat / hf)
    n = max(1, round(S / FC_AREA))
    while per / n > FC[-1]:
        n += 1
    fc = next(c for c in FC if c >= per / n - 1e-9)
    return dict(S=S, heat=heat, cool=cool, dhw=dhw, der=der, need=need, hp=hp, n=n, fc=fc)


def house_report(o, A, B, floors, win):
    R = house(o, A, B, floors, win)
    kind = "грунт–вода" if o["hpT"] == "gw" else "воздух–вода"
    L = [f"Город: {o['city']} (зима {o['tdes']:g} °C, лето {o['tsum']:g} °C)",
         f"Дом {f(A)} × {f(B)} м, этажей: {floors}, общая площадь {f(R['S'])} м²",
         f"Стены: {WALLS[o['wall']][0]}",
         f"Окна: {f(win)} м², {WINS[o['winT']][0]}", "",
         f"Теплопотери: {f(R['heat'])} кВт ({f(R['heat'] * 1000 / R['S'], 0)} Вт/м²)"]
    if o["mode"] == "hc":
        L.append(f"Теплоприток летом: {f(R['cool'])} кВт ({f(R['cool'] * 1000 / R['S'], 0)} Вт/м²)")
    L += [f"Горячая вода: {f(R['dhw'])} кВт", "",
          f"🔥 ТЕПЛОВОЙ НАСОС: {R['hp']:g} кВт ({kind}{', реверсивный' if o['mode'] == 'hc' else ''})",
          f"🌀 ФАНКОИЛЫ: {R['n']} шт. × {f(R['fc'])} кВт (≈ 1 на {FC_AREA} м²)"]
    if o["hpT"] == "aw" and o["tdes"] <= -15:
        L.append("⚠ Сильный мороз: нужен низкотемпературный насос (EVI) или резервный ТЭН.")
    L += ["", "Быстрый расчёт для оценки. Точный подбор фанкоилов — по комнатам (/rooms)."]
    return "\n".join(L)


# ---------- Фанкоилы по комнатам: мощность, количество, стоимость ----------
import re

# уровень утепления: (название, холод Вт/м², тепло Вт/м²)  — при высоте потолка до 3 м
FC_LEVELS = [("Хорошее утепление", 80, 60), ("Среднее", 100, 85), ("Плохое / без утепления", 130, 120)]
# Примерные цены за фанкоил с монтажом не включённым. Замените своими командой /prices
DEFAULT_PRICES = {"cur": "$", "mount": 50,
                  "1.5": 180, "2.0": 200, "2.6": 230, "3.4": 260, "4.2": 300,
                  "5.2": 340, "6.4": 400, "8.0": 480, "10.0": 560}


def parse_rooms(text):
    """'Зал 6x5, спальня 4x3.5, 20' -> [(имя, площадь)]"""
    out = []
    for i, part in enumerate(re.split(r"[;\n]+|,\s+", text)):
        part = part.strip()
        if not part:
            continue
        nums = [float(x.replace(",", ".")) for x in re.findall(r"\d+(?:[.,]\d+)?", part)]
        name = re.sub(r"[\d.,xхX×*\s]+$", "", part).strip(" :-") or f"Комната {len(out) + 1}"
        if len(nums) >= 2:
            area = nums[-2] * nums[-1]
        elif len(nums) == 1:
            area = nums[0]
        else:
            continue
        if area > 0:
            out.append((name[:30], area))
    return out


def fc_pick(kw):
    units = 1
    while kw / units > FC[-1]:
        units += 1
    return units, next(c for c in FC if c >= kw / units - 1e-9)


def fc_rooms_report(level, rooms, prices):
    name, qc, qh = FC_LEVELS[level]
    cur = prices.get("cur", "$")
    L = [f"🌀 Фанкоилы — {name.lower()} ({qc} Вт/м² холод, {qh} Вт/м² тепло)", ""]
    count, total_area, sum_kw = {}, 0, 0
    for nm, a in rooms:
        kw = max(a * qc, a * qh) / 1000
        n, size = fc_pick(kw)
        count[size] = count.get(size, 0) + n
        total_area += a; sum_kw += kw
        L.append(f"• {nm}, {f(a)} м² → {f(kw, 2)} кВт → {(str(n) + ' × ') if n > 1 else ''}{f(size)} кВт")
    L += ["", "Итого:"]
    m = lambda x: f"{x:,.0f}".replace(",", " ") + f" {cur}"
    equip, pcs = 0, 0
    for size in sorted(count):
        n = count[size]
        price = float(prices.get(f"{size:.1f}", 0))
        mark = "" if "_user" not in prices or f"{size:.1f}" in prices["_user"] else " (пример)"
        if mark and prices.get("cur") != DEFAULT_PRICES["cur"]:
            price, mark = 0, " (цена не задана!)"
        equip += n * price; pcs += n
        L.append(f"  {f(size)} кВт × {n} шт. × {m(price)}{mark} = {m(n * price)}")
    mp = float(prices.get("mount", 0))
    if "_user" in prices and "mount" not in prices["_user"] and prices.get("cur") != DEFAULT_PRICES["cur"]:
        mp = 0
    mount = pcs * mp
    L += [f"Фанкоилов: {pcs} шт., площадь {f(total_area)} м², нагрузка {f(sum_kw)} кВт",
          f"Оборудование: {m(equip)}",
          f"Монтаж: {pcs} × {m(mp)} = {m(mount)}",
          f"💰 ВСЕГО: {m(equip + mount)}", "",
          "Цены — ваши из /prices. «(пример)» — цена не задана, стоит примерная." if prices.get("custom") else "⚠ Цены примерные. Задайте свои: /prices"]
    return "\n".join(L)
