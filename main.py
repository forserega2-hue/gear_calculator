import math
import re
from kivy.app import App
from kivy.core.clipboard import Clipboard
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.gridlayout import GridLayout
from kivy.uix.label import Label
from kivy.uix.popup import Popup
from kivy.uix.scrollview import ScrollView
from kivy.uix.spinner import Spinner
from kivy.uix.textinput import TextInput

STD_PINS = [
    1.0, 1.1, 1.2, 1.3, 1.4, 1.5, 1.6, 1.7, 1.8, 1.9, 2.0,
    2.2, 2.5, 2.8, 3.0, 3.2, 3.5, 3.8, 4.0, 4.5, 5.0, 5.5,
    6.0, 6.5, 7.0, 7.5, 8.0, 8.5, 9.0, 9.5, 10.0, 11.0, 12.0,
    13.0, 14.0, 15.0, 16.0, 18.0, 20.0, 22.0, 25.0, 28.0, 30.0
]

STD_CENTER_DIST = [
    40, 50, 63, 71, 80, 90, 100, 112, 125, 140, 160, 180, 200,
    225, 250, 280, 315, 355, 400, 450, 500, 560, 630, 710, 800, 900, 1000
]


def inv(angle_rad: float) -> float:
    return math.tan(angle_rad) - angle_rad


def solve_inv(target_inv: float) -> float:
    if target_inv <= 0:
        return 0.0
    a = (3.0 * target_inv) ** (1.0 / 3.0)
    for _ in range(30):
        f = math.tan(a) - a - target_inv
        if abs(f) < 1e-13:
            break
        df = math.tan(a) ** 2
        if abs(df) < 1e-12:
            break
        a -= f / df
    return a


def parse_angle_deg(raw_str: str) -> float:
    s = raw_str.strip()
    if not s:
        return 0.0
    sign = -1.0 if s.startswith("-") else 1.0
    s_clean = s.lstrip("+-").replace(",", ".")
    parts = re.findall(r"\d+(?:\.\d+)?", s_clean)
    if not parts or len(parts) > 3:
        raise ValueError(f"Некорректный формат угла: '{raw_str}'")
    deg = float(parts[0])
    minutes = float(parts[1]) if len(parts) >= 2 else 0.0
    seconds = float(parts[2]) if len(parts) == 3 else 0.0
    if minutes >= 60 or seconds >= 60:
        raise ValueError("Минуты и секунды должны быть меньше 60.")
    return sign * (deg + minutes / 60.0 + seconds / 3600.0)


def format_dms(deg_float: float) -> str:
    sign = "-" if deg_float < 0 else ""
    deg_abs = abs(deg_float)
    d = int(deg_abs)
    rem_min = (deg_abs - d) * 60
    m = int(rem_min)
    s = (rem_min - m) * 60
    return f"{sign}{d}°{m:02d}'{s:04.1f}\""


def get_nearest_std_pin(d_ideal: float) -> float:
    return min(STD_PINS, key=lambda p: abs(p - d_ideal))


def check_center_distance(aw: float) -> str:
    nearest = min(STD_CENTER_DIST, key=lambda a: abs(a - aw))
    diff = aw - nearest
    if abs(diff) < 0.05:
        return f"По ГОСТ 2185 ({nearest} мм)"
    return f"Нестанд. (ближ. {nearest} мм, Δ={diff:+.2f})"


def calc_w_for_zn(m: float, z: int, zn: int, alpha_rad: float, alpha_t_rad: float, x: float) -> float:
    return m * math.cos(alpha_rad) * (
        math.pi * (zn - 0.5) + z * inv(alpha_t_rad) + 2 * x * math.tan(alpha_rad)
    )


def calc_involute_aw(m: float, z1: int, z2: int, beta_deg: float, x1: float, x2: float = 0.0, alpha_deg: float = 20.0) -> float:
    alpha = math.radians(alpha_deg)
    beta = math.radians(abs(beta_deg))
    mt = m / math.cos(beta)
    a = mt * (z1 + z2) / 2.0
    if abs(x1 + x2) < 1e-9:
        return a
    alpha_t = math.atan(math.tan(alpha) / math.cos(beta))
    inv_alpha_tw = inv(alpha_t) + 2.0 * ((x1 + x2) / (z1 + z2)) * math.tan(alpha)
    if inv_alpha_tw <= 0:
        return a
    alpha_tw = solve_inv(inv_alpha_tw)
    return a * (math.cos(alpha_t) / math.cos(alpha_tw))


