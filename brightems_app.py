# -*- coding: utf-8 -*-
"""
brightems_app.py (v2.2) — BrightEMS Monitor v2 з повною локалізацією (UK за замовчуванням / RU / EN):
  • Авто-вхід + Хмарний MQTT + Резервний локальний канал Bluetooth LE (BLE) без інтернету
  • Віджет на панелі завдань біля трею (% заряду + залишок часу)
  • Сповіщення Windows при 20% / 10% заряду, зникненні та відновленні світла + екранний тост + звук
  • Лічильник електроенергії (кВт·год) та тарифів (День / Ніч)
  • Календар — теплова карта відключень світла (14 днів × 24 години)
"""
import sys
import os
import csv
import time
import uuid
import ssl
import asyncio
import datetime
import threading

try:
    import winsound
except ImportError:
    winsound = None

import paho.mqtt.client as mqtt
from PySide6.QtCore import Qt, QObject, Signal, QTimer, QUrl
from PySide6.QtGui import QColor, QAction, QIcon, QDesktopServices
from PySide6.QtWidgets import (
    QApplication, QWidget, QMainWindow, QLabel, QVBoxLayout, QHBoxLayout,
    QGridLayout, QPushButton, QSystemTrayIcon, QMenu, QDialog, QFormLayout,
    QLineEdit, QComboBox, QCheckBox, QSpinBox, QDoubleSpinBox, QTabWidget,
    QListWidget, QFrame, QListWidgetItem, QFileDialog, QMessageBox
)

import brightems_i18n as i18n
from brightems_i18n import tr
import brightems_core as core
import brightems_ble as ble
from brightems_widgets import (
    THEMES, get_theme, get_accent,
    make_tray_icon, make_time_tray_icon,
    TaskbarPill, PopupToast, SocGauge, PortBadge, PowerChart,
    DailyEnergyChart, OutageHeatmapWidget
)


# ----------------------------------------------------------------------------
#  Звукові сповіщення Windows
# ----------------------------------------------------------------------------
def play_alert_sound(kind="warning"):
    if winsound is None:
        return
    try:
        if kind == "critical":
            winsound.MessageBeep(winsound.MB_ICONHAND)
        elif kind == "warning":
            winsound.MessageBeep(winsound.MB_ICONEXCLAMATION)
        else:
            winsound.MessageBeep(winsound.MB_ICONASTERISK)
    except Exception:
        pass


# ----------------------------------------------------------------------------
#  Гібридний фоновий монітор: Хмара (MQTT) + Резервний Bluetooth (BLE)
# ----------------------------------------------------------------------------
class Monitor(QObject):
    updated = Signal(dict)              # декодовані метрики
    status = Signal(str, bool, str)     # (текст, online_bool, channel: 'cloud'|'ble')
    device_info = Signal(dict)          # метадані станції
    event = Signal(dict)                # подія
    error = Signal(str)
    log_line = Signal(str, str)         # (HH:MM:SS, msg)

    def __init__(self, cfg):
        super().__init__()
        core.set_log_listener(self.log_line.emit)
        self.cfg = cfg
        self._client = None
        self._token = None
        self._host = cfg.get("host", core.DEFAULT_HOST)
        self._exp = 0
        self._mac = (cfg.get("mac") or "").replace(":", "").replace("-", "").upper()
        self._session = None
        self._stop = False
        self._auth_failed = False
        self._active_channel = "cloud"
        self._ble_trigger_poll = False
        self._thread = None
        self._prev_grid = None
        self._low_notified = False
        self._crit_notified_ts = 0
        self._full_notified = False
        self._high_load_notified = False
        self._last = {}
        self._last_frame_ts = 0
        self._got_frame = False
        self._station_cloud_online = True

    def _ensure_session(self):
        mode = self.cfg.get("auth_mode", "email")
        if mode == "email":
            self._session = core.login(self.cfg.get("email", ""), self.cfg.get("password", ""))
        elif mode == "session":
            self._session = self.cfg.get("session_token", "")
        else:
            self._session = None

    def _get_access(self):
        if self.cfg.get("auth_mode") == "access":
            tok = self.cfg.get("access_token", "")
            if not tok:
                raise RuntimeError(tr("err_no_access"))
            return tok, self.cfg.get("host", core.DEFAULT_HOST)
        if not self._session:
            self._ensure_session()
        try:
            return core.get_access_token(self._session)
        except Exception:
            if self.cfg.get("auth_mode") == "email":
                self._ensure_session()
                return core.get_access_token(self._session)
            raise

    def _resolve_device(self):
        devs = []
        if self._session:
            try:
                devs = core.get_devices_info(self._session)
            except Exception as e:
                core.log(f"get_devices error: {e}")
        if not self._mac and devs:
            self._mac = devs[0]["mac"]
            if not self.cfg.get("mac"):
                self.cfg["mac"] = self._mac
                try:
                    core.save_config(self.cfg)
                except Exception:
                    pass
        chosen = None
        for d in devs:
            if d["mac"] == self._mac:
                chosen = d
                break
        if not chosen and self._mac:
            chosen = {"mac": self._mac, "name": self.cfg.get("station_name") or "Fossibot F3600 Pro", "product": ""}
        if chosen:
            if chosen.get("mqtt_state") is not None:
                self._station_cloud_online = bool(chosen.get("mqtt_state"))
                if not self._station_cloud_online:
                    core.log(f"station {self._mac} is OFFLINE in cloud (mqtt_state=0)")
            self.device_info.emit(chosen)

    def _connect_cloud(self):
        c_cfg = self.cfg
        self._active_channel = "cloud"
        self._auth_failed = False
        self._got_frame = False
        core.log(
            f"--- cloud connect: mode={c_cfg.get('auth_mode')} conn={c_cfg.get('connection_mode')} "
            f"mac={self._mac or '<auto>'}"
        )
        self._token, cloud_host = self._get_access()
        self._host = c_cfg.get("host") or cloud_host or core.DEFAULT_HOST
        self._exp = core.jwt_exp(self._token) or (time.time() + 3 * 86400)
        self._resolve_device()
        if not self._mac:
            raise RuntimeError(tr("err_no_mac"))

        transport = c_cfg.get("transport", "websockets")
        # Важно: EMQX Sydpower требует префикс client_ (12 hex); app_* банится через 1 сек!
        cid = "client_" + uuid.uuid4().hex[:12]
        try:
            client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=cid, transport=transport)
        except Exception:
            client = mqtt.Client(client_id=cid, transport=transport)

        if transport == "websockets":
            client.ws_set_options(path=c_cfg.get("ws_path", "/mqtt"))
        if c_cfg.get("tls", True):
            client.tls_set(cert_reqs=ssl.CERT_NONE)
            client.tls_insecure_set(True)

        client.username_pw_set(self._token, "")
        client.on_connect = self._on_connect
        client.on_disconnect = self._on_disconnect
        client.on_message = self._on_message
        client.reconnect_delay_set(min_delay=2, max_delay=30)
        self._client = client

        core.log(f"mqtt connect {self._host}:{c_cfg.get('port', 8084)} ({transport}) mac={self._mac}")
        self.status.emit(tr("st_conn_cloud"), False, "cloud")
        client.connect(self._host, int(c_cfg.get("port", 8084)), keepalive=30)
        client.loop_start()

    def _on_connect(self, c, _u, _f, rc, *_a):
        if self._stop:
            return
        rc_val = getattr(rc, "value", rc)
        rc_str = str(rc)
        if rc_val != 0:
            core.log(f"mqtt CONNACK rc={rc_str} (rejected)")
            self.status.emit(tr("st_broker_deny", rc=rc_str), False, "cloud")
            if self.cfg.get("auto_reauth", True) and (
                "authorized" in rc_str.lower() or rc_val in (4, 5, 134, 135)
            ):
                self._auth_failed = True
            return

        core.log(f"mqtt connected OK, subscribe {self._mac}/*")
        for sub in ("device/response/client/+", "device/response/state"):
            c.subscribe(f"{self._mac}/{sub}", 0)
        if not self._station_cloud_online:
            self.status.emit(tr("st_station_off"), False, "cloud")
        else:
            self.status.emit(tr("st_online_cloud"), True, "cloud")
        self.force_poll()

    def _on_disconnect(self, _c, _u, *a):
        if self._stop:
            return
        rc_str = " · ".join(str(x) for x in a if x is not None and not isinstance(x, dict))
        if "authorized" in rc_str.lower() and self.cfg.get("auto_reauth", True):
            self._auth_failed = True
        if self._active_channel == "cloud":
            self.status.emit(tr("st_reconnecting"), False, "cloud")

    def force_poll(self):
        if self._active_channel == "ble":
            self._ble_trigger_poll = True
            return
        if self._client and self._mac:
            try:
                self._client.publish(f"{self._mac}/client/request/data", core.read_request(be_crc=True))
            except Exception:
                pass

    def _handle_decoded_metrics(self, m, source_label="cloud"):
        self._last_frame_ts = time.time()
        if not self._got_frame:
            self._got_frame = True
            core.log(
                f"first frame ({source_label}) OK: SOC={m.get('soc')}% "
                f"out={m.get('output_power_total')}W in={m.get('input_power_total')}W"
            )
        self._last = m
        lbl = tr("st_online_ble") if source_label == "ble" else tr("st_online_cloud")
        self.status.emit(lbl, True, source_label)
        self._detect_events(m)
        self.updated.emit(m)

    def _on_message(self, _c, _u, msg):
        if msg.topic.endswith("/device/response/state"):
            b = msg.payload[:1]
            if b == b"0":
                self._station_cloud_online = False
                core.log("station state=0 (offline in cloud)")
                self.status.emit(tr("st_station_off"), False, "cloud")
            elif b == b"1":
                self._station_cloud_online = True
                core.log("station state=1 (online in cloud)")
                self.status.emit(tr("st_online_cloud"), True, "cloud")
            return

        if len(msg.payload) <= 9:
            return

        fr = core.parse_frame(msg.payload)
        if not fr:
            return

        m = core.decode(*fr)
        is_retained = bool(getattr(msg, "retain", False))
        if is_retained:
            # Retained-кадр на брокере может быть старым (до отключения Wi-Fi/света).
            # Не засчитываем его как свежий ответ в _last_frame_ts и не портим счётчик/события,
            # если станция офлайн в облаке (mqtt_state=0).
            if not self._station_cloud_online:
                core.log(
                    f"retained frame ignored as stale (station mqtt_state=0): "
                    f"SOC={m.get('soc')}% out={m.get('output_power_total')}W"
                )
                self.status.emit(tr("st_station_off"), False, "cloud")
                return
            m["_retained"] = True
            self._last = m
            self.updated.emit(m)
            return

        self._station_cloud_online = True
        self._handle_decoded_metrics(m, "cloud")

    def _detect_events(self, m):
        st = m.get("state", {})
        grid = st.get("grid_connected")
        now_iso = datetime.datetime.now().isoformat(timespec="seconds")
        now_ep = time.time()
        soc = m.get("soc")
        out_w = m.get("output_power_total") or 0

        if grid is not None:
            if self._prev_grid is True and grid is False:
                self.event.emit({
                    "type": "outage_start", "ts": now_iso, "epoch": now_ep,
                    "soc": soc, "load": out_w
                })
            elif self._prev_grid is False and grid is True:
                self.event.emit({
                    "type": "outage_end", "ts": now_iso, "epoch": now_ep,
                    "soc": soc, "load": out_w
                })
            self._prev_grid = grid

        if soc is not None:
            low_thr = int(self.cfg.get("low_soc_threshold", 20))
            crit_thr = int(self.cfg.get("crit_soc_threshold", 10))
            full_thr = int(self.cfg.get("full_soc_threshold", 100))

            if soc <= crit_thr:
                rep_min = int(self.cfg.get("crit_repeat_min", 5))
                should_fire = (self._crit_notified_ts == 0) or (
                    rep_min > 0 and (now_ep - self._crit_notified_ts) >= rep_min * 60 and grid is False
                )
                if should_fire:
                    self._crit_notified_ts = now_ep
                    self._low_notified = True
                    self.event.emit({
                        "type": "crit_soc", "ts": now_iso, "epoch": now_ep,
                        "soc": soc, "load": out_w
                    })
            else:
                if soc > crit_thr + 2:
                    self._crit_notified_ts = 0
                if soc <= low_thr and not self._low_notified:
                    self._low_notified = True
                    self.event.emit({
                        "type": "low_soc", "ts": now_iso, "epoch": now_ep,
                        "soc": soc, "load": out_w
                    })
                elif soc > low_thr + 3:
                    self._low_notified = False

            if soc >= full_thr and not self._full_notified:
                self._full_notified = True
                if (m.get("input_power_total") or 0) > 0 or self._prev_grid is not None:
                    self.event.emit({
                        "type": "full_soc", "ts": now_iso, "epoch": now_ep, "soc": soc
                    })
            elif soc < full_thr - 3:
                self._full_notified = False

        hi_w = int(self.cfg.get("high_load_threshold", 3000))
        if out_w >= hi_w and not self._high_load_notified:
            self._high_load_notified = True
            self.event.emit({
                "type": "high_load", "ts": now_iso, "epoch": now_ep,
                "soc": soc, "load": out_w
            })
        elif out_w < hi_w * 0.85:
            self._high_load_notified = False

    def start(self):
        self._stop = False
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def _shutdown_client(self):
        if self._client:
            try:
                self._client.loop_stop()
                self._client.disconnect()
            except Exception:
                pass
            self._client = None

    def _cloud_probe_ok(self):
        try:
            if self.cfg.get("auth_mode") == "access":
                return bool(self.cfg.get("access_token"))
            tok = core.login(self.cfg.get("email", ""), self.cfg.get("password", ""))
            self._session = tok
            return True
        except Exception:
            return False

    def _run_ble_session(self, as_fallback=False):
        if not ble.BLE_AVAILABLE:
            raise RuntimeError(tr("ble_missing"))

        self._active_channel = "ble"
        self._got_frame = False
        core.log(f"--- BLE start ({'fallback' if as_fallback else 'direct'}) target_mac={self._mac or '<auto>'} ---")

        async def _ble_coro():
            sess = ble.BleStationSession(
                on_frame_cb=lambda m: self._handle_decoded_metrics(m, "ble"),
                on_status_cb=lambda txt, ok: self.status.emit(txt, ok, "ble"),
            )
            try:
                await sess.connect(
                    target_wifi_mac=self._mac,
                    pinned_ble_mac=self.cfg.get("ble_address", ""),
                    scan_timeout=4.5,
                )
                if sess.connected_address:
                    self.device_info.emit({
                        "mac": self._mac or sess.connected_address,
                        "name": self.cfg.get("station_name") or "Fossibot (Bluetooth)",
                        "product": f"BLE {sess.connected_address}",
                    })

                ble_interval = max(2, int(self.cfg.get("ble_poll_interval", 5)))
                retry_cloud_sec = max(60, int(self.cfg.get("cloud_retry_min", 3)) * 60)
                started_ble = time.time()
                missed = 0

                while not self._stop and sess.is_connected:
                    ok = await sess.poll_once()
                    if not ok:
                        missed += 1
                        if missed >= 4:
                            core.log("BLE: 4 missed polls, reconnecting…")
                            break
                    else:
                        missed = 0

                    if as_fallback and (time.time() - started_ble >= retry_cloud_sec):
                        core.log("BLE fallback: probing cloud connectivity…")
                        if self._cloud_probe_ok():
                            core.log("Cloud restored — switching back to MQTT!")
                            break
                        started_ble = time.time()

                    self._ble_trigger_poll = False
                    for _ in range(ble_interval * 5):
                        if self._stop or self._ble_trigger_poll:
                            break
                        await asyncio.sleep(0.2)
            finally:
                await sess.close()

        asyncio.run(_ble_coro())

    def _run(self):
        while not self._stop:
            conn_mode = self.cfg.get("connection_mode", "auto_fallback")

            if conn_mode == "ble_only":
                try:
                    self._run_ble_session(as_fallback=False)
                except Exception as e:
                    core.log(f"BLE error: {e}")
                    self.error.emit(f"Bluetooth: {e}")
                    for _ in range(6):
                        if self._stop:
                            return
                        time.sleep(1)
                continue

            self._last_frame_ts = 0
            cloud_start_ts = time.time()
            try:
                self._connect_cloud()
            except Exception as e:
                core.log(f"cloud connect error: {e}")
                if conn_mode == "auto_fallback" and ble.BLE_AVAILABLE:
                    core.log("Cloud unavailable — switching to Bluetooth (BLE) fallback…")
                    self.status.emit(tr("st_cloud_to_ble"), False, "ble")
                    try:
                        self._run_ble_session(as_fallback=True)
                        continue
                    except Exception as ble_err:
                        core.log(f"BLE fallback error: {ble_err}")
                        self.error.emit(tr("err_no_both", c=e, b=ble_err))
                else:
                    self.error.emit(str(e))

                for _ in range(10):
                    if self._stop:
                        return
                    time.sleep(1)
                continue

            interval = max(3, int(self.cfg.get("poll_interval", 10)))
            stale_lim = max(20, int(self.cfg.get("stale_timeout", 60)))

            switch_to_ble = False
            while not self._stop:
                for _ in range(interval):
                    if self._stop or self._auth_failed:
                        break
                    time.sleep(1)
                if self._stop:
                    break

                if self._auth_failed:
                    core.log("mqtt auth rejected — pausing 4s and refreshing access_token…")
                    self.status.emit(tr("st_refresh_mqtt"), False, "cloud")
                    self._shutdown_client()
                    for _ in range(4):
                        if self._stop:
                            return
                        time.sleep(1)
                    break

                if time.time() > self._exp - 300:
                    core.log("access_token expiring — refreshing…")
                    self.status.emit(tr("st_refresh_tok"), False, "cloud")
                    self._shutdown_client()
                    break

                ref_ts = self._last_frame_ts or cloud_start_ts
                if time.time() - ref_ts > stale_lim:
                    if conn_mode == "auto_fallback" and ble.BLE_AVAILABLE:
                        core.log(f"Cloud silent >{stale_lim}s — switching to Bluetooth fallback!")
                        self._shutdown_client()
                        switch_to_ble = True
                        break
                    self.status.emit(tr("st_wait_station"), False, "cloud")

                self.force_poll()

            if switch_to_ble and not self._stop:
                try:
                    self._run_ble_session(as_fallback=True)
                except Exception as ble_err:
                    core.log(f"BLE fallback error: {ble_err}")

    def stop(self):
        self._stop = True
        self._shutdown_client()


