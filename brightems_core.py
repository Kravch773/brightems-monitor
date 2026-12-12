# -*- coding: utf-8 -*-
"""
brightems_core.py (v2) — ядро BrightEMS Monitor v2:
конфиг, облачный API (авто-логин + подпись getAccessToken2), список станций,
расширенный декод Modbus-регистров F3600Pro-B, история и статистика отключений.
"""
import os
import json
import time
import base64
import hashlib
import datetime

import brightems_i18n as i18n

try:
    import requests
except ImportError:
    requests = None

APP_NAME = "BrightEMS Monitor"
APP_VERSION = "2.0"
ROUTER = "https://api.app.sydpower.com/http/router"
DEFAULT_HOST = "pro.emqx1-cluster1.sydpower.com"

VK_HEADERS = {
    "content-type": "application/json",
    "accept-encoding": "gzip",
    "user-agent": "Dart/3.11 (dart:io)",
    "vk-app-name": "BrightEMS",
    "vk-app-version": "1.7.2",
    "vk-app-version-code": "2",
    "vk-app-wgt-version": "1.7.2",
    "vk-appid": "__UNI__55F5E7F",
    "vk-browser-name": "flutter",
    "vk-browser-version": '3.11.5 (stable) on "android_x64"',
    "vk-device-brand": "google",
    "vk-device-id": "215F3B0A0AF9103F",
    "vk-device-model": "sdk_gphone64_x86_64",
    "vk-device-type": "phone",
    "vk-locale": "en",
    "vk-os": "android",
    "vk-os-version": "15",
    "vk-platform": "app",
    "vk-rom-name": "Android",
    "vk-rom-version": "15",
    "vk-uni-runtime-version": "3.11.5",
}


# ---------------- конфигурация и логирование ----------------
def config_dir():
    base = os.environ.get("APPDATA") or os.path.expanduser("~")
    d = os.path.join(base, "BrightEMSMonitor")
    os.makedirs(d, exist_ok=True)
    return d


CONFIG_PATH = os.path.join(config_dir(), "config.json")
HISTORY_PATH = os.path.join(config_dir(), "history.json")
ENERGY_PATH = os.path.join(config_dir(), "energy.json")
LOG_PATH = os.path.join(config_dir(), "log.txt")

_log_listener = None


def set_log_listener(fn):
    global _log_listener
    _log_listener = fn


def log(msg):
    ts = time.strftime("%H:%M:%S")
    try:
        # Авто-ротация log.txt при превышении 512 КБ (оставляем последние ~200 КБ)
        if os.path.exists(LOG_PATH) and os.path.getsize(LOG_PATH) > 512 * 1024:
            with open(LOG_PATH, "rb") as rf:
                rf.seek(-200 * 1024, os.SEEK_END)
                tail = rf.read()
            nl = tail.find(b"\n")
            if nl != -1:
                tail = tail[nl + 1:]
            with open(LOG_PATH, "wb") as wf:
                wf.write(tail)
        with open(LOG_PATH, "a", encoding="utf-8") as f:
            f.write(f"{time.strftime('%Y-%m-%d')} {ts}  {msg}\n")
    except Exception:
        pass
    if _log_listener:
        try:
            _log_listener(ts, msg)
        except Exception:
            pass


def mask(tok):
    """Безопасное представление токена для лога: без раскрытия значения."""
    if not tok:
        return "<пусто>"
    if not isinstance(tok, str):
        return f"<{type(tok).__name__}>"
    segs = tok.count(".") + 1
    kind = "jwt" if segs == 3 else f"{segs}seg"
    if len(tok) <= 12:
        return f"*** (len={len(tok)})"
    return f"{tok[:6]}…{tok[-4:]} (len={len(tok)}, {kind})"