def calc_pin_involute(m: float, z: int, beta_deg: float, x: float, d_pin: float, alpha_deg: float = 20.0) -> dict:
    alpha = math.radians(alpha_deg)
    beta = math.radians(abs(beta_deg))
    mt = m / math.cos(beta)
    alpha_t = math.atan(math.tan(alpha) / math.cos(beta))
    d = mt * z
    db = d * math.cos(alpha_t)
    da = d + 2 * m * (1.0 + x)
    df = d - 2 * m * (1.25 - x)

    inv_alpha_d = (
        inv(alpha_t)
        + d_pin / (m * z * math.cos(alpha))
        - math.pi / (2 * z)
        + (2 * x * math.tan(alpha)) / z
    )
    if inv_alpha_d <= 0:
        return {"M": 0.0, "status": "Ролик слишком мал!"}

    alpha_d = solve_inv(inv_alpha_d)
    d_center = db / math.cos(alpha_d)

    if z % 2 == 0:
        M = d_center + d_pin
    else:
        if abs(beta_deg) < 1e-6:
            M = d_center * math.cos(math.pi / (2 * z)) + d_pin
        else:
            beta_d = math.atan(math.cos(alpha_t) * math.tan(beta) / math.cos(alpha_d))
            lam = 0.0
            for _ in range(30):
                f = math.sin(math.pi / z + lam) * (math.tan(beta_d) ** 2) - lam
                if abs(f) < 1e-13:
                    break
                df_l = math.cos(math.pi / z + lam) * (math.tan(beta_d) ** 2) - 1.0
                if abs(df_l) < 1e-12:
                    break
                lam -= f / df_l
            term = math.sqrt(lam**2 + (2 * math.tan(beta_d) * math.cos((math.pi / z + lam) / 2)) ** 2)
            M = d_center * (term / (2 * math.tan(beta_d))) + d_pin

    r_bottom = (d_center - d_pin) / 2.0
    r_top = (d_center + d_pin) / 2.0

    if r_bottom <= df / 2.0 + 0.05:
        return {"M": M, "status": "Провал на дно впадины!"}
    elif r_top <= da / 2.0 + 0.05:
        return {"M": M, "status": "Не выступает за da!"}
    return {"M": M, "status": "Норма (контакт по профилю)"}


def calc_involute_gear(m: float, z: int, beta_deg: float = 0.0, x: float = 0.0, alpha_deg: float = 20.0) -> dict:
    alpha = math.radians(alpha_deg)
    beta = math.radians(abs(beta_deg))
    mt = m / math.cos(beta)
    alpha_t = math.atan(math.tan(alpha) / math.cos(beta))
    d = mt * z
    db = d * math.cos(alpha_t)
    da = d + 2 * m * (1.0 + x)
    df = d - 2 * m * (1.25 - x)

    zv = z / (math.cos(beta) ** 3)
    beta_b = math.atan(math.tan(beta) * math.cos(alpha_t))
    zn_calc = ((zv * math.tan(alpha) - z * inv(alpha_t) - 2 * x * math.tan(alpha)) / math.pi + 0.5)
    zn_opt = max(2, round(zn_calc))

    zn_variants = sorted({zn for zn in range(zn_opt - 1, zn_opt + 3) if 1 <= zn < z})
    w_max_limit = math.sqrt(max(0.0, da**2 - db**2)) / math.cos(beta_b)
    d_l = max(db, df + 0.4 * m)
    w_min_limit = math.sqrt(max(0.0, d_l**2 - db**2)) / math.cos(beta_b)

    w_list = []
    for zn in zn_variants:
        w_val = calc_w_for_zn(m, z, zn, alpha, alpha_t, x)
        if w_val >= w_max_limit:
            note = "Выход за da!"
        elif w_val <= w_min_limit:
            note = "Касание у впадины!"
        elif zn == zn_opt:
            note = "Оптимальное (ГОСТ)"
        else:
            note = "Допустимо"
        w_list.append({"zn": zn, "W": w_val, "note": note})

    return {
        "mt": mt, "d": d, "db": db, "da": da, "df": df,
        "w_list": w_list, "d_pin_rec": get_nearest_std_pin(1.728 * m),
    }


