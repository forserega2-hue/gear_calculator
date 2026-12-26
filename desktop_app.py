import math
import re
import tkinter as tk
from tkinter import messagebox, ttk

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


def check_center_distance(aw: float) -> tuple[str, str]:
    nearest = min(STD_CENTER_DIST, key=lambda a: abs(a - aw))
    diff = aw - nearest
    if abs(diff) < 0.05:
        return (f"ГОСТ ({nearest})", f"По ГОСТ 2185 ({nearest} мм)")
    return (f"нест. {nearest}", f"Нестанд. (ближ. {nearest} мм, Δ={diff:+.2f})")


# =====================================================================
# 1. РАСЧЕТ ЭВОЛЬВЕНТНОГО ЗАЦЕПЛЕНИЯ, НОРМАЛИ И РОЛИКОВ (ГОСТ 16532-70)
# =====================================================================
def calc_w_for_zn(
    m: float, z: int, zn: int, alpha_rad: float, alpha_t_rad: float, x: float
) -> float:
    return (
        m
        * math.cos(alpha_rad)
        * (
            math.pi * (zn - 0.5)
            + z * inv(alpha_t_rad)
            + 2 * x * math.tan(alpha_rad)
        )
    )


def calc_involute_aw(
    m: float, z1: int, z2: int, beta_deg: float, x1: float, x2: float = 0.0, alpha_deg: float = 20.0
) -> float:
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


def calc_pin_involute(
    m: float, z: int, beta_deg: float, x: float, d_pin: float, alpha_deg: float = 20.0
) -> dict:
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
        return {"M": 0.0, "short": "Мал Ø", "status": "Ролик слишком мал!"}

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
            term = math.sqrt(
                lam**2 + (2 * math.tan(beta_d) * math.cos((math.pi / z + lam) / 2)) ** 2
            )
            M = d_center * (term / (2 * math.tan(beta_d))) + d_pin

    r_bottom = (d_center - d_pin) / 2.0
    r_top = (d_center + d_pin) / 2.0

    if r_bottom <= df / 2.0 + 0.05:
        return {"M": M, "short": "Провал!", "status": "Провал на дно впадины!"}
    elif r_top <= da / 2.0 + 0.05:
        return {"M": M, "short": "Ниже da!", "status": "Не выступает за da!"}
    return {"M": M, "short": "Норма", "status": "Норма (контакт по профилю)"}


def calc_involute_gear(
    m: float, z: int, beta_deg: float = 0.0, x: float = 0.0, alpha_deg: float = 20.0
) -> dict:
    alpha = math.radians(alpha_deg)
    beta = math.radians(abs(beta_deg))

    mt = m / math.cos(beta)
    alpha_t = math.atan(math.tan(alpha) / math.cos(beta))

    d = mt * z
    db = d * math.cos(alpha_t)
    da = d + 2 * m * (1.0 + x)
    df = d - 2 * m * (1.25 - x)

    # Оптимальное число зубьев в общей нормали (ГОСТ 16532-70)
    zv = z / (math.cos(beta) ** 3)
    beta_b = math.atan(math.tan(beta) * math.cos(alpha_t))
    zn_calc = (
        (zv * math.tan(alpha) - z * inv(alpha_t) - 2 * x * math.tan(alpha)) / math.pi
        + 0.5
    )
    zn_opt = max(2, round(zn_calc))

    # Варианты по соседним зубьям (zn-1, zn, zn+1, zn+2)
    zn_variants = sorted(
        {zn for zn in range(zn_opt - 1, zn_opt + 3) if 1 <= zn < z}
    )

    # Верхний и нижний пределы длины общей нормали W
    w_max_limit = math.sqrt(max(0.0, da**2 - db**2)) / math.cos(beta_b)
    d_l = max(db, df + 0.4 * m)
    w_min_limit = math.sqrt(max(0.0, d_l**2 - db**2)) / math.cos(beta_b)

    w_list = []
    for zn in zn_variants:
        w_val = calc_w_for_zn(m, z, zn, alpha, alpha_t, x)
        if w_val >= w_min_limit:
            bound_status = "over_da"
        elif w_val <= w_min_limit:
            bound_status = "under_db"
        else:
            bound_status = "ok"

        w_list.append(
            {
                "zn": zn,
                "W": w_val,
                "is_opt": zn == zn_opt,
                "bound_status": bound_status,
            }
        )

    d_pin_rec = get_nearest_std_pin(1.728 * m)

    return {
        "mt": mt,
        "d": d,
        "db": db,
        "da": da,
        "df": df,
        "zn_opt": zn_opt,
        "w_list": w_list,
        "d_pin_rec": d_pin_rec,
    }