# ----------------------------------------------------------------------------
#  Автозапуск Windows
# ----------------------------------------------------------------------------
def launch_command():
    if getattr(sys, "frozen", False):
        return f'"{sys.executable}"'
    pyw = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
    exe = pyw if os.path.exists(pyw) else sys.executable
    main_py = os.path.join(os.path.dirname(os.path.abspath(__file__)), "main.py")
    return f'"{exe}" "{main_py}"'


def set_autostart(enable):
    if sys.platform != "win32":
        return
    try:
        import winreg
        key = winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Run",
            0, winreg.KEY_SET_VALUE
        )
        if enable:
            winreg.SetValueEx(key, "BrightEMSMonitorV2", 0, winreg.REG_SZ, launch_command())
        else:
            for name in ("BrightEMSMonitorV2", "BrightEMSMonitor"):
                try:
                    winreg.DeleteValue(key, name)
                except FileNotFoundError:
                    pass
        winreg.CloseKey(key)
    except Exception:
        pass


# ----------------------------------------------------------------------------
#  Повний діалог налаштувань v2 (6 вкладок, локалізований UK / RU / EN)
# ----------------------------------------------------------------------------
class SettingsDialog(QDialog):
    test_notification_requested = Signal(int)
    clear_history_requested = Signal()
    reset_energy_requested = Signal()
    export_csv_requested = Signal()

    def __init__(self, cfg, parent=None):
        super().__init__(parent)
        self.cfg = dict(cfg)
        self.setWindowTitle(tr("dlg_title"))
        self.setMinimumSize(630, 570)

        tabs = QTabWidget()
        tabs.addTab(self._tab_account(), tr("stab_account"))
        tabs.addTab(self._tab_connection(), tr("stab_conn"))
        tabs.addTab(self._tab_taskbar(), tr("stab_taskbar"))
        tabs.addTab(self._tab_notify(), tr("stab_notify"))
        tabs.addTab(self._tab_energy(), tr("stab_energy"))
        tabs.addTab(self._tab_interface(), tr("stab_ui"))

        save = QPushButton(tr("btn_save"))
        save.setObjectName("primary")
        save.clicked.connect(self.accept)
        cancel = QPushButton(tr("btn_cancel"))
        cancel.clicked.connect(self.reject)

        btns = QHBoxLayout()
        btns.addStretch(1)
        btns.addWidget(cancel)
        btns.addWidget(save)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 14, 16, 14)
        lay.setSpacing(12)
        lay.addWidget(tabs, 1)
        lay.addLayout(btns)

    def _tab_account(self):
        w = QWidget()
        f = QFormLayout(w)
        f.setSpacing(10)

        self.mode = QComboBox()
        self.mode.addItem(tr("auth_email_opt"), "email")
        self.mode.addItem(tr("auth_sess_opt"), "session")
        self.mode.addItem(tr("auth_acc_opt"), "access")
        self.mode.setCurrentIndex(max(0, self.mode.findData(self.cfg.get("auth_mode", "email"))))

        self.email = QLineEdit(self.cfg.get("email", ""))
        self.email.setPlaceholderText("user@example.com")

        pwd_row = QHBoxLayout()
        self.password = QLineEdit(self.cfg.get("password", ""))
        self.password.setEchoMode(QLineEdit.Password)
        btn_eye = QPushButton("👁")
        btn_eye.setFixedWidth(38)
        btn_eye.setCheckable(True)
        btn_eye.toggled.connect(
            lambda on: self.password.setEchoMode(QLineEdit.Normal if on else QLineEdit.Password)
        )
        pwd_row.addWidget(self.password, 1)
        pwd_row.addWidget(btn_eye)

        self.btn_check_login = QPushButton(tr("btn_check_login"))
        self.btn_check_login.clicked.connect(self._on_check_login)
        self.lbl_login_res = QLabel("")
        self.lbl_login_res.setObjectName("hint")

        self.mac = QLineEdit(self.cfg.get("mac", ""))
        self.mac.setPlaceholderText(tr("ph_mac"))

        self.station_name = QLineEdit(self.cfg.get("station_name", ""))
        self.station_name.setPlaceholderText(tr("ph_st_name"))

        self.battery_wh = QSpinBox()
        self.battery_wh.setRange(200, 50000)
        self.battery_wh.setSingleStep(100)
        self.battery_wh.setSuffix(" " + tr("unit_wh"))
        self.battery_wh.setValue(int(self.cfg.get("battery_wh", 3840)))

        self.session_token = QLineEdit(self.cfg.get("session_token", ""))
        self.session_token.setPlaceholderText(tr("ph_optional"))
        self.access_token = QLineEdit(self.cfg.get("access_token", ""))
        self.access_token.setPlaceholderText(tr("ph_optional"))

        f.addRow(tr("lbl_auth_mode"), self.mode)
        f.addRow(tr("lbl_email"), self.email)
        f.addRow(tr("lbl_pwd"), pwd_row)
        f.addRow("", self.btn_check_login)
        f.addRow("", self.lbl_login_res)
        f.addRow(tr("lbl_wifi_mac"), self.mac)
        f.addRow(tr("lbl_st_name"), self.station_name)
        f.addRow(tr("lbl_batt_wh"), self.battery_wh)
        f.addRow("Session token:", self.session_token)
        f.addRow("Access token:", self.access_token)

        hint = QLabel(tr("hint_account"))
        hint.setObjectName("hint")
        hint.setWordWrap(True)
        f.addRow(hint)
        return w

    def _on_check_login(self):
        em = self.email.text().strip()
        pw = self.password.text()
        self.lbl_login_res.setText(tr("login_checking"))
        QApplication.processEvents()
        try:
            tok = core.login(em, pw)
            devs = core.get_devices_info(tok)
            if devs:
                d = devs[0]
                if not self.mac.text().strip():
                    self.mac.setText(d["mac"])
                if not self.station_name.text().strip() and d.get("name"):
                    self.station_name.setText(d["name"])
                self.lbl_login_res.setText(
                    tr("login_ok_found", name=d["name"], mac=core.format_mac(d["mac"]))
                )
            else:
                self.lbl_login_res.setText(tr("login_ok_empty"))
        except Exception as e:
            self.lbl_login_res.setText(f"❌ {e}")

    def _tab_connection(self):
        w = QWidget()
        f = QFormLayout(w)
        f.setSpacing(9)

        self.conn_mode = QComboBox()
        self.conn_mode.addItem(tr("conn_opt_auto"), "auto_fallback")
        self.conn_mode.addItem(tr("conn_opt_ble"), "ble_only")
        self.conn_mode.addItem(tr("conn_opt_cloud"), "cloud_only")
        self.conn_mode.setCurrentIndex(
            max(0, self.conn_mode.findData(self.cfg.get("connection_mode", "auto_fallback")))
        )

        ble_row = QHBoxLayout()
        self.ble_addr = QLineEdit(self.cfg.get("ble_address", ""))
        self.ble_addr.setPlaceholderText(tr("ph_ble_addr"))
        btn_ble_scan = QPushButton(tr("btn_ble_scan"))
        btn_ble_scan.clicked.connect(self._on_scan_ble)
        ble_row.addWidget(self.ble_addr, 1)
        ble_row.addWidget(btn_ble_scan)

        self.ble_combo = QComboBox()
        self.ble_combo.setVisible(False)
        self.ble_combo.activated.connect(self._on_pick_ble_device)

        self.lbl_ble_status = QLabel(tr("ble_ready") if ble.BLE_AVAILABLE else tr("ble_missing"))
        self.lbl_ble_status.setObjectName("hint")

        ble_timers = QHBoxLayout()
        self.ble_poll = QSpinBox()
        self.ble_poll.setRange(2, 300)
        self.ble_poll.setSuffix(tr("sfx_ble_poll"))
        self.ble_poll.setValue(int(self.cfg.get("ble_poll_interval", 5)))
        self.cloud_retry = QSpinBox()
        self.cloud_retry.setRange(1, 60)
        self.cloud_retry.setSuffix(tr("sfx_cloud_ret"))
        self.cloud_retry.setValue(int(self.cfg.get("cloud_retry_min", 3)))
        ble_timers.addWidget(self.ble_poll)
        ble_timers.addWidget(self.cloud_retry)

        self.host = QLineEdit(self.cfg.get("host", core.DEFAULT_HOST))
        mqtt_row = QHBoxLayout()
        self.port = QSpinBox()
        self.port.setRange(1, 65535)
        self.port.setValue(int(self.cfg.get("port", 8084)))
        self.transport = QComboBox()
        self.transport.addItems(["websockets", "tcp"])
        self.transport.setCurrentText(self.cfg.get("transport", "websockets"))
        self.ws_path = QLineEdit(self.cfg.get("ws_path", "/mqtt"))
        self.tls = QCheckBox("TLS")
        self.tls.setChecked(bool(self.cfg.get("tls", True)))
        mqtt_row.addWidget(self.port)
        mqtt_row.addWidget(self.transport)
        mqtt_row.addWidget(self.ws_path)
        mqtt_row.addWidget(self.tls)

        cloud_timers = QHBoxLayout()
        self.poll = QSpinBox()
        self.poll.setRange(3, 3600)
        self.poll.setSuffix(tr("sfx_cloud_poll"))
        self.poll.setValue(int(self.cfg.get("poll_interval", 10)))
        self.stale = QSpinBox()
        self.stale.setRange(20, 600)
        self.stale.setSuffix(tr("sfx_stale_ble"))
        self.stale.setValue(int(self.cfg.get("stale_timeout", 60)))
        cloud_timers.addWidget(self.poll)
        cloud_timers.addWidget(self.stale)

        self.auto_reauth = QCheckBox(tr("cb_auto_reauth"))
        self.auto_reauth.setChecked(bool(self.cfg.get("auto_reauth", True)))

        f.addRow(tr("lbl_conn_mode"), self.conn_mode)
        f.addRow(tr("lbl_ble_addr"), ble_row)
        f.addRow("", self.ble_combo)
        f.addRow("", self.lbl_ble_status)
        f.addRow(tr("lbl_ble_timers"), ble_timers)
        f.addRow(tr("lbl_mqtt_host"), self.host)
        f.addRow(tr("lbl_mqtt_params"), mqtt_row)
        f.addRow(tr("lbl_cloud_timers"), cloud_timers)
        f.addRow("", self.auto_reauth)
        return w

    def _on_scan_ble(self):
        if not ble.BLE_AVAILABLE:
            self.lbl_ble_status.setText(tr("ble_missing"))
            return
        self.lbl_ble_status.setText(tr("ble_scanning"))
        QApplication.processEvents()
        try:
            found = ble.scan_stations_sync(
                target_wifi_mac=self.mac.text().strip(),
                pinned_ble_mac=self.ble_addr.text().strip(),
                timeout=4.5,
            )
            self.ble_combo.clear()
            if found:
                dbm = tr("unit_dbm")
                for d in found:
                    txt = f"{d['name']}  [{d['address']}]  {d['rssi']} {dbm}  — {d['reason']}"
                    self.ble_combo.addItem(txt, d["address"])
                self.ble_combo.setVisible(True)
                self.ble_addr.setText(found[0]["address"])
                self.lbl_ble_status.setText(tr("ble_found_n", n=len(found), addr=found[0]["address"]))
            else:
                self.ble_combo.setVisible(False)
                self.lbl_ble_status.setText(tr("ble_not_found"))
        except Exception as e:
            self.lbl_ble_status.setText(f"❌ {e}")

    def _on_pick_ble_device(self, idx):
        addr = self.ble_combo.itemData(idx)
        if addr:
            self.ble_addr.setText(addr)

    def _tab_taskbar(self):
        w = QWidget()
        f = QFormLayout(w)
        f.setSpacing(10)

        self.tb_enable = QCheckBox(tr("cb_tb_enable"))
        self.tb_enable.setChecked(bool(self.cfg.get("taskbar_widget", True)))

        self.tb_format = QComboBox()
        self.tb_format.addItem(tr("fmt_opt_st"), "soc_time")
        self.tb_format.addItem(tr("fmt_opt_stp"), "soc_time_power")
        self.tb_format.addItem(tr("fmt_opt_2l"), "two_line")
        self.tb_format.addItem(tr("fmt_opt_sp"), "soc_power")
        self.tb_format.setCurrentIndex(max(0, self.tb_format.findData(self.cfg.get("taskbar_format", "soc_time"))))

        pos_row = QHBoxLayout()
        self.tb_off_x = QSpinBox()
        self.tb_off_x.setRange(-600, 1200)
        self.tb_off_x.setSuffix(tr("sfx_px_left"))
        self.tb_off_x.setValue(int(self.cfg.get("taskbar_offset_x", 6)))
        self.tb_off_y = QSpinBox()
        self.tb_off_y.setRange(-40, 40)
        self.tb_off_y.setSuffix(" px Y")
        self.tb_off_y.setValue(int(self.cfg.get("taskbar_offset_y", 0)))
        btn_rst = QPushButton(tr("btn_reset"))
        btn_rst.clicked.connect(lambda: (self.tb_off_x.setValue(6), self.tb_off_y.setValue(0)))
        pos_row.addWidget(self.tb_off_x)
        pos_row.addWidget(self.tb_off_y)
        pos_row.addWidget(btn_rst)

        style_row = QHBoxLayout()
        self.tb_font = QSpinBox()
        self.tb_font.setRange(8, 14)
        self.tb_font.setSuffix(" " + tr("unit_pt"))
        self.tb_font.setValue(int(self.cfg.get("taskbar_font_size", 10)))
        self.tb_opacity = QSpinBox()
        self.tb_opacity.setRange(50, 100)
        self.tb_opacity.setSuffix(" %")
        self.tb_opacity.setValue(int(self.cfg.get("taskbar_opacity", 95)))
        style_row.addWidget(QLabel(tr("lbl_font")))
        style_row.addWidget(self.tb_font)
        style_row.addSpacing(10)
        style_row.addWidget(QLabel(tr("lbl_opacity")))
        style_row.addWidget(self.tb_opacity)
        style_row.addStretch(1)

        self.tb_fullscreen = QCheckBox(tr("cb_tb_fs"))
        self.tb_fullscreen.setChecked(bool(self.cfg.get("taskbar_hide_fullscreen", True)))

        self.tb_lock = QCheckBox(tr("cb_tb_lock"))
        self.tb_lock.setChecked(bool(self.cfg.get("taskbar_locked", False)))

        self.tray_style = QComboBox()
        self.tray_style.addItem(tr("tray_opt_2l"), "two_line")
        self.tray_style.addItem(tr("tray_opt_ring"), "ring")
        self.tray_style.addItem(tr("tray_opt_batt"), "battery")
        self.tray_style.setCurrentIndex(max(0, self.tray_style.findData(self.cfg.get("tray_icon_style", "two_line"))))

        self.tray_second = QCheckBox(tr("cb_tray_second"))
        self.tray_second.setChecked(bool(self.cfg.get("tray_second_icon", False)))

        tip_show = set(self.cfg.get("tray_show", ["soc", "time", "power", "voltage"]))
        tip_row = QHBoxLayout()
        self.tip_soc = QCheckBox(tr("cb_tip_soc")); self.tip_soc.setChecked("soc" in tip_show)
        self.tip_time = QCheckBox(tr("cb_tip_time")); self.tip_time.setChecked("time" in tip_show)
        self.tip_pwr = QCheckBox(tr("cb_tip_pwr")); self.tip_pwr.setChecked("power" in tip_show)
        self.tip_vol = QCheckBox(tr("cb_tip_vol")); self.tip_vol.setChecked("voltage" in tip_show)
        for cb in (self.tip_soc, self.tip_time, self.tip_pwr, self.tip_vol):
            tip_row.addWidget(cb)

        f.addRow(self.tb_enable)
        f.addRow(tr("lbl_tb_fmt"), self.tb_format)
        f.addRow(tr("lbl_tb_pos"), pos_row)
        f.addRow(tr("lbl_tb_style"), style_row)
        f.addRow(self.tb_fullscreen)
        f.addRow(self.tb_lock)
        f.addRow(tr("lbl_tray_icon"), self.tray_style)
        f.addRow(self.tray_second)
        f.addRow(tr("lbl_tray_tip"), tip_row)
        return w

    def _tab_notify(self):
        w = QWidget()
        f = QFormLayout(w)
        f.setSpacing(10)

        self.n_out = QCheckBox(tr("cb_n_out"))
        self.n_out.setChecked(bool(self.cfg.get("notify_outage", True)))

        self.n_res = QCheckBox(tr("cb_n_res"))
        self.n_res.setChecked(bool(self.cfg.get("notify_restore", True)))

        low_row = QHBoxLayout()
        self.n_low = QCheckBox(tr("cb_n_low"))
        self.n_low.setChecked(bool(self.cfg.get("notify_low_soc", True)))
        self.low_thr = QSpinBox()
        self.low_thr.setRange(5, 95)
        self.low_thr.setSuffix(" %")
        self.low_thr.setValue(int(self.cfg.get("low_soc_threshold", 20)))
        low_row.addWidget(self.n_low)
        low_row.addWidget(self.low_thr)
        low_row.addStretch(1)

        crit_row = QHBoxLayout()
        self.n_crit = QCheckBox(tr("cb_n_crit"))
        self.n_crit.setChecked(bool(self.cfg.get("notify_crit_soc", True)))
        self.crit_thr = QSpinBox()
        self.crit_thr.setRange(1, 50)
        self.crit_thr.setSuffix(" %")
        self.crit_thr.setValue(int(self.cfg.get("crit_soc_threshold", 10)))
        self.crit_rep = QSpinBox()
        self.crit_rep.setRange(0, 60)
        self.crit_rep.setSuffix(tr("sfx_rep_min"))
        self.crit_rep.setValue(int(self.cfg.get("crit_repeat_min", 5)))
        crit_row.addWidget(self.n_crit)
        crit_row.addWidget(self.crit_thr)
        crit_row.addWidget(self.crit_rep)
        crit_row.addStretch(1)

        full_row = QHBoxLayout()
        self.n_full = QCheckBox(tr("cb_n_full"))
        self.n_full.setChecked(bool(self.cfg.get("notify_full_soc", False)))
        self.full_thr = QSpinBox()
        self.full_thr.setRange(50, 100)
        self.full_thr.setSuffix(" %")
        self.full_thr.setValue(int(self.cfg.get("full_soc_threshold", 100)))
        full_row.addWidget(self.n_full)
        full_row.addWidget(self.full_thr)
        full_row.addStretch(1)

        load_row = QHBoxLayout()
        self.n_load = QCheckBox(tr("cb_n_load"))
        self.n_load.setChecked(bool(self.cfg.get("notify_high_load", False)))
        self.load_thr = QSpinBox()
        self.load_thr.setRange(100, 6000)
        self.load_thr.setSingleStep(100)
        self.load_thr.setSuffix(" " + tr("unit_w"))
        self.load_thr.setValue(int(self.cfg.get("high_load_threshold", 3000)))
        load_row.addWidget(self.n_load)
        load_row.addWidget(self.load_thr)
        load_row.addStretch(1)

        self.n_win = QCheckBox(tr("cb_n_win"))
        self.n_win.setChecked(bool(self.cfg.get("notify_win_toast", True)))

        self.n_popup = QCheckBox(tr("cb_n_popup"))
        self.n_popup.setChecked(bool(self.cfg.get("notify_popup_card", True)))

        self.n_sound = QCheckBox(tr("cb_n_sound"))
        self.n_sound.setChecked(bool(self.cfg.get("notify_sound", True)))

        btn_test = QPushButton(tr("btn_n_test"))
        btn_test.clicked.connect(lambda: self.test_notification_requested.emit(self.low_thr.value()))

        f.addRow(self.n_out)
        f.addRow(self.n_res)
        f.addRow(low_row)
        f.addRow(crit_row)
        f.addRow(full_row)
        f.addRow(load_row)
        f.addRow(QLabel(tr("lbl_n_methods")))
        f.addRow(self.n_win)
        f.addRow(self.n_popup)
        f.addRow(self.n_sound)
        f.addRow(btn_test)
        return w

    def _tab_energy(self):
        w = QWidget()
        f = QFormLayout(w)
        f.setSpacing(10)

        self.currency = QComboBox()
        self.currency.setEditable(True)
        for cur in ("₴", "$", "€", "zł", "₽"):
            self.currency.addItem(cur)
        self.currency.setCurrentText(str(self.cfg.get("tariff_currency", "₴")))

        self.t_day = QDoubleSpinBox()
        self.t_day.setRange(0.0, 1000.0)
        self.t_day.setDecimals(3)
        self.t_day.setSingleStep(0.1)
        self.t_day.setSuffix(tr("sfx_per_kwh"))
        self.t_day.setValue(float(self.cfg.get("tariff_day", 4.32)))

        self.t_night_on = QCheckBox(tr("cb_night_on"))
        self.t_night_on.setChecked(bool(self.cfg.get("tariff_night_enabled", False)))

        self.t_night = QDoubleSpinBox()
        self.t_night.setRange(0.0, 1000.0)
        self.t_night.setDecimals(3)
        self.t_night.setSingleStep(0.1)
        self.t_night.setSuffix(tr("sfx_per_kwh"))
        self.t_night.setValue(float(self.cfg.get("tariff_night", 2.16)))

        nh_row = QHBoxLayout()
        self.nh_start = QSpinBox(); self.nh_start.setRange(0, 23); self.nh_start.setSuffix(":00")
        self.nh_start.setValue(int(self.cfg.get("night_start_hour", 23)))
        self.nh_end = QSpinBox(); self.nh_end.setRange(0, 23); self.nh_end.setSuffix(":00")
        self.nh_end.setValue(int(self.cfg.get("night_end_hour", 7)))
        nh_row.addWidget(QLabel(tr("lbl_from")))
        nh_row.addWidget(self.nh_start)
        nh_row.addWidget(QLabel(tr("lbl_to")))
        nh_row.addWidget(self.nh_end)
        nh_row.addStretch(1)

        data_row = QHBoxLayout()
        btn_dir = QPushButton(tr("btn_open_dir"))
        btn_dir.clicked.connect(lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(core.config_dir())))
        btn_csv = QPushButton(tr("btn_exp_csv"))
        btn_csv.clicked.connect(self.export_csv_requested.emit)
        data_row.addWidget(btn_dir)
        data_row.addWidget(btn_csv)

        rst_row = QHBoxLayout()
        btn_rst_e = QPushButton(tr("btn_rst_energy"))
        btn_rst_e.clicked.connect(self.reset_energy_requested.emit)
        btn_clr_h = QPushButton(tr("btn_clr_events"))
        btn_clr_h.clicked.connect(self.clear_history_requested.emit)
        rst_row.addWidget(btn_rst_e)
        rst_row.addWidget(btn_clr_h)

        f.addRow(tr("lbl_currency"), self.currency)
        f.addRow(tr("lbl_day_rate"), self.t_day)
        f.addRow("", self.t_night_on)
        f.addRow(tr("lbl_night_rate"), self.t_night)
        f.addRow(tr("lbl_night_hrs"), nh_row)
        f.addRow(tr("lbl_files_exp"), data_row)
        f.addRow(tr("lbl_rst_stats"), rst_row)
        return w

    def _tab_interface(self):
        w = QWidget()
        f = QFormLayout(w)
        f.setSpacing(10)

        self.lang_combo = QComboBox()
        for code, title in i18n.SUPPORTED_LANGS:
            self.lang_combo.addItem(title, code)
        self.lang_combo.setCurrentIndex(max(0, self.lang_combo.findData(self.cfg.get("language", "uk"))))

        self.theme = QComboBox()
        for k in THEMES.keys():
            self.theme.addItem(tr(f"theme_{k}"), k)
        self.theme.setCurrentIndex(max(0, self.theme.findData(self.cfg.get("theme", "obsidian"))))

        self.accent = QComboBox()
        for k in ("cyan", "emerald", "violet", "amber"):
            self.accent.addItem(tr(f"acc_{k}"), k)
        self.accent.setCurrentIndex(max(0, self.accent.findData(self.cfg.get("accent_color", "cyan"))))

        self.soc_dec = QCheckBox(tr("cb_soc_dec"))
        self.soc_dec.setChecked(bool(self.cfg.get("soc_decimals", True)))

        self.calc_fb = QCheckBox(tr("cb_calc_fb"))
        self.calc_fb.setChecked(bool(self.cfg.get("calc_fallback_time", True)))

        self.chart_pts = QSpinBox()
        self.chart_pts.setRange(30, 1000)
        self.chart_pts.setSingleStep(30)
        self.chart_pts.setSuffix(" " + tr("unit_pts"))
        self.chart_pts.setValue(int(self.cfg.get("chart_points", 180)))

        self.on_top = QCheckBox(tr("cb_on_top"))
        self.on_top.setChecked(bool(self.cfg.get("always_on_top", False)))

        self.close_tray = QCheckBox(tr("cb_close_tray"))
        self.close_tray.setChecked(bool(self.cfg.get("close_to_tray", True)))

        self.start_min = QCheckBox(tr("cb_start_min"))
        self.start_min.setChecked(bool(self.cfg.get("start_minimized", False)))

        self.autostart = QCheckBox(tr("cb_autostart"))
        self.autostart.setChecked(bool(self.cfg.get("autostart", False)))

        f.addRow(tr("lbl_lang"), self.lang_combo)
        f.addRow(tr("lbl_theme"), self.theme)
        f.addRow(tr("lbl_accent"), self.accent)
        f.addRow(tr("lbl_chart_hist"), self.chart_pts)
        f.addRow(self.soc_dec)
        f.addRow(self.calc_fb)
        f.addRow(self.on_top)
        f.addRow(self.close_tray)
        f.addRow(self.start_min)
        f.addRow(self.autostart)
        return w

    def result_config(self):
        c = dict(self.cfg)
        tray_show = []
        if self.tip_soc.isChecked():
            tray_show.append("soc")
        if self.tip_time.isChecked():
            tray_show.append("time")
        if self.tip_pwr.isChecked():
            tray_show.append("power")
        if self.tip_vol.isChecked():
            tray_show.append("voltage")

        c.update({
            "language": self.lang_combo.currentData(),
            "auth_mode": self.mode.currentData(),
            "email": self.email.text().strip(),
            "password": self.password.text(),
            "session_token": self.session_token.text().strip(),
            "access_token": self.access_token.text().strip(),
            "mac": self.mac.text().strip(),
            "station_name": self.station_name.text().strip(),
            "battery_wh": self.battery_wh.value(),

            "connection_mode": self.conn_mode.currentData(),
            "ble_address": self.ble_addr.text().strip(),
            "ble_poll_interval": self.ble_poll.value(),
            "cloud_retry_min": self.cloud_retry.value(),
            "host": self.host.text().strip() or core.DEFAULT_HOST,
            "port": self.port.value(),
            "transport": self.transport.currentText(),
            "ws_path": self.ws_path.text().strip() or "/mqtt",
            "tls": self.tls.isChecked(),
            "poll_interval": self.poll.value(),
            "stale_timeout": self.stale.value(),
            "auto_reauth": self.auto_reauth.isChecked(),

            "taskbar_widget": self.tb_enable.isChecked(),
            "taskbar_format": self.tb_format.currentData(),
            "taskbar_offset_x": self.tb_off_x.value(),
            "taskbar_offset_y": self.tb_off_y.value(),
            "taskbar_font_size": self.tb_font.value(),
            "taskbar_opacity": self.tb_opacity.value(),
            "taskbar_hide_fullscreen": self.tb_fullscreen.isChecked(),
            "taskbar_locked": self.tb_lock.isChecked(),
            "tray_icon_style": self.tray_style.currentData(),
            "tray_second_icon": self.tray_second.isChecked(),
            "tray_show": tray_show,

            "notify_outage": self.n_out.isChecked(),
            "notify_restore": self.n_res.isChecked(),
            "notify_low_soc": self.n_low.isChecked(),
            "low_soc_threshold": self.low_thr.value(),
            "notify_crit_soc": self.n_crit.isChecked(),
            "crit_soc_threshold": self.crit_thr.value(),
            "crit_repeat_min": self.crit_rep.value(),
            "notify_full_soc": self.n_full.isChecked(),
            "full_soc_threshold": self.full_thr.value(),
            "notify_high_load": self.n_load.isChecked(),
            "high_load_threshold": self.load_thr.value(),
            "notify_win_toast": self.n_win.isChecked(),
            "notify_popup_card": self.n_popup.isChecked(),
            "notify_sound": self.n_sound.isChecked(),

            "tariff_currency": self.currency.currentText().strip() or "₴",
            "tariff_day": self.t_day.value(),
            "tariff_night_enabled": self.t_night_on.isChecked(),
            "tariff_night": self.t_night.value(),
            "night_start_hour": self.nh_start.value(),
            "night_end_hour": self.nh_end.value(),

            "theme": self.theme.currentData(),
            "accent_color": self.accent.currentData(),
            "soc_decimals": self.soc_dec.isChecked(),
            "calc_fallback_time": self.calc_fb.isChecked(),
            "chart_points": self.chart_pts.value(),
            "always_on_top": self.on_top.isChecked(),
            "close_to_tray": self.close_tray.isChecked(),
            "start_minimized": self.start_min.isChecked(),
            "autostart": self.autostart.isChecked(),
        })
        return c