def get_novikov_contour(m: float, standard: str) -> dict:
    if standard == "novikov_15023":
        if m <= 3.15:
            rho_a, rho_f, s_star, pin_k = 1.147, 1.307, 1.53215, 1.78
        elif m <= 6.3:
            rho_a, rho_f, s_star, pin_k = 1.150, 1.290, 1.53532, 1.76
        elif m <= 10.0:
            rho_a, rho_f, s_star, pin_k = 1.150, 1.270, 1.53945, 1.75
        else:
            rho_a, rho_f, s_star, pin_k = 1.150, 1.250, 1.54061, 1.74
        return {
            "name": "ГОСТ 15023-76 (ДЛЗ-1.0)",
            "ha_star": 0.90, "hf_star": 1.05, "alpha_deg": 27.0,
            "rho_a_star": rho_a, "rho_f_star": rho_f, "s_star": s_star, "pin_k": pin_k,
        }
    else:
        rho_f = 1.76 if m <= 4.5 else (1.66 if m <= 9.0 else 1.56)
        return {
            "name": "ГОСТ 30224-96 (ДЛЗ-0.7)",
            "ha_star": 0.875, "hf_star": 1.00, "alpha_deg": 22.0,
            "rho_a_star": 1.38, "rho_f_star": rho_f, "s_star": 1.46797, "pin_k": 1.85,
        }


def calc_pin_novikov(m: float, z: int, beta_deg: float, d_pin: float, contour: dict) -> dict:
    beta = math.radians(abs(beta_deg))
    mt = m / math.cos(beta)
    d = mt * z
    da = d + 2 * m * contour["ha_star"]
    df = d - 2 * m * contour["hf_star"]

    alpha_k = math.radians(contour["alpha_deg"])
    rho_f = m * contour["rho_f_star"]
    r_pin = d_pin / 2.0

    en = m * (math.pi - contour["s_star"])
    xc = en / 2.0 - rho_f * math.cos(alpha_k)
    yc = rho_f * math.sin(alpha_k)

    if r_pin >= rho_f:
        return {"M": 0.0, "status": "Шарик больше радиуса впадины!"}
    dist_centers = rho_f - r_pin
    if dist_centers <= abs(xc):
        return {"M": 0.0, "status": "Шарик заклинивает впадину!"}

    y_pin = yc - math.sqrt(dist_centers**2 - xc**2)
    d_center = d + 2 * y_pin
    M = (d_center + d_pin) if z % 2 == 0 else (d_center * math.cos(math.pi / (2 * z)) + d_pin)

    r_bottom = (d_center - d_pin) / 2.0
    r_top = (d_center + d_pin) / 2.0
    if r_bottom <= df / 2.0 + 0.05:
        return {"M": M, "status": "Провал на дно впадины!"}
    elif r_top <= da / 2.0 + 0.05:
        return {"M": M, "status": "Не выступает за da!"}
    return {"M": M, "status": "Норма (контакт по дуге)"}


def calc_novikov_gear(m: float, z: int, beta_deg: float, b_width: float, standard: str) -> dict:
    beta = math.radians(abs(beta_deg))
    contour = get_novikov_contour(m, standard)
    mt = m / math.cos(beta)
    d = mt * z
    da = d + 2 * m * contour["ha_star"]
    df = d - 2 * m * contour["hf_star"]

    rho_a = m * contour["rho_a_star"]
    rho_f = m * contour["rho_f_star"]
    sn = m * contour["s_star"]

    zv = z / (math.cos(beta) ** 3)
    psi = sn / (m * zv)
    s_chord = m * zv * math.sin(psi)
    ha_chord = m * contour["ha_star"] + (m * zv / 2) * (1 - math.cos(psi))

    eps_beta = (b_width * math.sin(beta)) / (math.pi * m)
    b_min = (1.15 * math.pi * m) / math.sin(beta)

    return {
        "contour": contour, "mt": mt, "d": d, "da": da, "df": df,
        "rho_a": rho_a, "rho_f": rho_f, "s_chord": s_chord, "ha_chord": ha_chord,
        "eps_beta": eps_beta, "b_min": b_min,
        "d_pin_rec": get_nearest_std_pin(contour["pin_k"] * m),
    }