# =====================================================================
# 2. РАСЧЕТ ПЕРЕДАЧИ НОВИКОВА И РОЛИКОВ (ГОСТ 15023-76 и ГОСТ 30224-96)
# =====================================================================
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
            "ha_star": 0.90,
            "hf_star": 1.05,
            "alpha_deg": 27.0,
            "rho_a_star": rho_a,
            "rho_f_star": rho_f,
            "s_star": s_star,
            "pin_k": pin_k,
        }
    else:
        if m <= 4.5:
            rho_f = 1.76
        elif m <= 9.0:
            rho_f = 1.66
        else:
            rho_f = 1.56
        return {
            "name": "ГОСТ 30224-96 (ДЛЗ-0.7)",
            "ha_star": 0.875,
            "hf_star": 1.00,
            "alpha_deg": 22.0,
            "rho_a_star": 1.38,
            "rho_f_star": rho_f,
            "s_star": 1.46797,
            "pin_k": 1.85,
        }


def calc_pin_novikov(
    m: float, z: int, beta_deg: float, d_pin: float, contour: dict
) -> dict:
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
        return {"M": 0.0, "short": "Велик Ø", "status": "Шарик больше радиуса впадины!"}

    dist_centers = rho_f - r_pin
    if dist_centers <= abs(xc):
        return {"M": 0.0, "short": "Заклинит!", "status": "Шарик заклинивает впадину!"}

    y_pin = yc - math.sqrt(dist_centers**2 - xc**2)
    d_center = d + 2 * y_pin

    if z % 2 == 0:
        M = d_center + d_pin
    else:
        M = d_center * math.cos(math.pi / (2 * z)) + d_pin

    r_bottom = (d_center - d_pin) / 2.0
    r_top = (d_center + d_pin) / 2.0

    if r_bottom <= df / 2.0 + 0.05:
        return {"M": M, "short": "Провал!", "status": "Провал на дно впадины!"}
    elif r_top <= da / 2.0 + 0.05:
        return {"M": M, "short": "Ниже da!", "status": "Не выступает за da!"}
    return {"M": M, "short": "Норма", "status": "Норма (контакт по дуге)"}


def calc_novikov_gear(
    m: float, z: int, beta_deg: float, b_width: float, standard: str
) -> dict:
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

    d_pin_rec = get_nearest_std_pin(contour["pin_k"] * m)

    return {
        "contour": contour,
        "mt": mt,
        "d": d,
        "da": da,
        "df": df,
        "rho_a": rho_a,
        "rho_f": rho_f,
        "sn": sn,
        "s_chord": s_chord,
        "ha_chord": ha_chord,
        "eps_beta": eps_beta,
        "b_min": b_min,
        "d_pin_rec": d_pin_rec,
    }