# ----------------------------------------------------------------------------
#  Картка метрики дашборда (повертає також title-лейбл для живого перекладу)
# ----------------------------------------------------------------------------
def make_metric_card(title, compact=False):
    frame = QFrame()
    frame.setObjectName("card")
    lay = QVBoxLayout(frame)
    if compact:
        lay.setContentsMargins(12, 8, 12, 8)
        lay.setSpacing(2)
    else:
        lay.setContentsMargins(15, 11, 15, 11)
        lay.setSpacing(3)
    lbl_t = QLabel(title)
    lbl_t.setObjectName("cardTitle")
    lbl_v = QLabel("—")
    lbl_v.setObjectName("cardValueSm" if compact else "cardValue")
    lbl_sub = QLabel("—")
    lbl_sub.setObjectName("cardSub")
    lay.addWidget(lbl_t)
    lay.addWidget(lbl_v)
    lay.addWidget(lbl_sub)
    return frame, lbl_t, lbl_v, lbl_sub


# ----------------------------------------------------------------------------
#  Головне вікно BrightEMS Monitor v2
# ----------------------------------------------------------------------------
class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.cfg = core.load_config()
        i18n.set_lang(self.cfg.get("language", "uk"))
        self.history = core.load_history()
        self.energy = core.EnergyTracker(self.history.get("events", []))
        self.monitor = None
        self.outage_since = self._restore_active_outage_since()
        self._last_metrics = {}
        self._dev_meta = {}
        self._online = False
        self._channel = "cloud"
        self._energy_period = "today"

        self.setWindowTitle(f"{core.APP_NAME} v{core.APP_VERSION}")
        self.resize(680, 860)

        self._build_ui()
        self._build_tray()
        self._build_taskbar_pill()
        self._apply_window_flags()
        self._apply_theme()
        self._refresh_energy_and_heatmap_ui()

        self._ui_timer = QTimer(self)
        self._ui_timer.timeout.connect(self._tick_banner)
        self._ui_timer.start(15000)

        self.start_monitor()
        if not self.cfg.get("start_minimized", False):
            self.show()

    def _restore_active_outage_since(self):
        """Если последнее событие в истории — незакрытое outage_start (<48ч назад), восстанавливаем таймер."""
        for ev in self.history.get("events", []):
            t = ev.get("type")
            if t == "outage_end":
                return None
            if t == "outage_start":
                ep = ev.get("epoch")
                if ep and (time.time() - float(ep) < 48 * 3600):
                    return float(ep)
                return None
        return None

    def _apply_window_flags(self):
        flags = self.windowFlags()
        if self.cfg.get("always_on_top", False):
            flags |= Qt.WindowStaysOnTopHint
        else:
            flags &= ~Qt.WindowStaysOnTopHint
        if flags != self.windowFlags():
            was_vis = self.isVisible()
            self.setWindowFlags(flags)
            if was_vis:
                self.show()

    # ---- Побудова сучасного інтерфейсу v2 ----
    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(18, 14, 18, 14)
        root.setSpacing(10)

        # 1. Верхня шапка
        head = QHBoxLayout()
        head.setSpacing(8)
        title_box = QVBoxLayout()
        title_box.setSpacing(2)
        self.lbl_title = QLabel(self.cfg.get("station_name") or "BrightEMS Monitor v2")
        self.lbl_title.setObjectName("h1")
        self.lbl_sub = QLabel(tr("st_init_conn"))
        self.lbl_sub.setObjectName("sub")
        title_box.addWidget(self.lbl_title)
        title_box.addWidget(self.lbl_sub)

        head.addLayout(title_box)
        head.addStretch(1)

        self.lbl_status = QLabel("● " + tr("st_starting"))
        self.lbl_status.setObjectName("statusPill")
        head.addWidget(self.lbl_status)

        self.btn_poll = QPushButton("🔄")
        self.btn_poll.setToolTip(tr("tip_poll_now"))
        self.btn_poll.setFixedWidth(38)
        self.btn_poll.clicked.connect(lambda: self.monitor and self.monitor.force_poll())
        head.addWidget(self.btn_poll)

        self.btn_pill_toggle = QPushButton(tr("btn_panel"))
        self.btn_pill_toggle.setToolTip(tr("tip_panel_btn"))
        self.btn_pill_toggle.setCheckable(True)
        self.btn_pill_toggle.setChecked(bool(self.cfg.get("taskbar_widget", True)))
        self.btn_pill_toggle.toggled.connect(self._toggle_taskbar_widget)
        head.addWidget(self.btn_pill_toggle)

        root.addLayout(head)

        # 2. Банер тривоги / відключення світла
        self.banner = QLabel("")
        self.banner.setObjectName("banner")
        self.banner.setAlignment(Qt.AlignCenter)
        self.banner.setWordWrap(True)
        self.banner.setVisible(False)
        root.addWidget(self.banner)

        # 3. HERO-картка
        hero = QFrame()
        hero.setObjectName("card")
        hero_lay = QHBoxLayout(hero)
        hero_lay.setContentsMargins(16, 12, 18, 12)
        hero_lay.setSpacing(18)

        self.gauge = SocGauge(self.cfg)
        hero_lay.addWidget(self.gauge)

        right_hero = QVBoxLayout()
        right_hero.setSpacing(5)

        self.lbl_time_caption = QLabel(tr("cap_time_rem"))
        self.lbl_time_caption.setObjectName("cardTitle")
        self.lbl_time_big = QLabel("—")
        self.lbl_time_big.setObjectName("heroTime")
        self.lbl_time_eta = QLabel(tr("eta_wait_pkt"))
        self.lbl_time_eta.setObjectName("cardSub")

        self.lbl_net_flow = QLabel(tr("flow_init"))
        self.lbl_net_flow.setObjectName("flowPill")

        self.lbl_ports_title = QLabel(tr("ports_title"))
        self.lbl_ports_title.setObjectName("cardTitle")
        ports_grid = QGridLayout()
        ports_grid.setSpacing(6)
        self.b_grid = PortBadge(tr("port_grid"))
        self.b_ac = PortBadge("AC 220V")
        self.b_dc = PortBadge("DC 12V")
        self.b_usb = PortBadge("USB")
        self.b_led = PortBadge("LED")
        self.b_eco = PortBadge("ECO")
        for idx, b in enumerate((self.b_grid, self.b_ac, self.b_dc, self.b_usb, self.b_led, self.b_eco)):
            ports_grid.addWidget(b, idx // 3, idx % 3)

        self.lbl_extra_batt = QLabel("")
        self.lbl_extra_batt.setObjectName("cardSub")
        self.lbl_extra_batt.setVisible(False)

        right_hero.addWidget(self.lbl_time_caption)
        right_hero.addWidget(self.lbl_time_big)
        right_hero.addWidget(self.lbl_time_eta)
        right_hero.addSpacing(3)
        right_hero.addWidget(self.lbl_net_flow)
        right_hero.addSpacing(5)
        right_hero.addWidget(self.lbl_ports_title)
        right_hero.addLayout(ports_grid)
        right_hero.addWidget(self.lbl_extra_batt)
        right_hero.addStretch(1)

        hero_lay.addLayout(right_hero, 1)
        root.addWidget(hero)

        # 4. Сітка 2x2 докладних карток
        grid = QGridLayout()
        grid.setSpacing(8)
        self.c_out, self.t_out, self.v_out, self.s_out = make_metric_card(tr("card_out_title"))
        self.c_in, self.t_in, self.v_in, self.s_in = make_metric_card(tr("card_in_title"))
        self.c_ac, self.t_ac, self.v_ac, self.s_ac = make_metric_card(tr("card_ac_title"))
        self.c_net, self.t_net, self.v_net, self.s_net = make_metric_card(tr("card_net_title"))
        grid.addWidget(self.c_out, 0, 0)
        grid.addWidget(self.c_in, 0, 1)
        grid.addWidget(self.c_ac, 1, 0)
        grid.addWidget(self.c_net, 1, 1)
        root.addLayout(grid)

        # 5. Інтерактивний двоканальний графік потужності
        chart_frame = QFrame()
        chart_frame.setObjectName("card")
        chart_lay = QVBoxLayout(chart_frame)
        chart_lay.setContentsMargins(14, 8, 14, 8)
        chart_lay.setSpacing(3)
        ch_head = QHBoxLayout()
        self.lbl_chart_title = QLabel(tr("chart_title"))
        self.lbl_chart_title.setObjectName("cardTitle")
        self.lbl_chart_stats = QLabel(tr("chart_init_sub"))
        self.lbl_chart_stats.setObjectName("cardSub")
        ch_head.addWidget(self.lbl_chart_title)
        ch_head.addStretch(1)
        ch_head.addWidget(self.lbl_chart_stats)
        self.chart = PowerChart(self.cfg)
        self.chart.setMinimumHeight(98)
        chart_lay.addLayout(ch_head)
        chart_lay.addWidget(self.chart)
        root.addWidget(chart_frame)

        # 6. Нижні вкладки: Події | Лічильник кВт·год | Карта відключень | Журнал зв'язку
        self.bottom_tabs = QTabWidget()
        self.bottom_tabs.setObjectName("bottomTabs")

        # Вкладка 1: Події
        self.events_list = QListWidget()
        self.events_list.setObjectName("log")
        self._load_events_history()
        self.bottom_tabs.addTab(self.events_list, tr("tab_events"))

        # Вкладка 2: Лічильник кВт·год та вартості
        energy_w = QWidget()
        energy_lay = QVBoxLayout(energy_w)
        energy_lay.setContentsMargins(2, 6, 2, 2)
        energy_lay.setSpacing(6)

        period_bar = QHBoxLayout()
        period_bar.setSpacing(6)
        self._period_btns = {}
        for p_key in ("today", "week", "month", "all"):
            b = QPushButton(tr(f"per_{p_key}"))
            b.setCheckable(True)
            b.setChecked(p_key == "today")
            b.clicked.connect(lambda _=False, k=p_key: self._select_energy_period(k))
            self._period_btns[p_key] = b
            period_bar.addWidget(b)
        period_bar.addStretch(1)
        self.lbl_tariff_badge = QLabel("")
        self.lbl_tariff_badge.setObjectName("cardSub")
        period_bar.addWidget(self.lbl_tariff_badge)
        energy_lay.addLayout(period_bar)

        e_grid = QGridLayout()
        e_grid.setSpacing(8)
        ec1, self.et_out, self.ev_out, self.es_out = make_metric_card(tr("ec_out_title"), compact=True)
        ec2, self.et_grid, self.ev_grid, self.es_grid = make_metric_card(tr("ec_grid_title"), compact=True)
        ec3, self.et_batt, self.ev_batt, self.es_batt = make_metric_card(tr("ec_batt_title"), compact=True)
        ec4, self.et_pv, self.ev_pv, self.es_pv = make_metric_card(tr("ec_pv_title"), compact=True)
        e_grid.addWidget(ec1, 0, 0)
        e_grid.addWidget(ec2, 0, 1)
        e_grid.addWidget(ec3, 1, 0)
        e_grid.addWidget(ec4, 1, 1)
        energy_lay.addLayout(e_grid)

        self.daily_chart = DailyEnergyChart(self.cfg)
        ch_box = QFrame()
        ch_box.setObjectName("card")
        ch_box_l = QVBoxLayout(ch_box)
        ch_box_l.setContentsMargins(10, 6, 10, 6)
        ch_box_l.addWidget(self.daily_chart)
        energy_lay.addWidget(ch_box, 1)
        self.bottom_tabs.addTab(energy_w, tr("tab_energy"))

        # Вкладка 3: Календар — теплова карта відключень
        map_w = QWidget()
        map_lay = QVBoxLayout(map_w)
        map_lay.setContentsMargins(2, 6, 2, 2)
        map_lay.setSpacing(6)
        self.lbl_map_summary = QLabel("")
        self.lbl_map_summary.setObjectName("cardSub")
        map_lay.addWidget(self.lbl_map_summary)

        hm_card = QFrame()
        hm_card.setObjectName("card")
        hm_l = QVBoxLayout(hm_card)
        hm_l.setContentsMargins(8, 6, 8, 6)
        self.heatmap = OutageHeatmapWidget(self.cfg)
        hm_l.addWidget(self.heatmap)
        map_lay.addWidget(hm_card, 1)
        self.bottom_tabs.addTab(map_w, tr("tab_heatmap"))

        # Вкладка 4: Технічний журнал зв'язку
        tech_w = QWidget()
        tech_lay = QVBoxLayout(tech_w)
        tech_lay.setContentsMargins(0, 4, 0, 0)
        tech_lay.setSpacing(6)
        self.tech_log = QListWidget()
        self.tech_log.setObjectName("log")
        tech_btns = QHBoxLayout()
        self.btn_copy_log = QPushButton(tr("btn_copy_log"))
        self.btn_copy_log.clicked.connect(self._copy_tech_log)
        self.btn_clr_log = QPushButton(tr("btn_clear_log"))
        self.btn_clr_log.clicked.connect(self.tech_log.clear)
        tech_btns.addStretch(1)
        tech_btns.addWidget(self.btn_copy_log)
        tech_btns.addWidget(self.btn_clr_log)
        tech_lay.addWidget(self.tech_log, 1)
        tech_lay.addLayout(tech_btns)
        self.bottom_tabs.addTab(tech_w, tr("tab_techlog"))

        root.addWidget(self.bottom_tabs, 1)

        # 7. Нижня панель кнопок
        bar = QHBoxLayout()
        self.btn_set = QPushButton(tr("btn_settings"))
        self.btn_set.clicked.connect(self.open_settings)
        self.btn_hide = QPushButton(tr("btn_hide_tray"))
        self.btn_hide.setObjectName("primary")
        self.btn_hide.clicked.connect(self.hide)
        bar.addWidget(self.btn_set)
        bar.addStretch(1)
        bar.addWidget(self.btn_hide)
        root.addLayout(bar)

    def retranslate_ui(self):
        """Миттєве перемикання мови всього інтерфейсу без перезапуску."""
        self.btn_poll.setToolTip(tr("tip_poll_now"))
        self.btn_pill_toggle.setText(tr("btn_panel"))
        self.btn_pill_toggle.setToolTip(tr("tip_panel_btn"))
        self.lbl_ports_title.setText(tr("ports_title"))

        self.t_out.setText(tr("card_out_title"))
        self.t_in.setText(tr("card_in_title"))
        self.t_ac.setText(tr("card_ac_title"))
        self.t_net.setText(tr("card_net_title"))
        self.lbl_chart_title.setText(tr("chart_title"))

        self.bottom_tabs.setTabText(0, tr("tab_events"))
        self.bottom_tabs.setTabText(1, tr("tab_energy"))
        self.bottom_tabs.setTabText(2, tr("tab_heatmap"))
        self.bottom_tabs.setTabText(3, tr("tab_techlog"))

        for p_key, b in self._period_btns.items():
            b.setText(tr(f"per_{p_key}"))
        self.et_out.setText(tr("ec_out_title"))
        self.et_grid.setText(tr("ec_grid_title"))
        self.et_batt.setText(tr("ec_batt_title"))
        self.et_pv.setText(tr("ec_pv_title"))

        self.btn_copy_log.setText(tr("btn_copy_log"))
        self.btn_clr_log.setText(tr("btn_clear_log"))
        self.btn_set.setText(tr("btn_settings"))
        self.btn_hide.setText(tr("btn_hide_tray"))

        self._load_events_history()
        self._refresh_energy_and_heatmap_ui()
        self._refresh_tray_menus()
        self.pill.apply_config(self.cfg)
        for w in (self.gauge, self.chart, self.daily_chart, self.heatmap):
            w.update()
        if self._online:
            self.on_status(
                tr("st_online_ble") if self._channel == "ble" else tr("st_online_cloud"),
                True, self._channel
            )
        if self._last_metrics:
            self.on_update(self._last_metrics)

    def _apply_theme(self):
        th = get_theme(self.cfg)
        acc = get_accent(self.cfg)
        self.setStyleSheet(f"""
            QWidget {{
                background: {th['bg']};
                color: {th['fg']};
                font-family: 'Segoe UI';
                font-size: 13px;
            }}
            QLabel#h1 {{ font-size: 20px; font-weight: 700; background: transparent; }}
            QLabel#sub {{ color: {th['sub']}; font-size: 12px; background: transparent; }}
            QLabel#statusPill {{
                background: {th['card']};
                border: 1px solid {th['border']};
                color: {th['sub']};
                padding: 5px 12px;
                border-radius: 12px;
                font-weight: 600;
            }}
            QFrame#card {{
                background: {th['card']};
                border: 1px solid {th['border']};
                border-radius: 14px;
            }}
            QLabel#cardTitle {{
                color: {th['sub']};
                font-size: 11px;
                font-weight: 700;
                letter-spacing: 0.5px;
                background: transparent;
            }}
            QLabel#cardValue {{
                font-size: 19px;
                font-weight: 700;
                background: transparent;
            }}
            QLabel#cardValueSm {{
                font-size: 16px;
                font-weight: 700;
                background: transparent;
            }}
            QLabel#cardSub {{
                color: {th['sub']};
                font-size: 11px;
                background: transparent;
            }}
            QLabel#heroTime {{
                font-size: 31px;
                font-weight: 800;
                color: {th['fg']};
                background: transparent;
            }}
            QLabel#flowPill {{
                background: {th['card_alt']};
                border: 1px solid {th['border']};
                border-radius: 9px;
                padding: 5px 10px;
                font-size: 12px;
                font-weight: 600;
            }}
            QLabel#banner {{
                background: #dc2626;
                color: #ffffff;
                padding: 9px 14px;
                border-radius: 12px;
                font-weight: 700;
            }}
            QLabel#hint {{ color: {th['sub']}; font-size: 11px; background: transparent; }}
            QListWidget#log {{
                background: {th['card']};
                border: 1px solid {th['border']};
                border-radius: 12px;
                padding: 6px;
            }}
            QPushButton {{
                background: {th['card']};
                color: {th['fg']};
                border: 1px solid {th['border']};
                padding: 7px 13px;
                border-radius: 10px;
                font-weight: 600;
            }}
            QPushButton:hover {{ background: {th['card_alt']}; border-color: {acc['main']}; }}
            QPushButton:checked {{
                background: {th['card_alt']};
                border: 1px solid {acc['main']};
                color: {acc['main']};
            }}
            QPushButton#primary {{
                background: {acc['main']};
                color: #ffffff;
                border: none;
            }}
            QPushButton#primary:hover {{ background: {acc['hover']}; }}
            QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox {{
                background: {th['card_alt']};
                border: 1px solid {th['border']};
                padding: 6px 9px;
                border-radius: 8px;
                color: {th['fg']};
            }}
            QTabWidget::pane {{ border: none; background: transparent; }}
            QTabBar::tab {{
                background: transparent;
                padding: 7px 12px;
                color: {th['sub']};
                font-weight: 600;
            }}
            QTabBar::tab:selected {{
                color: {th['fg']};
                border-bottom: 2px solid {acc['main']};
            }}
        """)
        for b in (self.b_grid, self.b_ac, self.b_dc, self.b_usb, self.b_led, self.b_eco):
            b.set_active(b.active, self.cfg)
        for w in (self.gauge, self.chart, self.daily_chart, self.heatmap):
            w.cfg = self.cfg
            w.update()

    # ---- Трей та віджет на панелі завдань ----
    def _build_context_menu(self):
        menu = QMenu(self)
        act_show = QAction(tr("menu_open"), self)
        act_show.triggered.connect(self._show_and_raise)
        act_poll = QAction(tr("menu_poll"), self)
        act_poll.triggered.connect(lambda: self.monitor and self.monitor.force_poll())

        ch_menu = menu.addMenu(tr("menu_channel"))
        for key, tkey in (
            ("auto_fallback", "menu_ch_auto"),
            ("ble_only", "menu_ch_ble"),
            ("cloud_only", "menu_ch_cloud"),
        ):
            a = QAction(tr(tkey), self)
            a.setCheckable(True)
            a.setChecked(self.cfg.get("connection_mode", "auto_fallback") == key)
            a.triggered.connect(lambda _=False, k=key: self._set_connection_mode(k))
            ch_menu.addAction(a)

        act_pill = QAction(tr("menu_pill"), self)
        act_pill.setCheckable(True)
        act_pill.setChecked(bool(self.cfg.get("taskbar_widget", True)))
        act_pill.toggled.connect(self._toggle_taskbar_widget)

        fmt_menu = menu.addMenu(tr("menu_pill_fmt"))
        for key, tkey in (
            ("soc_time", "menu_fmt_st"),
            ("soc_time_power", "menu_fmt_stp"),
            ("two_line", "menu_fmt_2l"),
            ("soc_power", "menu_fmt_sp"),
        ):
            a = QAction(tr(tkey), self)
            a.setCheckable(True)
            a.setChecked(self.cfg.get("taskbar_format", "soc_time") == key)
            a.triggered.connect(lambda _=False, k=key: self._set_taskbar_format(k))
            fmt_menu.addAction(a)

        lang_menu = menu.addMenu(tr("menu_lang"))
        for code, title in i18n.SUPPORTED_LANGS:
            a = QAction(title, self)
            a.setCheckable(True)
            a.setChecked(self.cfg.get("language", "uk") == code)
            a.triggered.connect(lambda _=False, c=code: self._set_language(c))
            lang_menu.addAction(a)

        act_set = QAction(tr("menu_settings"), self)
        act_set.triggered.connect(self.open_settings)
        act_quit = QAction(tr("menu_quit"), self)
        act_quit.triggered.connect(self.quit_app)

        menu.addAction(act_show)
        menu.addAction(act_poll)
        menu.addMenu(ch_menu)
        menu.addSeparator()
        menu.addAction(act_pill)
        menu.addMenu(fmt_menu)
        menu.addMenu(lang_menu)
        menu.addSeparator()
        menu.addAction(act_set)
        menu.addAction(act_quit)
        return menu

    def _set_language(self, lang_code):
        if self.cfg.get("language") == lang_code:
            return
        self.cfg["language"] = lang_code
        i18n.set_lang(lang_code)
        core.save_config(self.cfg)
        self.retranslate_ui()

    def _set_connection_mode(self, mode_key):
        if self.cfg.get("connection_mode") == mode_key:
            return
        self.cfg["connection_mode"] = mode_key
        core.save_config(self.cfg)
        self._refresh_tray_menus()
        self.start_monitor()

    def _build_tray(self):
        self.tray = QSystemTrayIcon(
            make_tray_icon(None, style=self.cfg.get("tray_icon_style", "two_line")), self
        )
        self.tray.setToolTip(f"{core.APP_NAME} v{core.APP_VERSION}")
        self.tray.activated.connect(self._tray_click)
        self.tray.show()

        self.tray_time = QSystemTrayIcon(make_time_tray_icon(None), self)
        self.tray_time.setToolTip(tr("cap_time_rem"))
        self.tray_time.activated.connect(self._tray_click)
        if self.cfg.get("tray_second_icon", False):
            self.tray_time.show()

        self._refresh_tray_menus()

    def _refresh_tray_menus(self):
        m = self._build_context_menu()
        self.tray.setContextMenu(m)
        self.tray_time.setContextMenu(m)

    def _build_taskbar_pill(self):
        self.pill = TaskbarPill(self.cfg)
        self.pill.clicked.connect(self._toggle_main_window)
        self.pill.context_requested.connect(lambda pos: self._build_context_menu().exec(pos))
        self.pill.offset_changed.connect(self._on_pill_dragged)
        self.pill.apply_config(self.cfg)

    def _on_pill_dragged(self, ox, oy):
        self.cfg["taskbar_offset_x"] = ox
        self.cfg["taskbar_offset_y"] = oy
        core.save_config(self.cfg)

    def _toggle_taskbar_widget(self, enabled):
        self.cfg["taskbar_widget"] = bool(enabled)
        self.btn_pill_toggle.blockSignals(True)
        self.btn_pill_toggle.setChecked(bool(enabled))
        self.btn_pill_toggle.blockSignals(False)
        core.save_config(self.cfg)
        self.pill.apply_config(self.cfg)
        self._refresh_tray_menus()

    def _set_taskbar_format(self, fmt_key):
        self.cfg["taskbar_format"] = fmt_key
        core.save_config(self.cfg)
        self.pill.apply_config(self.cfg)
        self._refresh_tray_menus()

    def _show_and_raise(self):
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def _toggle_main_window(self):
        if self.isVisible() and not self.isMinimized():
            self.hide()
        else:
            self._show_and_raise()

    def _tray_click(self, reason):
        if reason == QSystemTrayIcon.Trigger:
            self._toggle_main_window()

    # ---- Запуск фонового монітора ----
    def start_monitor(self):
        if self.monitor:
            self.monitor.stop()
        self.monitor = Monitor(self.cfg)
        self.monitor.updated.connect(self.on_update)
        self.monitor.status.connect(self.on_status)
        self.monitor.device_info.connect(self.on_device_info)
        self.monitor.event.connect(self.on_event)
        self.monitor.error.connect(self.on_error)
        self.monitor.log_line.connect(self.on_log_line)
        self.monitor.start()

    def on_device_info(self, info):
        self._dev_meta = info
        name = self.cfg.get("station_name") or info.get("name") or "Fossibot F3600 Pro"
        self.lbl_title.setText(name)
        mac_f = core.format_mac(info.get("mac", ""))
        prod = info.get("product") or "Sydpower"
        self.lbl_sub.setText(f"{prod}  ·  MAC {mac_f}")

    def on_error(self, text):
        self._online = False
        self.lbl_status.setText("● " + tr("st_error"))
        self.lbl_status.setStyleSheet(
            "background:rgba(239,68,68,0.16); color:#fca5a5; border:1px solid #ef4444;"
            " padding:5px 12px; border-radius:12px; font-weight:600;"
        )
        self.banner.setStyleSheet(
            "background:#92400e; color:#ffffff; padding:9px 14px; border-radius:12px; font-weight:600;"
        )
        self.banner.setText("⚠ " + text)
        self.banner.setVisible(True)

    def on_status(self, text, connected, channel="cloud"):
        self._online = connected
        self._channel = channel
        th = get_theme(self.cfg)
        if connected and channel == "ble":
            self.lbl_status.setText(f"🔵 {text}")
            self.lbl_status.setStyleSheet(
                "background:rgba(14,165,233,0.18); color:#38bdf8; border:1px solid #0ea5e9;"
                " padding:5px 12px; border-radius:12px; font-weight:600;"
            )
        elif connected:
            self.lbl_status.setText(f"● {text}")
            self.lbl_status.setStyleSheet(
                "background:rgba(34,197,94,0.16); color:#4ade80; border:1px solid #22c55e;"
                " padding:5px 12px; border-radius:12px; font-weight:600;"
            )
        else:
            self.lbl_status.setText(f"◌ {text}")
            self.lbl_status.setStyleSheet(
                f"background:{th['card']}; color:{th['sub']}; border:1px solid {th['border']};"
                f" padding:5px 12px; border-radius:12px; font-weight:600;"
            )
            if text == tr("st_station_off"):
                self.banner.setStyleSheet(
                    "background:#b45309; color:#ffffff; padding:9px 14px; border-radius:12px; font-weight:700;"
                )
                self.banner.setText(tr("banner_station_off"))
                self.banner.setVisible(True)
                self.pill.online = False
                self.pill.update()

    def _tick_banner(self):
        if self._last_metrics:
            st = self._last_metrics.get("state", {})
            if st.get("grid_connected", True) is False:
                self._update_outage_banner(True)

    def _update_outage_banner(self, on_batt):
        if on_batt:
            since = ""
            if self.outage_since:
                mins = int((time.time() - self.outage_since) // 60)
                h, m = divmod(mins, 60)
                since = tr("banner_since_hm", h=h, m=m) if h else tr("banner_since_m", m=m)
            ch_tag = tr("banner_via_ble") if self._channel == "ble" else ""
            self.banner.setStyleSheet(
                "background:#dc2626; color:#ffffff; padding:9px 14px; border-radius:12px; font-weight:700;"
            )
            self.banner.setText(tr("banner_outage", since=since, ch=ch_tag))
            self.banner.setVisible(True)
        else:
            self.banner.setVisible(False)

    # ---- Лічильник кВт·год та карта відключень ----
    def _select_energy_period(self, p_key):
        self._energy_period = p_key
        for k, b in self._period_btns.items():
            b.setChecked(k == p_key)
        self._refresh_energy_and_heatmap_ui()

    def _refresh_energy_and_heatmap_ui(self):
        cur = self.cfg.get("tariff_currency", "₴")
        ukwh = tr("unit_kwh")
        summ = self.energy.summary(self.cfg)
        b = summ.get(self._energy_period, summ["today"])

        self.ev_out.setText(f"{b['out_kwh']:.3f} {ukwh}")
        self.es_out.setText(tr("ec_out_sub"))

        self.ev_grid.setText(f"{b['grid_kwh']:.3f} {ukwh}")
        self.es_grid.setText(tr("ec_grid_sub", c=b["cost"], cur=cur))

        self.ev_batt.setText(f"{b['batt_kwh']:.3f} {ukwh}")
        share = int(round(100.0 * b["batt_kwh"] / b["out_kwh"])) if b["out_kwh"] > 0.001 else 0
        self.es_batt.setText(tr("ec_batt_sub", p=share))

        self.ev_pv.setText(f"{b['pv_kwh']:.3f} {ukwh}")
        saved = b["pv_kwh"] * float(self.cfg.get("tariff_day", 0.0) or 0.0)
        self.es_pv.setText(tr("ec_pv_sub", s=saved, cur=cur))

        now_h = time.localtime().tm_hour
        rate_now = core.current_tariff_rate(self.cfg, now_h)
        self.lbl_tariff_badge.setText(tr("cur_tariff", r=rate_now, cur=cur, ukwh=ukwh))

        self.daily_chart.set_days(summ.get("last_14", []))

        rows, hourly_pct = self.energy.heatmap_matrix(days=14)
        self.heatmap.set_matrix(rows, hourly_pct)

        st = core.compute_outage_stats(self.history.get("events", []))
        peak_h = max(range(24), key=lambda h: hourly_pct[h]) if any(hourly_pct) else None
        peak_txt = tr("map_peak_hour", h=peak_h, p=hourly_pct[peak_h]) if peak_h is not None else ""
        tot_s = core.fmt_minutes(st["total_min"]) if st["total_min"] else ("0 " + tr("unit_min"))
        msoc_s = f"{st['min_soc']}%" if st["min_soc"] is not None else "—"
        self.lbl_map_summary.setText(
            tr("map_summary", cnt=st["count"], tot=tot_s, mx=core.fmt_minutes(st["max_min"]), msoc=msoc_s, peak=peak_txt)
        )

    # ---- Оновлення дашборда, графіка, лічильника, трею та панелі завдань ----
    def on_update(self, m):
        self._last_metrics = m
        is_retained = bool(m.get("_retained", False))
        if not is_retained:
            self.energy.feed(m, self.cfg)
        self._refresh_energy_and_heatmap_ui()

        uw = tr("unit_w")
        uv = tr("unit_v")
        uhz = tr("unit_hz")
        uva = tr("unit_va")
        uwh = tr("unit_wh")
        ukwh = tr("unit_kwh")

        soc = m.get("soc")
        st = m.get("state", {})
        grid = st.get("grid_connected", True)
        on_batt = (grid is False)
        out_w = m.get("output_power_total") or 0
        in_w = m.get("input_power_total") or 0
        charging = bool(st.get("grid_charging") or st.get("dc_charging") or in_w > out_w + 10)

        batt_wh = int(self.cfg.get("battery_wh", 3840))
        rem_kwh = (batt_wh * soc / 100000.0) if soc is not None else None
        self.gauge.set_state(soc, on_batt, charging, rem_kwh)

        mac_f = core.format_mac(self._dev_meta.get("mac") or self.cfg.get("mac") or "")
        ch_str = tr("ch_ble") if self._channel == "ble" else tr("ch_cloud")
        self.lbl_sub.setText(
            tr("sub_updated", ch=ch_str, mac=mac_f or tr("mac_auto"), ts=time.strftime("%H:%M:%S"))
        )

        tmin, tmode = core.estimate_minutes(
            m, battery_wh=batt_wh, fallback=bool(self.cfg.get("calc_fallback_time", True))
        )
        self.lbl_time_big.setText(core.fmt_minutes(tmin, "long"))
        if tmode == "full":
            self.lbl_time_caption.setText(tr("cap_to_full"))
            if tmin:
                eta = (datetime.datetime.now() + datetime.timedelta(minutes=tmin)).strftime("%H:%M")
                self.lbl_time_eta.setText(tr("eta_full_at", eta=eta))
            else:
                self.lbl_time_eta.setText(tr("eta_charging"))
        elif tmode == "empty":
            self.lbl_time_caption.setText(tr("cap_batt_left"))
            if tmin:
                eta = (datetime.datetime.now() + datetime.timedelta(minutes=tmin)).strftime("%H:%M")
                self.lbl_time_eta.setText(tr("eta_empty_at", w=out_w, uw=uw, eta=eta))
            else:
                self.lbl_time_eta.setText(tr("eta_on_batt"))
        else:
            self.lbl_time_caption.setText(tr("cap_reserve"))
            if tmin:
                self.lbl_time_eta.setText(tr("eta_standby_est", w=out_w, uw=uw, t=core.fmt_minutes(tmin)))
            else:
                self.lbl_time_eta.setText(tr("eta_standby_idle"))

        net = in_w - out_w
        if net > 10:
            self.lbl_net_flow.setText(tr("flow_charge", net=net, inp=in_w, out=out_w, uw=uw))
        elif net < -10:
            self.lbl_net_flow.setText(tr("flow_discharge", net=net, out=out_w, uw=uw))
        else:
            self.lbl_net_flow.setText(tr("flow_passthrough", inp=in_w, out=out_w, uw=uw))

        self.b_grid.set_active(not on_batt, self.cfg, warn=on_batt)
        self.b_grid.setText(tr("port_grid_no") if on_batt else tr("port_grid_ok"))
        self.b_ac.set_active(st.get("ac_output"), self.cfg)
        self.b_dc.set_active(st.get("dc_output"), self.cfg)
        self.b_usb.set_active(st.get("usb_output"), self.cfg)
        self.b_led.set_active(st.get("led_output"), self.cfg)
        self.b_eco.set_active(st.get("eco_mode"), self.cfg)

        extra = m.get("extra_batteries")
        if extra:
            parts = [f"{k}: {v}%" for k, v in extra.items()]
            self.lbl_extra_batt.setText(tr("extra_batt", val="  ·  ".join(parts)))
            self.lbl_extra_batt.setVisible(True)
        else:
            self.lbl_extra_batt.setVisible(False)

        ac_out_w = m.get("ac_output_power", 0)
        dc_usb_w = m.get("dc_usb_power", 0)
        self.v_out.setText(f"{out_w} {uw}")
        self.s_out.setText(tr("card_out_sub", ac=ac_out_w, dc=dc_usb_w, uw=uw))

        self.v_in.setText(f"{in_w} {uw}")
        self.s_in.setText(tr(
            "card_in_sub",
            ac=m.get("ac_input_power", 0),
            dc=m.get("dc_input_power", 0),
            usb=m.get("usbc_input_power", 0),
            uw=uw,
        ))

        self.v_ac.setText(f"{m.get('ac_out_voltage', '—')} {uv}  ·  {m.get('ac_out_freq', '—')} {uhz}")
        va = m.get("inverter_va")
        inv_w = m.get("inverter_power", ac_out_w)
        self.s_ac.setText(
            tr("card_ac_sub", w=inv_w, uw=uw)
            + (tr("card_ac_sub_va", va=va, uva=uva) if va is not None else "")
        )

        in_v = m.get("ac_in_voltage", 0)
        in_f = m.get("ac_in_freq", 0)
        self.v_net.setText(tr("card_net_off") if on_batt and not in_v else f"{in_v} {uv}  ·  {in_f} {uhz}")
        pv_kwh = m.get("pv_total_kwh")
        if rem_kwh is not None:
            sub_net = tr("card_net_sub", kwh=rem_kwh, ukwh=ukwh)
            sub_net += tr("card_net_pv", pv=pv_kwh, ukwh=ukwh) if pv_kwh else f"  ({batt_wh} {uwh})"
            self.s_net.setText(sub_net)
        else:
            self.s_net.setText("—")

        self.chart.push(out_w, in_w)
        outs = [s[1] for s in self.chart.samples]
        if outs:
            avg_w = int(round(sum(outs) / len(outs)))
            max_w = int(round(max(outs)))
            self.lbl_chart_stats.setText(tr("chart_stats", cur=out_w, avg=avg_w, mx=max_w, uw=uw))

        if on_batt and self.outage_since is None:
            self.outage_since = time.time()
        elif not on_batt:
            self.outage_since = None
        self._update_outage_banner(on_batt)

        low_thr = int(self.cfg.get("low_soc_threshold", 20))
        crit_thr = int(self.cfg.get("crit_soc_threshold", 10))
        self.tray.setIcon(
            make_tray_icon(
                soc, tmin, on_batt, charging,
                style=self.cfg.get("tray_icon_style", "two_line"),
                low_thr=low_thr, crit_thr=crit_thr
            )
        )
        if self.cfg.get("tray_second_icon", False):
            self.tray_time.setIcon(make_time_tray_icon(tmin, on_batt))
            self.tray_time.setToolTip(
                f"{tr('tip_time_line', t=core.fmt_minutes(tmin))} "
                f"({tr('pill_on_batt') if on_batt else tr('pill_on_grid')})"
            )
            if not self.tray_time.isVisible():
                self.tray_time.show()
        elif self.tray_time.isVisible():
            self.tray_time.hide()

        soc_fmt = (f"{soc:.1f}%" if self.cfg.get("soc_decimals", True) and soc is not None and (soc % 1 != 0)
                   else (f"{int(round(soc))}%" if soc is not None else "—"))
        state_lbl = tr("tip_on_batt_caps") if on_batt else tr("pill_on_grid")
        tip_lines = [f"{self.lbl_title.text()} ({state_lbl} · {ch_str})"]
        tshow = self.cfg.get("tray_show", [])
        if "soc" in tshow:
            tip_lines.append(
                tr("tip_soc_line", soc=soc_fmt) + (f" (~{rem_kwh:.2f} {ukwh})" if rem_kwh else "")
            )
        if "time" in tshow:
            tip_lines.append(tr("tip_time_line", t=core.fmt_minutes(tmin)))
        if "power" in tshow:
            tip_lines.append(tr("tip_pwr_line", out=out_w, inp=in_w, uw=uw))
        if "voltage" in tshow:
            tip_lines.append(tr("tip_vol_line", inv=in_v, outv=m.get("ac_out_voltage", "—"), uv=uv))
        tip_text = "\n".join(tip_lines)
        self.tray.setToolTip(tip_text)

        self.pill.set_metrics(soc, tmin, tmode, out_w, in_w, on_batt, charging, True)
        self.pill.setToolTip(tip_text)

        self.setWindowTitle(f"{soc_fmt} · {core.fmt_minutes(tmin, 'compact')} · {out_w}{uw} — {core.APP_NAME}")

    # ---- Сповіщення Windows ----
    def notify_user(self, title, msg, kind="warning", ms=10000):
        if self.cfg.get("notify_sound", True):
            play_alert_sound(kind)

        if self.cfg.get("notify_win_toast", True):
            qt_icon = {
                "critical": QSystemTrayIcon.Critical,
                "warning":  QSystemTrayIcon.Warning,
                "success":  QSystemTrayIcon.Information,
                "info":     QSystemTrayIcon.Information,
            }.get(kind, QSystemTrayIcon.Information)
            self.tray.showMessage(title, msg, qt_icon, ms)

        if self.cfg.get("notify_popup_card", True):
            PopupToast.show_toast(title, msg, kind=kind, duration_ms=ms, on_click=self._show_and_raise)

    def send_test_notification(self, thr=20):
        tmin, _ = core.estimate_minutes(self._last_metrics, int(self.cfg.get("battery_wh", 3840)))
        rem = core.fmt_minutes(tmin) if tmin else core.fmt_minutes(95)
        self.notify_user(
            tr("test_notif_title", thr=thr),
            tr("test_notif_msg", thr=thr, rem=rem),
            kind="warning",
            ms=9000,
        )

    # ---- Події та історія ----
    def on_event(self, ev):
        t = ev["type"]
        ts = ev["ts"]
        soc = ev.get("soc")
        load = ev.get("load")
        uw = tr("unit_w")
        tmin, _ = core.estimate_minutes(self._last_metrics, int(self.cfg.get("battery_wh", 3840)))
        rem_str = tr("ev_rem_part", t=core.fmt_minutes(tmin)) if tmin else ""

        if t == "outage_start":
            self.outage_since = time.time()
            title = tr("ev_outage_title")
            msg = tr("ev_outage_msg", load=load, uw=uw, soc=soc, rem=rem_str)
            self._add_event_item(ts, title, msg, "#ef4444")
            if self.cfg.get("notify_outage", True):
                self.notify_user(title, msg, kind="critical", ms=12000)

        elif t == "outage_end":
            dur_sec = int(time.time() - self.outage_since) if self.outage_since else None
            if dur_sec is not None:
                ev["duration_sec"] = dur_sec
            dur_txt = tr("ev_restore_dur", t=core.fmt_minutes(dur_sec // 60)) if dur_sec and dur_sec >= 60 else ""
            self.outage_since = None
            title = tr("ev_restore_title")
            msg = tr("ev_restore_msg", dur=dur_txt, soc=soc)
            self._add_event_item(ts, title, msg, "#22c55e")
            if self.cfg.get("notify_restore", True):
                self.notify_user(title, msg, kind="success", ms=9000)

        elif t == "low_soc":
            title = tr("ev_low_title", soc=soc)
            msg = tr("ev_low_msg", soc=soc, load=load, uw=uw, rem=rem_str)
            self._add_event_item(ts, title, msg, "#f59e0b")
            if self.cfg.get("notify_low_soc", True):
                self.notify_user(title, msg, kind="warning", ms=12000)

        elif t == "crit_soc":
            title = tr("ev_crit_title", soc=soc)
            msg = tr("ev_crit_msg", soc=soc, load=load, uw=uw, rem=rem_str)
            self._add_event_item(ts, title, msg, "#ef4444")
            if self.cfg.get("notify_crit_soc", True):
                self.notify_user(title, msg, kind="critical", ms=15000)

        elif t == "full_soc":
            title = tr("ev_full_title")
            msg = tr("ev_full_msg", soc=soc)
            self._add_event_item(ts, title, msg, "#22c55e")
            if self.cfg.get("notify_full_soc", False):
                self.notify_user(title, msg, kind="success", ms=8000)

        elif t == "high_load":
            title = tr("ev_load_title")
            msg = tr("ev_load_msg", load=load, uw=uw, soc=soc)
            self._add_event_item(ts, title, msg, "#f97316")
            if self.cfg.get("notify_high_load", False):
                self.notify_user(title, msg, kind="warning", ms=10000)

        self.history.setdefault("events", []).insert(0, ev)
        self.history["events"] = self.history["events"][:1000]
        core.save_history(self.history)
        self._refresh_energy_and_heatmap_ui()

    def _add_event_item(self, ts, title, msg, color):
        item = QListWidgetItem(f"{ts.replace('T', ' ')}   {title}\n    {msg}")
        item.setForeground(QColor(color))
        self.events_list.insertItem(0, item)

    def _load_events_history(self):
        self.events_list.clear()
        uw = tr("unit_w")
        for ev in reversed(self.history.get("events", [])[:150]):
            t = ev.get("type")
            ts = ev.get("ts", "")
            soc = ev.get("soc")
            mapping = {
                "outage_start": (tr("ev_outage_title"), "#ef4444"),
                "outage_end":   (tr("ev_restore_title"), "#22c55e"),
                "low_soc":      (tr("ev_low_title", soc=soc), "#f59e0b"),
                "crit_soc":     (tr("ev_crit_title", soc=soc), "#ef4444"),
                "full_soc":     (tr("ev_full_title"), "#22c55e"),
                "high_load":    (tr("ev_load_title"), "#f97316"),
            }
            title, col = mapping.get(t, (str(t), "#94a3b8"))
            parts = [tr("ev_hist_soc", soc=soc)]
            if ev.get("load") is not None:
                parts.append(tr("ev_hist_load", w=ev.get("load"), uw=uw))
            if ev.get("duration_sec"):
                parts.append(tr("ev_hist_dur", t=core.fmt_minutes(ev["duration_sec"] // 60)))
            self._add_event_item(ts, title, " · ".join(parts), col)

    def on_log_line(self, ts, msg):
        low = msg.lower()
        if "error" in low or "reject" in low or "fail" in low:
            col = "#f87171"
        elif "ble" in low or "bluetooth" in low:
            col = "#38bdf8"
        elif "ok" in low or "connected" in low or "devices via" in low:
            col = "#4ade80"
        else:
            col = "#94a3b8"
        item = QListWidgetItem(f"{ts}  {msg}")
        item.setForeground(QColor(col))
        self.tech_log.insertItem(0, item)
        while self.tech_log.count() > 300:
            self.tech_log.takeItem(self.tech_log.count() - 1)

    def _copy_tech_log(self):
        lines = [self.tech_log.item(i).text() for i in range(self.tech_log.count())]
        QApplication.clipboard().setText("\n".join(lines))

    # ---- Експорт та скидання ----
    def export_history_csv(self):
        path, _ = QFileDialog.getSaveFileName(
            self, tr("dlg_exp_title"), "brightems_events.csv", "CSV (*.csv)"
        )
        if not path:
            return
        try:
            with open(path, "w", newline="", encoding="utf-8-sig") as f:
                w = csv.writer(f, delimiter=";")
                w.writerow(tr("csv_headers").split(";"))
                for ev in self.history.get("events", []):
                    w.writerow([
                        ev.get("ts", ""), ev.get("type", ""),
                        ev.get("soc", ""), ev.get("load", ""), ev.get("duration_sec", "")
                    ])
            QMessageBox.information(self, tr("dlg_exp_ok_t"), tr("dlg_exp_ok_m", path=path))
        except Exception as e:
            QMessageBox.warning(self, tr("dlg_exp_err"), str(e))

    def clear_history(self):
        ans = QMessageBox.question(
            self, tr("dlg_clr_t"), tr("dlg_clr_m"),
            QMessageBox.Yes | QMessageBox.No
        )
        if ans == QMessageBox.Yes:
            self.history = {"events": []}
            core.save_history(self.history)
            self.events_list.clear()
            self._refresh_energy_and_heatmap_ui()

    def reset_energy(self):
        ans = QMessageBox.question(
            self, tr("dlg_rst_t"), tr("dlg_rst_m"),
            QMessageBox.Yes | QMessageBox.No
        )
        if ans == QMessageBox.Yes:
            self.energy.reset_all()
            self._refresh_energy_and_heatmap_ui()

    # ---- Налаштування ----
    def open_settings(self):
        dlg = SettingsDialog(self.cfg, self)
        dlg.test_notification_requested.connect(self.send_test_notification)
        dlg.export_csv_requested.connect(self.export_history_csv)
        dlg.clear_history_requested.connect(self.clear_history)
        dlg.reset_energy_requested.connect(self.reset_energy)
        if dlg.exec() == QDialog.Accepted:
            conn_keys = (
                "auth_mode", "email", "password", "session_token", "access_token", "mac",
                "connection_mode", "ble_address", "ble_poll_interval", "cloud_retry_min",
                "host", "port", "transport", "ws_path", "tls", "poll_interval", "stale_timeout"
            )
            old_conn = tuple(self.cfg.get(k) for k in conn_keys)
            new_cfg = dlg.result_config()
            set_autostart(new_cfg.get("autostart", False))
            self.cfg = new_cfg
            i18n.set_lang(new_cfg.get("language", "uk"))
            core.save_config(new_cfg)

            self.btn_pill_toggle.blockSignals(True)
            self.btn_pill_toggle.setChecked(bool(new_cfg.get("taskbar_widget", True)))
            self.btn_pill_toggle.blockSignals(False)

            if new_cfg.get("station_name"):
                self.lbl_title.setText(new_cfg["station_name"])

            self._apply_window_flags()
            self._apply_theme()
            self.retranslate_ui()

            new_conn = tuple(new_cfg.get(k) for k in conn_keys)
            if new_conn != old_conn:
                self.start_monitor()
            elif self.monitor:
                self.monitor.cfg = self.cfg

    # ---- Закриття і вихід ----
    def closeEvent(self, e):
        if self.cfg.get("close_to_tray", True):
            e.ignore()
            self.hide()
            return
        self.quit_app()

    def quit_app(self):
        self.energy.flush()
        if self.monitor:
            self.monitor.stop()
        if self.pill:
            self.pill.hide()
            self.pill.close()
        self.tray.hide()
        self.tray_time.hide()
        QApplication.quit()


def _load_app_icon():
    bases = []
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        bases.append(sys._MEIPASS)
    bases.append(os.path.dirname(os.path.abspath(__file__)))
    for b in bases:
        p = os.path.join(b, "icon.ico")
        if os.path.exists(p):
            ic = QIcon(p)
            if not ic.isNull():
                return ic
    return make_tray_icon(100, style="battery")


def main():
    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("BrightEMS.Monitor.v2")
        except Exception:
            pass
    app = QApplication(sys.argv)
    app.setApplicationName(f"{core.APP_NAME} v{core.APP_VERSION}")
    app.setQuitOnLastWindowClosed(False)
    app_ico = _load_app_icon()
    app.setWindowIcon(app_ico)
    w = MainWindow()
    w.setWindowIcon(app_ico)
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