class GearAndroidApp(App):
    def build(self):
        self.title = "Расчет зубчатых передач"
        self.last_report = ""
        self.saved_x = "0.0"
        self.saved_b = "120"
        self.prev_mode = "involute"

        root = BoxLayout(orientation="vertical", padding=dp(10), spacing=dp(8))

        self.spinner_type = Spinner(
            text="Эвольвентное (ГОСТ 16532-70)",
            values=(
                "Эвольвентное (ГОСТ 16532-70)",
                "Новикова ДЛЗ-1.0 (ГОСТ 15023)",
                "Новикова ДЛЗ-0.7 (ГОСТ 30224)",
            ),
            size_hint_y=None,
            height=dp(44),
        )
        self.spinner_type.bind(text=self.on_type_change)
        root.add_widget(self.spinner_type)

        grid = GridLayout(cols=2, spacing=dp(6), size_hint_y=None, height=dp(240))

        grid.add_widget(Label(text="Модуль m:"))
        self.in_m = TextInput(text="6.0", multiline=False, input_filter="float")
        grid.add_widget(self.in_m)

        self.lbl_extra = Label(text="Смещение x:")
        grid.add_widget(self.lbl_extra)
        self.in_extra = TextInput(text="0.0", multiline=False)
        grid.add_widget(self.in_extra)

        grid.add_widget(Label(text="Зубьев z1:"))
        self.in_z1 = TextInput(text="28", multiline=False, input_filter="int")
        grid.add_widget(self.in_z1)

        grid.add_widget(Label(text="Пара z2:"))
        self.in_z2 = TextInput(text="88", multiline=False, input_filter="int")
        grid.add_widget(self.in_z2)

        grid.add_widget(Label(text="Угол β (г м с):"))
        self.in_beta = TextInput(text="8 6 34", multiline=False)
        grid.add_widget(self.in_beta)

        self.lbl_pin = Label(text="Ø ролика:")
        grid.add_widget(self.lbl_pin)
        self.in_pin = TextInput(text="10.0", multiline=False, input_filter="float")
        grid.add_widget(self.in_pin)

        root.add_widget(grid)

        btns = BoxLayout(size_hint_y=None, height=dp(44), spacing=dp(8))
        btn_calc = Button(text="Рассчитать", background_color=(0.15, 0.55, 0.25, 1))
        btn_calc.bind(on_press=self.on_calculate)
        btn_copy = Button(text="Копировать", size_hint_x=0.45)
        btn_copy.bind(on_press=self.on_copy)
        btns.add_widget(btn_calc)
        btns.add_widget(btn_copy)
        root.add_widget(btns)

        scroll = ScrollView()
        self.lbl_out = Label(
            text="",
            size_hint_y=None,
            halign="left",
            valign="top",
            font_size="14sp",
            padding=(dp(4), dp(4)),
        )
        self.lbl_out.bind(
            width=lambda *x: self.lbl_out.setter("text_size")(self.lbl_out, (self.lbl_out.width, None)),
            texture_size=lambda *x: self.lbl_out.setter("height")(self.lbl_out, self.lbl_out.texture_size[1]),
        )
        scroll.add_widget(self.lbl_out)
        root.add_widget(scroll)

        self.on_calculate(None)
        return root

    def show_alert(self, title: str, msg: str):
        Popup(
            title=title,
            content=Label(text=msg, halign="center"),
            size_hint=(0.85, 0.35),
        ).open()

    def on_type_change(self, spinner, text):
        is_inv = "Эвольвентное" in text
        mode = "involute" if is_inv else "novikov"
        if mode != self.prev_mode:
            val = self.in_extra.text.strip()
            if self.prev_mode == "involute":
                self.saved_x = val if val else "0.0"
            else:
                self.saved_b = val if val else "120"
        if is_inv:
            self.lbl_extra.text = "Смещение x:"
            self.lbl_pin.text = "Ø ролика:"
            self.in_extra.text = self.saved_x
        else:
            self.lbl_extra.text = "Ширина b:"
            self.lbl_pin.text = "Ø шарика:"
            self.in_extra.text = self.saved_b
        self.prev_mode = mode
        self.on_calculate(None)

    def on_calculate(self, _):
        try:
            m = float(self.in_m.text.strip().replace(",", "."))
            z1 = int(self.in_z1.text.strip())
            z2_s = self.in_z2.text.strip()
            z2 = int(z2_s) if z2_s else 0
            beta_deg = parse_angle_deg(self.in_beta.text)
            extra_s = self.in_extra.text.strip()
            extra = float(extra_s.replace(",", ".")) if extra_s else 0.0
            pin_s = self.in_pin.text.strip()
            d_pin = float(pin_s.replace(",", ".")) if pin_s else 0.0

            if m <= 0 or z1 < 5:
                self.show_alert("Ошибка", "Модуль > 0, число зубьев z1 >= 5.")
                return
            if 0 < z2 < 5:
                self.show_alert("Ошибка", "z2 должно быть >= 5 или пустым.")
                return
            if abs(beta_deg) >= 85:
                self.show_alert("Ошибка", "Угол β должен быть < 85°.")
                return

            sel = self.spinner_type.text
            if "Эвольвентное" in sel:
                res = calc_involute_gear(m, z1, beta_deg, extra)
                aw_txt = (
                    f"{calc_involute_aw(m, z1, z2, beta_deg, extra):.2f} мм ({check_center_distance(calc_involute_aw(m, z1, z2, beta_deg, extra))})"
                    if z2 >= 5 else "Не задано z2"
                )
                norm_lines = [f"  zn={i['zn']}: W={i['W']:.3f} мм ({i['note']})" for i in res["w_list"]]
                rec_p = res["d_pin_rec"]
                rec_r = calc_pin_involute(m, z1, beta_deg, extra, rec_p)
                fact_r = calc_pin_involute(m, z1, beta_deg, extra, d_pin) if d_pin > 0 else None
                fact_txt = (
                    f"Факт. ролик Ø{d_pin:.2f}: M={fact_r['M']:.3f} мм\n  ({fact_r['status']})"
                    if fact_r else "Факт. ролик: не задан"
                )
                report = (
                    f"Эвольвентное (m={m}, z1={z1}, z2={z2}, β={format_dms(beta_deg)}, x1={extra})\n"
                    f"d1 = {res['d']:.3f} мм | da1 = {res['da']:.3f} мм\n"
                    f"df1 = {res['df']:.3f} мм | db1 = {res['db']:.3f} мм\n"
                    f"Межосевое aw: {aw_txt}\n\n"
                    f"Общая нормаль W:\n" + "\n".join(norm_lines) + "\n\n"
                    f"Реком. ролик Ø{rec_p:.2f}: M={rec_r['M']:.3f} мм\n  ({rec_r['status']})\n"
                    f"{fact_txt}"
                )
            else:
                if abs(beta_deg) < 1.0:
                    self.show_alert("Внимание", "Для передач Новикова нужен угол β > 1°.")
                    return
                if extra <= 0:
                    self.show_alert("Ошибка", "Ширина венца b должна быть > 0.")
                    return
                std = "novikov_15023" if "15023" in sel else "novikov_30224"
                res = calc_novikov_gear(m, z1, beta_deg, extra, std)
                aw = res["mt"] * (z1 + z2) / 2.0
                aw_txt = f"{aw:.2f} мм ({check_center_distance(aw)})" if z2 >= 5 else "Не задано z2"
                rec_p = res["d_pin_rec"]
                rec_r = calc_pin_novikov(m, z1, beta_deg, rec_p, res["contour"])
                fact_r = calc_pin_novikov(m, z1, beta_deg, d_pin, res["contour"]) if d_pin > 0 else None
                fact_txt = (
                    f"Факт. шарик Ø{d_pin:.2f}: M={fact_r['M']:.3f} мм\n  ({fact_r['status']})"
                    if fact_r else "Факт. шарик: не задан"
                )
                eps_note = "Норма" if res["eps_beta"] >= 1.15 else f"Мин. b={res['b_min']:.0f} мм"
                report = (
                    f"{res['contour']['name']}\n(m={m}, z1={z1}, z2={z2}, β={format_dms(beta_deg)}, b={extra})\n"
                    f"d1 = {res['d']:.3f} мм | da1 = {res['da']:.3f} мм | df1 = {res['df']:.3f} мм\n"
                    f"Радиусы дуг: ρa={res['rho_a']:.3f}, ρf={res['rho_f']:.3f} мм\n"
                    f"Хорда s̄={res['s_chord']:.3f} мм | Высота h̄a={res['ha_chord']:.3f} мм\n"
                    f"Перекрытие εβ: {res['eps_beta']:.3f} ({eps_note})\n"
                    f"Межосевое aw: {aw_txt}\n\n"
                    f"Реком. шарик Ø{rec_p:.2f}: M={rec_r['M']:.3f} мм\n  ({rec_r['status']})\n"
                    f"{fact_txt}"
                )

            self.last_report = report
            self.lbl_out.text = report
        except ValueError as e:
            self.show_alert("Ошибка ввода", str(e))

    def on_copy(self, _):
        if self.last_report:
            Clipboard.copy(self.last_report)
            self.show_alert("Готово", "Расчет скопирован в буфер обмена.")


if __name__ == "__main__":
    GearAndroidApp().run()