# =====================================================================
# 3. ГРАФИЧЕСКИЙ ИНТЕРФЕЙС
# =====================================================================
class GearCalculatorApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Расчет зубчатых передач")

        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure("TLabel", font=("Segoe UI", 8))
        style.configure("TButton", font=("Segoe UI", 9, "bold"), padding=2)
        style.configure("TRadiobutton", font=("Segoe UI", 8, "bold"))
        style.configure("TLabelframe.Label", font=("Segoe UI", 8, "bold"))

        self.last_report_text = ""
        self.saved_x = "0.0"
        self.saved_b = "120"
        self.prev_mode = "involute"

        self.gear_type = tk.StringVar(value="involute")
        self._build_ui()
        self._on_type_change(init=True)

    def _build_ui(self):
        main_frame = ttk.Frame(self, padding=4)
        main_frame.pack(fill=tk.BOTH, expand=True)

        # --- Выбор типа зацепления ---
        type_frame = ttk.LabelFrame(main_frame, text=" Тип зацепления ", padding=3)
        type_frame.pack(fill=tk.X, pady=(0, 3))

        ttk.Radiobutton(
            type_frame,
            text="Эвольвентное (ГОСТ 16532-70)",
            variable=self.gear_type,
            value="involute",
            command=self._on_type_change,
        ).pack(anchor=tk.W)

        ttk.Radiobutton(
            type_frame,
            text="Новикова ДЛЗ-1.0 (ГОСТ 15023, ≤320 HB)",
            variable=self.gear_type,
            value="novikov_15023",
            command=self._on_type_change,
        ).pack(anchor=tk.W)

        ttk.Radiobutton(
            type_frame,
            text="Новикова ДЛЗ-0.7 (ГОСТ 30224, ≥35 HRC)",
            variable=self.gear_type,
            value="novikov_30224",
            command=self._on_type_change,
        ).pack(anchor=tk.W)

        # --- Блок 1: Исходные параметры ---
        input_frame = ttk.LabelFrame(main_frame, text=" Исходные данные ", padding=4)
        input_frame.pack(fill=tk.X, pady=(0, 3))

        ttk.Label(input_frame, text="Модуль m:").grid(row=0, column=0, sticky=tk.W, pady=1)
        self.entry_m = ttk.Entry(input_frame, width=8, font=("Segoe UI", 8))
        self.entry_m.insert(0, "6.0")
        self.entry_m.grid(row=0, column=1, sticky=tk.W, padx=(2, 6), pady=1)

        self.lbl_extra = ttk.Label(input_frame, text="Смещение x:")
        self.lbl_extra.grid(row=0, column=2, sticky=tk.W, pady=1)
        self.entry_extra = ttk.Entry(input_frame, width=8, font=("Segoe UI", 8))
        self.entry_extra.insert(0, self.saved_x)
        self.entry_extra.grid(row=0, column=3, sticky=tk.E, padx=(2, 0), pady=1)

        ttk.Label(input_frame, text="Зубьев z1:").grid(row=1, column=0, sticky=tk.W, pady=1)
        self.entry_z1 = ttk.Entry(input_frame, width=8, font=("Segoe UI", 8))
        self.entry_z1.insert(0, "28")
        self.entry_z1.grid(row=1, column=1, sticky=tk.W, padx=(2, 6), pady=1)

        ttk.Label(input_frame, text="Пара z2:").grid(row=1, column=2, sticky=tk.W, pady=1)
        self.entry_z2 = ttk.Entry(input_frame, width=8, font=("Segoe UI", 8))
        self.entry_z2.insert(0, "88")
        self.entry_z2.grid(row=1, column=3, sticky=tk.E, padx=(2, 0), pady=1)

        ttk.Label(input_frame, text="Угол β (г м с):").grid(row=2, column=0, sticky=tk.W, pady=1)
        self.entry_beta = ttk.Entry(input_frame, width=8, font=("Segoe UI", 8))
        self.entry_beta.insert(0, "8 6 34")
        self.entry_beta.grid(row=2, column=1, sticky=tk.W, padx=(2, 6), pady=1)

        self.lbl_pin = ttk.Label(input_frame, text="Ø ролика:")
        self.lbl_pin.grid(row=2, column=2, sticky=tk.W, pady=1)
        self.entry_pin = ttk.Entry(input_frame, width=8, font=("Segoe UI", 8))
        self.entry_pin.insert(0, "10.0")
        self.entry_pin.grid(row=2, column=3, sticky=tk.E, padx=(2, 0), pady=1)

        input_frame.columnconfigure(1, weight=1)
        input_frame.columnconfigure(3, weight=1)

        # Кнопки управления
        btn_frame = ttk.Frame(main_frame)
        btn_frame.pack(fill=tk.X, pady=(0, 3))

        self.btn_calc = ttk.Button(btn_frame, text="Рассчитать", command=self.on_calculate)
        self.btn_calc.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 3))

        self.btn_copy = ttk.Button(btn_frame, text="Копировать", command=self.on_copy)
        self.btn_copy.pack(side=tk.RIGHT, padx=(3, 0))

        self.bind("<Return>", lambda event: self.on_calculate())

        # --- Блок 2: Основные размеры и межосевое расстояние ---
        res_frame = ttk.LabelFrame(main_frame, text=" Геометрия и межосевое (мм) ", padding=4)
        res_frame.pack(fill=tk.X, pady=(0, 3))

        self.res_title_labels = []
        self.res_val_labels = []

        for idx in range(5):
            t_lbl = ttk.Label(res_frame, text="—")
            t_lbl.grid(row=idx, column=0, sticky=tk.W, pady=1)
            v_lbl = ttk.Label(res_frame, text="—", font=("Segoe UI", 8, "bold"))
            v_lbl.grid(row=idx, column=1, sticky=tk.E, pady=1)
            self.res_title_labels.append(t_lbl)
            self.res_val_labels.append(v_lbl)

        res_frame.columnconfigure(0, weight=1)

        # --- Блок 3: Общая нормаль W (слева) и Ролики/шарики M (справа) ---
        split_frame = ttk.Frame(main_frame)
        split_frame.pack(fill=tk.BOTH, expand=True)

        # Левая панель: Нормаль по соседним зубьям (или хорды для Новикова)
        self.norm_frame = ttk.LabelFrame(split_frame, text=" Нормаль W (зубья) ", padding=3)
        self.norm_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, 2))

        self.norm_headers = []
        for col_idx, h_text in enumerate(["zn", "W (мм)", "Статус"]):
            lbl = ttk.Label(self.norm_frame, text=h_text, font=("Segoe UI", 8, "bold"))
            lbl.grid(row=0, column=col_idx, sticky=tk.NSEW, padx=1)
            self.norm_headers.append(lbl)

        ttk.Separator(self.norm_frame, orient="horizontal").grid(
            row=1, column=0, columnspan=3, sticky="ew", pady=1
        )

        self.norm_rows = []
        for r_idx in range(4):
            c0 = ttk.Label(self.norm_frame, text="", anchor=tk.CENTER)
            c1 = ttk.Label(self.norm_frame, text="", font=("Segoe UI", 8, "bold"), anchor=tk.CENTER)
            c2 = ttk.Label(self.norm_frame, text="", anchor=tk.W)
            c0.grid(row=r_idx + 2, column=0, sticky=tk.NSEW, padx=1, pady=1)
            c1.grid(row=r_idx + 2, column=1, sticky=tk.NSEW, padx=1, pady=1)
            c2.grid(row=r_idx + 2, column=2, sticky=tk.W, padx=1, pady=1)
            self.norm_rows.append((c0, c1, c2))

        self.norm_frame.columnconfigure(0, weight=1)
        self.norm_frame.columnconfigure(1, weight=2)
        self.norm_frame.columnconfigure(2, weight=2)

        # Правая панель: Контроль по роликам / шарикам M
        self.pin_frame = ttk.LabelFrame(split_frame, text=" По роликам M ", padding=3)
        self.pin_frame.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True, padx=(2, 0))

        for col_idx, h_text in enumerate(["Тип", "Ø", "M (мм)"]):
            lbl = ttk.Label(self.pin_frame, text=h_text, font=("Segoe UI", 8, "bold"))
            lbl.grid(row=0, column=col_idx, sticky=tk.NSEW, padx=1)

        ttk.Separator(self.pin_frame, orient="horizontal").grid(
            row=1, column=0, columnspan=3, sticky="ew", pady=1
        )

        self.pin_rows = []
        for r_idx in range(4):
            c0 = ttk.Label(self.pin_frame, text="", anchor=tk.W)
            c1 = ttk.Label(self.pin_frame, text="", anchor=tk.CENTER)
            c2 = ttk.Label(self.pin_frame, text="", font=("Segoe UI", 8, "bold"), anchor=tk.E)
            c0.grid(row=r_idx + 2, column=0, sticky=tk.W, padx=1, pady=1)
            c1.grid(row=r_idx + 2, column=1, sticky=tk.NSEW, padx=1, pady=1)
            c2.grid(row=r_idx + 2, column=2, sticky=tk.E, padx=1, pady=1)
            self.pin_rows.append((c0, c1, c2))

        self.pin_frame.columnconfigure(0, weight=1)
        self.pin_frame.columnconfigure(1, weight=1)
        self.pin_frame.columnconfigure(2, weight=2)

    def _on_type_change(self, init: bool = False):
        g_type = self.gear_type.get()
        current_mode = "involute" if g_type == "involute" else "novikov"

        if not init and current_mode != self.prev_mode:
            val = self.entry_extra.get().strip()
            if self.prev_mode == "involute":
                self.saved_x = val if val else "0.0"
            else:
                self.saved_b = val if val else "120"

        if current_mode == "involute":
            self.lbl_extra.config(text="Смещение x:")
            self.lbl_pin.config(text="Ø ролика:")
            self.entry_extra.delete(0, tk.END)
            self.entry_extra.insert(0, self.saved_x)
            self.norm_frame.config(text=" Нормаль W (зубья) ")
            self.pin_frame.config(text=" По роликам M ")
        else:
            self.lbl_extra.config(text="Ширина b:")
            self.lbl_pin.config(text="Ø шарика:")
            self.entry_extra.delete(0, tk.END)
            self.entry_extra.insert(0, self.saved_b)
            self.norm_frame.config(text=" Хорды зуба (мм) ")
            self.pin_frame.config(text=" По шарикам M ")

        self.prev_mode = current_mode
        self.on_calculate()

    def _set_res_rows(self, rows_data: list):
        for idx in range(5):
            if idx < len(rows_data):
                self.res_title_labels[idx].config(
                    text=rows_data[idx][0],
                    foreground=rows_data[idx][2] if len(rows_data[idx]) > 2 else "black",
                )
                self.res_val_labels[idx].config(
                    text=rows_data[idx][1],
                    foreground=rows_data[idx][2] if len(rows_data[idx]) > 2 else "black",
                )
            else:
                self.res_title_labels[idx].config(text="")
                self.res_val_labels[idx].config(text="")

    def on_calculate(self):
        try:
            m = float(self.entry_m.get().strip().replace(",", "."))
            z1 = int(self.entry_z1.get().strip())
            z2_str = self.entry_z2.get().strip()
            z2 = int(z2_str) if z2_str else 0

            beta_deg = parse_angle_deg(self.entry_beta.get())
            extra_str = self.entry_extra.get().strip()
            extra_val = float(extra_str.replace(",", ".")) if extra_str else 0.0

            pin_str = self.entry_pin.get().strip()
            d_pin_fact = float(pin_str.replace(",", ".")) if pin_str else 0.0

            if m <= 0 or z1 < 5:
                messagebox.showerror(
                    "Ошибка ввода",
                    "Модуль должен быть больше 0, а число зубьев z1 — не меньше 5.",
                )
                return

            if 0 < z2 < 5:
                messagebox.showerror(
                    "Ошибка ввода",
                    "Число зубьев парного колеса z2 должно быть не меньше 5 (или оставьте поле пустым).",
                )
                return

            if abs(beta_deg) >= 85:
                messagebox.showerror(
                    "Ошибка ввода",
                    "Угол наклона зуба должен быть меньше 85°.",
                )
                return

            g_type = self.gear_type.get()

            if g_type == "involute":
                self._calc_and_show_involute(m, z1, z2, beta_deg, extra_val, d_pin_fact)
            else:
                if abs(beta_deg) < 1.0:
                    messagebox.showwarning(
                        "Внимание (Зацепление Новикова)",
                        "Передачи Новикова работают только с косыми зубьями (обычно β = 10°...20°).",
                    )
                    return
                if extra_val <= 0:
                    messagebox.showerror(
                        "Ошибка ввода",
                        "Ширина зубчатого венца b должна быть больше 0.",
                    )
                    return
                self._calc_and_show_novikov(m, z1, z2, beta_deg, extra_val, d_pin_fact, g_type)

        except ValueError as e:
            messagebox.showerror("Ошибка ввода", str(e))

    def _update_pin_table(self, rec_pin: float, rec_res: dict, fact_pin: float, fact_res: dict | None):
        rec_ok = rec_res["short"] == "Норма"
        rec_color = "#006600" if rec_ok else "#b30000"

        # Строка 0: Рекомендуемый ролик/шарик
        self.pin_rows[0][0].config(text="Реком.", foreground=rec_color)
        self.pin_rows[0][1].config(text=f"{rec_pin:.2f}", foreground=rec_color)
        self.pin_rows[0][2].config(
            text=f"{rec_res['M']:.3f}" if rec_res["M"] > 0 else "—",
            foreground=rec_color,
        )
        # Строка 1: Статус рекомендуемого
        self.pin_rows[1][0].config(text="Статус:", foreground=rec_color)
        self.pin_rows[1][1].config(text="", foreground=rec_color)
        self.pin_rows[1][2].config(text=rec_res["short"], foreground=rec_color)

        # Строки 2-3: Фактический ролик/шарик в наличии
        if fact_res is not None and fact_pin > 0:
            fact_ok = fact_res["short"] == "Норма"
            fact_color = "#006600" if fact_ok else "#b30000"
            self.pin_rows[2][0].config(text="Факт.", foreground=fact_color)
            self.pin_rows[2][1].config(text=f"{fact_pin:.2f}", foreground=fact_color)
            self.pin_rows[2][2].config(
                text=f"{fact_res['M']:.3f}" if fact_res["M"] > 0 else "—",
                foreground=fact_color,
            )
            self.pin_rows[3][0].config(text="Статус:", foreground=fact_color)
            self.pin_rows[3][1].config(text="", foreground=fact_color)
            self.pin_rows[3][2].config(text=fact_res["short"], foreground=fact_color)
        else:
            self.pin_rows[2][0].config(text="Факт.", foreground="gray")
            self.pin_rows[2][1].config(text="—", foreground="gray")
            self.pin_rows[2][2].config(text="—", foreground="gray")
            self.pin_rows[3][0].config(text="", foreground="gray")
            self.pin_rows[3][1].config(text="", foreground="gray")
            self.pin_rows[3][2].config(text="Не задан", foreground="gray")

    def _calc_and_show_involute(
        self, m: float, z1: int, z2: int, beta_deg: float, x: float, d_pin_fact: float
    ):
        res = calc_involute_gear(m=m, z=z1, beta_deg=beta_deg, x=x)

        if z2 >= 5:
            aw = calc_involute_aw(m=m, z1=z1, z2=z2, beta_deg=beta_deg, x1=x, x2=0.0)
            aw_short, aw_full = check_center_distance(aw)
            aw_str = f"{aw:.2f} ({aw_short})"
            aw_color = "#006600" if "ГОСТ" in aw_short else "#995500"
        else:
            aw_str = "Не задано z2"
            aw_full = aw_str
            aw_color = "gray"

        rows = [
            ("Делит. диаметр d1:", f"{res['d']:.3f}"),
            ("Диаметр вершин da1:", f"{res['da']:.3f}"),
            ("Диаметр впадин df1:", f"{res['df']:.3f}"),
            ("Основн. диаметр db1:", f"{res['db']:.3f}"),
            ("Межосевое aw (x2=0):", aw_str, aw_color),
        ]
        self._set_res_rows(rows)

        # Заполняем таблицу общей нормали W по соседним зубьям
        for i, h in enumerate(["zn", "W (мм)", "Статус"]):
            self.norm_headers[i].config(text=h)

        norm_lines = []
        w_list = res["w_list"]
        for idx, (c0, c1, c2) in enumerate(self.norm_rows):
            if idx < len(w_list):
                item = w_list[idx]
                b_stat = item["bound_status"]
                if b_stat == "over_da":
                    note_short = "За da!"
                    fg_c = "#b30000"
                    full_note = "Выход за da!"
                elif b_stat == "under_db":
                    note_short = "У впад.!"
                    fg_c = "#b30000"
                    full_note = "Касание у основной окружности!"
                elif item["is_opt"]:
                    note_short = "Оптим."
                    fg_c = "#006600"
                    full_note = "Оптимальное (ГОСТ)"
                else:
                    note_short = "Допуст."
                    fg_c = "black"
                    full_note = "Допустимо"

                c0.config(text=str(item["zn"]), foreground=fg_c)
                c1.config(text=f"{item['W']:.3f}", foreground=fg_c)
                c2.config(text=note_short, foreground=fg_c)

                norm_lines.append(
                    f"  zn = {item['zn']}: W = {item['W']:.3f} мм ({full_note})"
                )
            else:
                c0.config(text="")
                c1.config(text="")
                c2.config(text="")

        rec_pin = res["d_pin_rec"]
        rec_res = calc_pin_involute(m, z1, beta_deg, x, rec_pin)
        fact_res = (
            calc_pin_involute(m, z1, beta_deg, x, d_pin_fact) if d_pin_fact > 0 else None
        )
        self._update_pin_table(rec_pin, rec_res, d_pin_fact, fact_res)

        fact_txt = (
            f"Ролик в наличии Ø{d_pin_fact:.2f}: M = {fact_res['M']:.3f} мм ({fact_res['status']})"
            if fact_res
            else "Ролик в наличии: не задан"
        )
        self.last_report_text = (
            f"Эвольвентное колесо (m={m}, z1={z1}, z2={z2}, beta={format_dms(beta_deg)}, x1={x}, x2=0)\n"
            f"d1 = {res['d']:.3f} мм | da1 = {res['da']:.3f} мм | df1 = {res['df']:.3f} мм | db1 = {res['db']:.3f} мм\n"
            f"Межосевое расстояние aw: {aw_full}\n"
            f"Длина общей нормали по соседним зубьям:\n" + "\n".join(norm_lines) + "\n"
            f"Рекоменд. ролик Ø{rec_pin:.2f}: M = {rec_res['M']:.3f} мм ({rec_res['status']})\n"
            f"{fact_txt}"
        )

    def _calc_and_show_novikov(
        self,
        m: float,
        z1: int,
        z2: int,
        beta_deg: float,
        b_width: float,
        d_pin_fact: float,
        standard: str,
    ):
        res = calc_novikov_gear(
            m=m, z=z1, beta_deg=beta_deg, b_width=b_width, standard=standard
        )

        if z2 >= 5:
            aw = res["mt"] * (z1 + z2) / 2.0
            aw_short, aw_full = check_center_distance(aw)
            aw_str = f"{aw:.2f} ({aw_short})"
            aw_color = "#006600" if "ГОСТ" in aw_short else "#995500"
        else:
            aw_str = "Не задано z2"
            aw_full = aw_str
            aw_color = "gray"

        eps_ok = res["eps_beta"] >= 1.15
        eps_str = (
            f"{res['eps_beta']:.3f} (Норма)"
            if eps_ok
            else f"{res['eps_beta']:.3f} (Мин. b={res['b_min']:.0f})"
        )
        eps_color = "#006600" if eps_ok else "#b30000"

        rows = [
            ("Делит. диаметр d1:", f"{res['d']:.3f}"),
            ("Диаметр вершин da1:", f"{res['da']:.3f}"),
            ("Диаметр впадин df1:", f"{res['df']:.3f}"),
            ("Перекрытие εβ:", eps_str, eps_color),
            ("Межосевое aw:", aw_str, aw_color),
        ]
        self._set_res_rows(rows)

        # В левой таблице для Новикова показываем радиусы дуг и хорды
        for i, h in enumerate(["Пар.", "мм", "Примечание"]):
            self.norm_headers[i].config(text=h)

        nov_left_data = [
            ("ρa", f"{res['rho_a']:.2f}", "Головка"),
            ("ρf", f"{res['rho_f']:.2f}", "Ножка"),
            ("s̄", f"{res['s_chord']:.2f}", "Хорда"),
            ("h̄a", f"{res['ha_chord']:.2f}", "Высота"),
        ]
        for idx, (c0, c1, c2) in enumerate(self.norm_rows):
            p_name, p_val, p_note = nov_left_data[idx]
            c0.config(text=p_name, foreground="black")
            c1.config(text=p_val, foreground="black")
            c2.config(text=p_note, foreground="gray")

        rec_pin = res["d_pin_rec"]
        rec_res = calc_pin_novikov(m, z1, beta_deg, rec_pin, res["contour"])
        fact_res = (
            calc_pin_novikov(m, z1, beta_deg, d_pin_fact, res["contour"])
            if d_pin_fact > 0
            else None
        )
        self._update_pin_table(rec_pin, rec_res, d_pin_fact, fact_res)

        fact_txt = (
            f"Шарик в наличии Ø{d_pin_fact:.2f}: M = {fact_res['M']:.3f} мм ({fact_res['status']})"
            if fact_res
            else "Шарик в наличии: не задан"
        )
        self.last_report_text = (
            f"Колесо Новикова — {res['contour']['name']} (m={m}, z1={z1}, z2={z2}, beta={format_dms(beta_deg)}, b={b_width})\n"
            f"d1 = {res['d']:.3f} мм | da1 = {res['da']:.3f} мм | df1 = {res['df']:.3f} мм\n"
            f"Радиусы дуг: ρa = {res['rho_a']:.3f} мм, ρf = {res['rho_f']:.3f} мм\n"
            f"Делительная хорда s̄ = {res['s_chord']:.3f} мм (высота h̄a = {res['ha_chord']:.3f} мм)\n"
            f"Осевое перекрытие εβ: {res['eps_beta']:.3f}\n"
            f"Межосевое расстояние aw: {aw_full}\n"
            f"Рекоменд. шарик Ø{rec_pin:.2f}: M = {rec_res['M']:.3f} мм ({rec_res['status']})\n"
            f"{fact_txt}"
        )

    def on_copy(self):
        if self.last_report_text:
            self.clipboard_clear()
            self.clipboard_append(self.last_report_text)
            messagebox.showinfo(
                "Скопировано", "Полный отчет скопирован в буфер обмена."
            )


if __name__ == "__main__":
    app = GearCalculatorApp()
    app.mainloop()