DEFAULT_CONFIG = {
    # Аккаунт и станция
    "auth_mode": "email",               # email | session | access
    "email": "",
    "password": "",
    "session_token": "",
    "access_token": "",
    "mac": "",                          # пусто = автоопределение
    "station_name": "",                 # пусто = имя из облака
    "battery_wh": 3840,                 # F3600 Pro = 3840 Вт·ч (+ доп. блоки при наличии)

    # Подключение MQTT + резервный Bluetooth (BLE)
    "connection_mode": "auto_fallback", # auto_fallback | ble_only | cloud_only
    "ble_address": "",                  # пусто = автопоиск станции по сервису A002 / MAC
    "ble_poll_interval": 5,             # опрос по Bluetooth, сек
    "cloud_retry_min": 3,               # попытка вернуться в облако каждые N мин
    "host": DEFAULT_HOST,
    "port": 8084,
    "transport": "websockets",          # websockets | tcp
    "ws_path": "/mqtt",
    "tls": True,
    "poll_interval": 10,
    "stale_timeout": 60,
    "auto_reauth": True,

    # Счётчик электроэнергии (кВт·ч) и тарифы
    "tariff_currency": "₴",
    "tariff_day": 4.32,
    "tariff_night_enabled": False,
    "tariff_night": 2.16,
    "night_start_hour": 23,
    "night_end_hour": 7,

    # Панель задач (виджет возле трея) и системный трей
    "taskbar_widget": True,             # капсула с % и остатком времени возле трея на панели задач
    "taskbar_format": "soc_time",       # soc_time | soc_time_power | two_line | soc_power
    "taskbar_offset_x": 6,              # отступ влево от области трея (пикс.)
    "taskbar_offset_y": 0,              # смещение по вертикали (пикс.)
    "taskbar_opacity": 95,              # непрозрачность фона 50..100 %
    "taskbar_font_size": 10,            # кегль шрифта 8..14
    "taskbar_hide_fullscreen": True,    # скрывать поверх полноэкранных игр/видео
    "taskbar_locked": False,            # запретить перетаскивание мышью
    "tray_icon_style": "two_line",      # two_line (% + время) | ring | battery
    "tray_second_icon": False,          # вторая иконка в самом трее отдельно для времени
    "tray_show": ["soc", "time", "power", "voltage"],

    # Интерфейс и графики
    "language": "uk",                   # uk (за замовчуванням) | ru | en
    "theme": "obsidian",                # obsidian | midnight | graphite | light
    "accent_color": "cyan",             # cyan | emerald | violet | amber
    "soc_decimals": True,               # 93.8% вместо 94%
    "calc_fallback_time": True,         # расчёт времени по Вт·ч, если станция отдаёт 0
    "chart_points": 180,
    "always_on_top": False,
    "close_to_tray": True,
    "start_minimized": False,
    "autostart": False,

    # Уведомления Windows и пороги
    "notify_outage": True,
    "notify_restore": True,
    "notify_low_soc": True,
    "low_soc_threshold": 20,            # уведомление при 20% заряда
    "notify_crit_soc": True,
    "crit_soc_threshold": 10,           # критический порог 10%
    "crit_repeat_min": 5,               # повтор при критическом заряде (0 = без повтора)
    "notify_full_soc": False,
    "full_soc_threshold": 100,
    "notify_high_load": False,
    "high_load_threshold": 3000,
    "notify_win_toast": True,           # стандартное системное уведомление Windows
    "notify_popup_card": True,          # плавающая карточка-тост поверх экрана
    "notify_sound": True,               # звуковой сигнал при событиях
}


def load_config():
    cfg = dict(DEFAULT_CONFIG)
    try:
        with open(CONFIG_PATH, encoding="utf-8") as f:
            saved = json.load(f)
            if isinstance(saved, dict):
                # совместимость со старым theme="dark"
                if saved.get("theme") == "dark":
                    saved["theme"] = "obsidian"
                cfg.update(saved)
    except Exception:
        pass
    i18n.set_lang(cfg.get("language", "uk"))
    return cfg


def save_config(cfg):
    with open(CONFIG_PATH, "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)


def load_history():
    try:
        with open(HISTORY_PATH, encoding="utf-8") as f:
            d = json.load(f)
            if isinstance(d, dict) and isinstance(d.get("events"), list):
                return d
    except Exception:
        pass
    return {"events": []}


def save_history(h):
    try:
        with open(HISTORY_PATH, "w", encoding="utf-8") as f:
            json.dump(h, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


# ---------------- облачный API (вскрыто) ----------------
def make_sign(timestamp, uid):
    """Подпись запросов BrightEMS: md5('timestamp=<ms>&api_secret=<uid[ts%10:]>')."""
    if not uid:
        return ""
    offset = int(timestamp) % 10
    secret = uid[offset:] if len(uid) > offset else uid
    raw = f"timestamp={int(timestamp)}&api_secret={secret}"
    return hashlib.md5(raw.encode("utf-8")).hexdigest()


def api_call(path, body=None, vk_token=None, timeout=20, extra_headers=None):
    if requests is None:
        raise RuntimeError("Библиотека requests не установлена")
    h = dict(VK_HEADERS)
    if vk_token:
        h["vk-token"] = vk_token
    if extra_headers:
        h.update(extra_headers)
    r = requests.post(ROUTER + path, headers=h, json=body or {}, timeout=timeout)
    r.raise_for_status()
    return r.json()


def _dig(obj, key):
    if isinstance(obj, dict):
        if key in obj and obj[key] not in (None, ""):
            return obj[key]
        d = obj.get("data")
        if isinstance(d, dict) and d.get(key) not in (None, ""):
            return d[key]
    return None


def _keys(j):
    if isinstance(j, dict):
        dk = list(j["data"].keys()) if isinstance(j.get("data"), dict) else None
        return f"keys={list(j.keys())}" + (f" data.keys={dk}" if dk else "")
    return f"type={type(j).__name__}"


def jwt_payload(token):
    try:
        p = token.split(".")[1]
        p += "=" * (-len(p) % 4)
        return json.loads(base64.urlsafe_b64decode(p))
    except Exception:
        return {}


def jwt_exp(token):
    return jwt_payload(token).get("exp")


def login(username, password):
    if not username or not password:
        raise RuntimeError(i18n.tr("err_no_creds"))
    log(f"login -> /user/pub/login (email={username[:3]}***, pwd len={len(password)})")
    j = api_call("/user/pub/login", {"username": username, "password": password, "locale": "en"})
    log(f"login resp code={j.get('code')} msg={j.get('msg') or j.get('message')} {_keys(j)}")
    tok = _dig(j, "token")
    if not tok:
        vk_tok = _dig(j, "vk_uni_token")
        tok = vk_tok.get("token") if isinstance(vk_tok, dict) else vk_tok
    if not tok or j.get("code") not in (0, None):
        msg = j.get("msg") or j.get("message") or j
        raise RuntimeError(i18n.tr("err_login_fail", code=j.get("code"), msg=msg))
    log(f"login OK token={mask(tok)} exp={jwt_exp(tok)}")
    return tok


def get_access_token(uni_id_token):
    log(f"getAccessToken2 -> uni-id-token={mask(uni_id_token)}")
    uid = jwt_payload(uni_id_token).get("uid") or ""
    ts = int(time.time() * 1000)
    body = {
        "sign": make_sign(ts, uid),
        "timestamp": ts,
        "timezoneOffset": 0,
        "locale": "en",
    }
    j = api_call("/common/emqx.getAccessToken2", body, extra_headers={"uni-id-token": uni_id_token})
    log(f"getAccessToken2 resp code={j.get('code')} msg={j.get('msg')} {_keys(j)}")
    at = _dig(j, "access_token")
    if j.get("code") not in (0, None) or not at:
        raise RuntimeError(f"getAccessToken2 (код {j.get('code')}): {j.get('msg')}")
    host = _dig(j, "mqtt_host") or DEFAULT_HOST
    log(f"getAccessToken2 OK host={host} access={mask(at)}")
    return at, host


_DEVICE_PATHS = [
    "/client/device/kh/getList_v2",
    "/client/device/kh/getList",
    "/client/device/pub/getList",
]


def _extract_mac(d):
    if not isinstance(d, dict):
        return None
    for k in ("device_id", "deviceId", "mac", "sn", "device_sn", "did"):
        v = d.get(k)
        if isinstance(v, str) and len(v.replace(":", "")) >= 12:
            return v.replace(":", "").upper()
    return None


def format_mac(mac):
    raw = (mac or "").replace(":", "").replace("-", "").upper()
    if len(raw) == 12:
        return ":".join(raw[i:i + 2] for i in range(0, 12, 2))
    return raw


def get_devices_info(uni_id_token):
    """Вернуть список словарей с информацией об устройствах аккаунта."""
    uid = jwt_payload(uni_id_token).get("uid") or ""
    for path in _DEVICE_PATHS:
        try:
            ts = int(time.time() * 1000)
            body = {
                "sign": make_sign(ts, uid),
                "timestamp": ts,
                "timezoneOffset": 0,
                "locale": "en",
            }
            j = api_call(path, body, extra_headers={"uni-id-token": uni_id_token})
        except Exception as e:
            log(f"device path {path} -> {e}")
            continue
        rows = (_dig(j, "rows") or _dig(j, "list") or _dig(j, "devices")
                or (j.get("data") if isinstance(j.get("data"), list) else None) or [])
        out = []
        for r in rows:
            mac = _extract_mac(r)
            if not mac:
                continue
            pinfo = r.get("productInfo") if isinstance(r.get("productInfo"), dict) else {}
            name = (r.get("device_name") or r.get("name") or pinfo.get("model")
                    or pinfo.get("name") or "Fossibot")
            out.append({
                "mac": mac,
                "name": str(name),
                "product": str(pinfo.get("name") or ""),
                "mqtt_host": r.get("selected_mqtt_host") or DEFAULT_HOST,
                "mqtt_state": r.get("mqtt_state"),
            })
        if out:
            log(f"devices via {path}: {[d['mac'] for d in out]}")
            return out
    log("devices: не удалось получить список ни по одному пути")
    return []


def get_devices(uni_id_token):
    return [d["mac"] for d in get_devices_info(uni_id_token)]


# ---------------- Modbus (F3600Pro-B, V0) ----------------
REG = {
    3:  ("ac_input_power", 1, "W"),
    4:  ("dc_input_power", 1, "W"),
    5:  ("usbc_input_power", 1, "W"),
    6:  ("input_power_total", 1, "W"),
    16: ("inverter_power", 1, "W"),
    17: ("inverter_va", 1, "VA"),
    18: ("ac_out_voltage", 10, "V"),
    19: ("ac_out_freq", 10, "Hz"),
    20: ("ac_output_power", 1, "W"),
    21: ("ac_in_voltage", 10, "V"),
    22: ("ac_in_freq_raw", 1, "Hz"),
    25: ("led_state_reg", 1, ""),
    39: ("output_power_total", 1, "W"),
    54: ("usable_capacity", 10, "Ah"),
    56: ("soc", 10, "%"),
    58: ("time_to_full_min", 1, "min"),
    59: ("time_to_empty_min", 1, "min"),
}

STATE_BITS = {
    28: "led_output",
    27: "ac_output",
    26: "dc_output",
    25: "usb_output",
    22: "dc_charging",
    20: "grid_charging",
    19: "grid_voltage",
    18: "ac_inverter",
    17: "grid_connected",
    12: "eco_mode",
}


def crc16(b):
    crc = 0xFFFF
    for x in b:
        crc ^= x
        for _ in range(8):
            crc = (crc >> 1) ^ 0xA001 if (crc & 1) else (crc >> 1)
    return crc


def read_request(start=0, count=80, be_crc=True):
    """
    Кадр чтения input-регистров (slave 0x11, func 0x04).
    В прошивке Sydpower/BrightEMS (0x38e3c0 в libapp.so) CRC-16 передаётся
    в порядке big-endian [CRC_HI, CRC_LO]; при be_crc=False — классический [CRC_LO, CRC_HI].
    """
    body = bytes([0x11, 0x04, (start >> 8) & 0xFF, start & 0xFF,
                  (count >> 8) & 0xFF, count & 0xFF])
    c = crc16(body)
    if be_crc:
        return body + bytes([(c >> 8) & 0xFF, c & 0xFF])
    return body + bytes([c & 0xFF, (c >> 8) & 0xFF])


def parse_frame(p):
    p = bytes(p)
    if len(p) < 10 or p[1] not in (0x03, 0x04):
        return None
    start = (p[2] << 8) | p[3]
    count = (p[4] << 8) | p[5]
    if count <= 0 or len(p) < 6 + count * 2:
        return None
    data = p[6:6 + count * 2]
    regs = [(data[i] << 8) | data[i + 1] for i in range(0, count * 2, 2)]
    return start, regs


def decode(start, regs):
    def g(i):
        j = i - start
        return regs[j] if 0 <= j < len(regs) else None

    out = {}
    for idx, (name, div, _unit) in REG.items():
        v = g(idx)
        if v is None:
            continue
        out[name] = round(v / div, 2) if div != 1 else v

    # Частота входной сети: 0.01 Гц (4998 -> 49.98) или 0.1 Гц (500 -> 50.0)
    f_raw = out.pop("ac_in_freq_raw", None)
    if f_raw is not None:
        if f_raw == 0:
            out["ac_in_freq"] = 0.0
        elif f_raw > 1000:
            out["ac_in_freq"] = round(f_raw / 100.0, 2)
        else:
            out["ac_in_freq"] = round(f_raw / 10.0, 1)

    # Расчёт мощности низковольтных портов (DC + USB)
    tot_out = out.get("output_power_total")
    ac_out = out.get("ac_output_power")
    if tot_out is not None and ac_out is not None:
        out["dc_usb_power"] = max(0, tot_out - ac_out)

    # Дополнительные батареи S1..S4 (регистры 53, 55, 66, 67)
    extra = {}
    for label, r_idx in (("S1", 53), ("S2", 55), ("S3", 66), ("S4", 67)):
        rv = g(r_idx)
        if rv and rv >= 10 and rv <= 1010:
            extra[label] = round((rv - 10) / 10.0, 1)
    if extra:
        out["extra_batteries"] = extra

    # Суммарная солнечная выработка PV (рег 60)
    pv_raw = g(60)
    if pv_raw and pv_raw > 1:
        out["pv_total_kwh"] = round((pv_raw - 1) * 0.1, 1)

    # Битовая маска состояния (рег 41 hi, 42 lo)
    hi, lo = g(41), g(42)
    if hi is not None and lo is not None:
        st = (hi << 16) | lo
        out["state"] = {n: bool((st >> b) & 1) for b, n in STATE_BITS.items()}
    return out


def estimate_minutes(m, battery_wh=3840, fallback=True):
    """
    Возвращает (minutes, mode_label), где mode_label:
    'empty' (до разряда), 'full' (до полного заряда), 'idle' (простой).
    """
    if not m:
        return None, "idle"
    st = m.get("state", {})
    on_batt = (st.get("grid_connected", True) is False)
    inp = m.get("input_power_total") or 0
    out = m.get("output_power_total") or 0
    soc = m.get("soc")

    # Если идёт зарядка и вход больше выхода
    if not on_batt and inp > out + 10:
        tmin = m.get("time_to_full_min") or 0
        if (not tmin or tmin <= 0) and fallback and soc is not None and soc < 100:
            net = inp - out
            rem_wh = max(0.0, battery_wh * (100.0 - soc) / 100.0)
            tmin = int(round(rem_wh / net * 60)) if net > 0 else 0
        return (tmin if tmin and tmin > 0 else None), "full"

    # Если разряд (на батарее или выход > входа)
    if on_batt or out > inp + 5:
        tmin = m.get("time_to_empty_min") or 0
        if (not tmin or tmin <= 0) and fallback and soc is not None and out > inp:
            net = out - inp
            rem_wh = max(0.0, battery_wh * soc / 100.0)
            tmin = int(round(rem_wh / net * 60)) if net > 0 else 0
        return (tmin if tmin and tmin > 0 else None), "empty"

    # В буфере от сети с нагрузкой — покажем расчётный запас при отключении света
    tmin = m.get("time_to_empty_min") or 0
    if (not tmin or tmin <= 0) and fallback and soc is not None and out > 5:
        rem_wh = max(0.0, battery_wh * soc / 100.0)
        tmin = int(round(rem_wh / out * 60))
    return (tmin if tmin and tmin > 0 else None), "standby"


def fmt_minutes(mins, style="long", lang=None):
    return i18n.fmt_duration(mins, style=style, lang=lang)


def compute_outage_stats(events):
    """Агрегированная статистика отключений по истории событий."""
    outages = 0
    durations_sec = []
    min_soc = None
    last_start = None
    # События в history хранятся от новых к старым — идём в хронологическом порядке
    for ev in reversed(events or []):
        t = ev.get("type")
        soc = ev.get("soc")
        if isinstance(soc, (int, float)):
            if min_soc is None or soc < min_soc:
                min_soc = soc
        if t == "outage_start":
            outages += 1
            last_start = ev.get("epoch")
        elif t == "outage_end":
            dur = ev.get("duration_sec")
            if dur is not None:
                durations_sec.append(int(dur))
            elif last_start and ev.get("epoch"):
                durations_sec.append(max(0, int(ev["epoch"] - last_start)))
            last_start = None
    total_sec = sum(durations_sec)
    max_sec = max(durations_sec) if durations_sec else 0
    return {
        "count": outages,
        "total_min": total_sec // 60,
        "max_min": max_sec // 60,
        "min_soc": min_soc,
    }


# ---------------- Счётчик энергии (кВт·ч) и тепловая карта отключений ----------------
def current_tariff_rate(cfg, hour_0_23):
    day_rate = float(cfg.get("tariff_day", 0.0) or 0.0)
    if not cfg.get("tariff_night_enabled", False):
        return day_rate
    night_rate = float(cfg.get("tariff_night", day_rate) or 0.0)
    ns = int(cfg.get("night_start_hour", 23)) % 24
    ne = int(cfg.get("night_end_hour", 7)) % 24
    if ns < ne:
        is_night = (ns <= hour_0_23 < ne)
    else:
        is_night = (hour_0_23 >= ns or hour_0_23 < ne)
    return night_rate if is_night else day_rate


class EnergyTracker:
    """
    Накапливает кВт·ч (выход нагрузки, вход из сети, вход от солнца/DC, разряд в блэкаут,
    стоимость по дневному/ночному тарифу) и поминутную карту наличия/отсутствия света 24xN дней.
    Хранит данные в %APPDATA%\\BrightEMSMonitor\\energy.json.
    """
    def __init__(self, history_events=None):
        self.data = {"daily": {}, "heatmap": {}, "backfilled": False}
        self._last_ts = None
        self._last_m = None
        self._last_save_ts = 0.0
        self.load()
        if history_events and not self.data.get("backfilled"):
            self._backfill_from_history(history_events)

    def load(self):
        try:
            with open(ENERGY_PATH, encoding="utf-8") as f:
                raw = json.load(f)
                if isinstance(raw, dict):
                    self.data["daily"] = raw.get("daily") if isinstance(raw.get("daily"), dict) else {}
                    self.data["heatmap"] = raw.get("heatmap") if isinstance(raw.get("heatmap"), dict) else {}
                    self.data["backfilled"] = bool(raw.get("backfilled", False))
        except Exception:
            pass

    def flush(self):
        try:
            with open(ENERGY_PATH, "w", encoding="utf-8") as f:
                json.dump(self.data, f, ensure_ascii=False, indent=2)
            self._last_save_ts = time.time()
        except Exception:
            pass

    def reset_all(self):
        self.data = {"daily": {}, "heatmap": {}, "backfilled": True}
        self._last_ts = None
        self._last_m = None
        self.flush()

    def _ensure_day(self, day_str):
        d = self.data["daily"].setdefault(day_str, {
            "out_kwh": 0.0,
            "grid_kwh": 0.0,
            "pv_kwh": 0.0,
            "batt_kwh": 0.0,
            "cost": 0.0,
        })
        hm = self.data["heatmap"].setdefault(day_str, {
            "mon": [0.0] * 24,
            "out": [0.0] * 24,
        })
        if len(hm.get("mon", [])) != 24:
            hm["mon"] = [0.0] * 24
        if len(hm.get("out", [])) != 24:
            hm["out"] = [0.0] * 24
        return d, hm

    def _backfill_from_history(self, events):
        """Восстанавливает прошлые интервалы отключений света из history.json на тепловую карту."""
        start_dt = None
        for ev in reversed(events or []):
            t = ev.get("type")
            ts_s = ev.get("ts")
            try:
                dt = datetime.datetime.fromisoformat(ts_s) if ts_s else None
            except Exception:
                dt = None
            if t == "outage_start" and dt:
                start_dt = dt
            elif t == "outage_end" and dt:
                dur = ev.get("duration_sec")
                s_dt = start_dt or (dt - datetime.timedelta(seconds=int(dur)) if dur else None)
                if s_dt and s_dt < dt and (dt - s_dt).total_seconds() <= 7 * 86400:
                    self._add_outage_span(s_dt, dt)
                start_dt = None
        self.data["backfilled"] = True
        self.flush()

    def _add_outage_span(self, dt_start, dt_end):
        cur = dt_start
        while cur < dt_end:
            next_hour = cur.replace(minute=0, second=0, microsecond=0) + datetime.timedelta(hours=1)
            seg_end = min(dt_end, next_hour)
            mins = max(0.0, (seg_end - cur).total_seconds() / 60.0)
            day_s = cur.strftime("%Y-%m-%d")
            _, hm = self._ensure_day(day_s)
            h = cur.hour
            hm["out"][h] = round(min(60.0, hm["out"][h] + mins), 2)
            hm["mon"][h] = round(max(hm["mon"][h], hm["out"][h]), 2)
            cur = seg_end

    def feed(self, m, cfg, now_ts=None):
        if not m:
            return
        now = float(now_ts if now_ts is not None else time.time())
        if self._last_ts is None or self._last_m is None:
            self._last_ts = now
            self._last_m = m
            return

        dt = now - self._last_ts
        prev_m = self._last_m
        self._last_ts = now
        self._last_m = m

        # Игнорируем слишком длинные разрывы (сон/гибернация ПК > 5 мин)
        max_gap = max(300.0, float(cfg.get("poll_interval", 10)) * 8.0)
        if dt <= 0.2 or dt > max_gap:
            return

        now_dt = datetime.datetime.fromtimestamp(now)
        day_s = now_dt.strftime("%Y-%m-%d")
        hour = now_dt.hour
        d, hm = self._ensure_day(day_s)

        dt_h = dt / 3600.0
        dt_m = dt / 60.0

        # Средняя мощность на шаге (метод трапеций)
        out_w = 0.5 * ((prev_m.get("output_power_total") or 0.0) + (m.get("output_power_total") or 0.0))
        grid_w = 0.5 * ((prev_m.get("ac_input_power") or 0.0) + (m.get("ac_input_power") or 0.0))
        pv_prev = (prev_m.get("dc_input_power") or 0.0) + (prev_m.get("usbc_input_power") or 0.0)
        pv_cur = (m.get("dc_input_power") or 0.0) + (m.get("usbc_input_power") or 0.0)
        pv_w = 0.5 * (pv_prev + pv_cur)

        st = m.get("state", {})
        on_batt = (st.get("grid_connected", True) is False)

        out_dkwh = max(0.0, out_w * dt_h / 1000.0)
        grid_dkwh = max(0.0, grid_w * dt_h / 1000.0)
        pv_dkwh = max(0.0, pv_w * dt_h / 1000.0)
        batt_dkwh = out_dkwh if on_batt else 0.0
        rate = current_tariff_rate(cfg, hour)

        d["out_kwh"] = round(d["out_kwh"] + out_dkwh, 6)
        d["grid_kwh"] = round(d["grid_kwh"] + grid_dkwh, 6)
        d["pv_kwh"] = round(d["pv_kwh"] + pv_dkwh, 6)
        d["batt_kwh"] = round(d["batt_kwh"] + batt_dkwh, 6)
        d["cost"] = round(d["cost"] + grid_dkwh * rate, 4)

        hm["mon"][hour] = round(min(60.0, hm["mon"][hour] + dt_m), 2)
        if on_batt:
            hm["out"][hour] = round(min(60.0, hm["out"][hour] + dt_m), 2)

        if now - self._last_save_ts >= 45.0:
            self.flush()

    def summary(self, cfg):
        today = datetime.date.today()
        buckets = {
            "today": {"out_kwh": 0.0, "grid_kwh": 0.0, "pv_kwh": 0.0, "batt_kwh": 0.0, "cost": 0.0},
            "week":  {"out_kwh": 0.0, "grid_kwh": 0.0, "pv_kwh": 0.0, "batt_kwh": 0.0, "cost": 0.0},
            "month": {"out_kwh": 0.0, "grid_kwh": 0.0, "pv_kwh": 0.0, "batt_kwh": 0.0, "cost": 0.0},
            "all":   {"out_kwh": 0.0, "grid_kwh": 0.0, "pv_kwh": 0.0, "batt_kwh": 0.0, "cost": 0.0},
        }
        for day_s, vals in self.data.get("daily", {}).items():
            try:
                dt = datetime.date.fromisoformat(day_s)
            except Exception:
                continue
            age = (today - dt).days
            targets = ["all"]
            if age == 0:
                targets.append("today")
            if 0 <= age < 7:
                targets.append("week")
            if 0 <= age < 30:
                targets.append("month")
            for t in targets:
                for k in ("out_kwh", "grid_kwh", "pv_kwh", "batt_kwh", "cost"):
                    buckets[t][k] += float(vals.get(k, 0.0) or 0.0)

        last_14 = []
        for i in range(13, -1, -1):
            d_obj = today - datetime.timedelta(days=i)
            ds = d_obj.strftime("%Y-%m-%d")
            vals = self.data.get("daily", {}).get(ds, {})
            last_14.append((
                d_obj.strftime("%d.%m"),
                float(vals.get("out_kwh", 0.0) or 0.0),
                float(vals.get("grid_kwh", 0.0) or 0.0),
                float(vals.get("pv_kwh", 0.0) or 0.0),
            ))

        day_rate = float(cfg.get("tariff_day", 0.0) or 0.0)
        buckets["pv_saved_month"] = buckets["month"]["pv_kwh"] * day_rate
        buckets["last_14"] = last_14
        return buckets

    def heatmap_matrix(self, days=14, lang=None):
        """
        Возвращает (rows, hourly_prob_pct), где:
        rows = список (label_str, date_iso, is_weekend, mon_list_24, out_list_24) от новых дней к старым;
        hourly_prob_pct = список из 24 чисел (средний % времени без света по каждому часу суток).
        """
        l = lang or i18n.get_lang()
        weekdays = i18n.WEEKDAYS.get(l, i18n.WEEKDAYS["uk"])
        today = datetime.date.today()
        rows = []
        hour_out_sum = [0.0] * 24
        hour_mon_sum = [0.0] * 24

        for i in range(days):
            d_obj = today - datetime.timedelta(days=i)
            ds = d_obj.strftime("%Y-%m-%d")
            hm = self.data.get("heatmap", {}).get(ds, {})
            mon = list(hm.get("mon", [0.0] * 24))
            out = list(hm.get("out", [0.0] * 24))
            if len(mon) != 24:
                mon = [0.0] * 24
            if len(out) != 24:
                out = [0.0] * 24
            for h in range(24):
                hour_out_sum[h] += out[h]
                hour_mon_sum[h] += max(mon[h], out[h])
            wd = d_obj.weekday()
            lbl = f"{weekdays[wd]} {d_obj.strftime('%d.%m')}"
            rows.append((lbl, ds, wd >= 5, mon, out))

        hourly_pct = []
        for h in range(24):
            if hour_mon_sum[h] > 5.0:
                hourly_pct.append(min(100, int(round(100.0 * hour_out_sum[h] / hour_mon_sum[h]))))
            else:
                hourly_pct.append(0)
        return rows, hourly_pct


def build_frame(regs, start=0):
    count = len(regs)
    head = bytes([0x11, 0x04, (start >> 8) & 0xFF, start & 0xFF,
                  (count >> 8) & 0xFF, count & 0xFF])
    data = b"".join(bytes([(v >> 8) & 0xFF, v & 0xFF]) for v in regs)
    c = crc16(head + data)
    return head + data + bytes([c & 0xFF, (c >> 8) & 0xFF])


if __name__ == "__main__":
    regs = [0] * 80
    regs[56] = 938
    regs[39] = 408
    regs[20] = 408
    regs[18] = 2299
    regs[19] = 500
    regs[59] = 471
    regs[41] = (1 << (27 - 16))
    fr = build_frame(regs)
    parsed = parse_frame(fr)
    dec = decode(*parsed)
    assert dec["soc"] == 93.8 and dec["output_power_total"] == 408
    assert make_sign(1796807654915, "000000000000000000000000")[:8] is not None
    print("core v2 self-test OK:", dec)
