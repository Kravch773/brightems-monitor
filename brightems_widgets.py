# -*- coding: utf-8 -*-
"""
brightems_widgets.py — визуальные компоненты BrightEMS Monitor v2:
  • Палитры тем и акцентов
  • Генераторы иконок системного трея (3 стиля + иконка времени)
  • TaskbarPill — виджет процента заряда и остатка времени возле трея на панели задач Windows 11/10
  • PopupToast — гарантированное всплывающее уведомление поверх экрана (не блокируется Focus Assist)
  • SocGauge, PortBadge, PowerChart — современные виджеты главного дашборда
"""
import sys
import time
import ctypes
from ctypes import wintypes

from PySide6.QtCore import Qt, QTimer, QRectF, QPointF, QPoint, QSize, Signal
from PySide6.QtGui import (
    QIcon, QPixmap, QPainter, QColor, QFont, QPen, QBrush,
    QPainterPath, QLinearGradient, QRadialGradient, QFontMetrics, QGuiApplication, QCursor
)
from PySide6.QtWidgets import (
    QWidget, QFrame, QLabel, QHBoxLayout, QVBoxLayout, QPushButton, QApplication
)

import brightems_core as core
import brightems_i18n as i18n


# ----------------------------------------------------------------------------
#  Темы и цвета
# ----------------------------------------------------------------------------
THEMES = {
    "obsidian": {
        "name": "Тёмная (Obsidian)",
        "bg": "#0d1117",
        "card": "#161b22",
        "card_alt": "#1c222b",
        "border": "#262e3a",
        "fg": "#f0f6fc",
        "sub": "#8b949e",
        "muted": "#30363d",
        "pill_bg": "#181d25",
    },
    "midnight": {
        "name": "Полночь (OLED)",
        "bg": "#05070a",
        "card": "#0d1117",
        "card_alt": "#131922",
        "border": "#1f2937",
        "fg": "#f9fafb",
        "sub": "#9ca3af",
        "muted": "#1f2937",
        "pill_bg": "#0c1017",
    },
    "graphite": {
        "name": "Графит (Windows 11)",
        "bg": "#181a1f",
        "card": "#21252b",
        "card_alt": "#282c34",
        "border": "#333842",
        "fg": "#eef2f7",
        "sub": "#9da5b4",
        "muted": "#323842",
        "pill_bg": "#20232a",
    },
    "light": {
        "name": "Светлая",
        "bg": "#f2f5f9",
        "card": "#ffffff",
        "card_alt": "#f8fafc",
        "border": "#dce2ec",
        "fg": "#0f172a",
        "sub": "#64748b",
        "muted": "#e2e8f0",
        "pill_bg": "#ffffff",
    },
}

ACCENTS = {
    "cyan":    {"main": "#0ea5e9", "hover": "#38bdf8", "soft": "#0369a1"},
    "emerald": {"main": "#10b981", "hover": "#34d399", "soft": "#047857"},
    "violet":  {"main": "#8b5cf6", "hover": "#a78bfa", "soft": "#6d28d9"},
    "amber":   {"main": "#f59e0b", "hover": "#fbbf24", "soft": "#b45309"},
}


def get_theme(cfg):
    return THEMES.get(cfg.get("theme", "obsidian"), THEMES["obsidian"])


def get_accent(cfg):
    return ACCENTS.get(cfg.get("accent_color", "cyan"), ACCENTS["cyan"])


def soc_color(soc, on_battery=False, low_thr=20, crit_thr=10):
    if soc is None:
        return QColor("#8b949e")
    if soc <= crit_thr:
        return QColor("#ef4444")
    if soc <= low_thr:
        return QColor("#f97316" if not on_battery else "#ef4444")
    if soc <= 45:
        return QColor("#eab308")
    return QColor("#22c55e")


# ----------------------------------------------------------------------------
#  Иконки системного трея (64x64 HiDPI)
# ----------------------------------------------------------------------------
def make_tray_icon(soc, tmin=None, on_battery=False, charging=False,
                   style="two_line", low_thr=20, crit_thr=10):
    px = QPixmap(64, 64)
    px.fill(Qt.transparent)
    p = QPainter(px)
    p.setRenderHint(QPainter.Antialiasing)
    p.setRenderHint(QPainter.TextAntialiasing)
    col = soc_color(soc, on_battery, low_thr, crit_thr)

    if style == "battery":
        # Вертикальная батарея с уровнем заряда и цифрой %
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(20, 24, 31, 240))
        p.drawRoundedRect(2, 2, 60, 60, 14, 14)

        # Контакт сверху
        p.setBrush(col)
        p.drawRoundedRect(23, 5, 18, 5, 2, 2)
        # Корпус
        p.setPen(QPen(col, 3.5))
        p.setBrush(QColor(15, 18, 24, 220))
        p.drawRoundedRect(11, 11, 42, 47, 7, 7)
        # Заполнение
        pct = max(0.0, min(100.0, float(soc or 0))) / 100.0
        fh = int(round(39 * pct))
        if fh > 0:
            c_fill = QColor(col)
            c_fill.setAlpha(185)
            p.setPen(Qt.NoPen)
            p.setBrush(c_fill)
            p.drawRoundedRect(15, 15 + (39 - fh), 34, fh, 4, 4)

        p.setPen(QColor("#ffffff"))
        txt = "—" if soc is None else f"{int(round(soc))}"
        p.setFont(QFont("Segoe UI", 17 if (soc or 0) < 100 else 13, QFont.Bold))
        p.drawText(QRectF(11, 13, 42, 44), Qt.AlignCenter, txt)

    elif style == "two_line":
        # Двухстрочная иконка: сверху крупно %, снизу остаток времени (7:51 / 45м)
        bg = QColor(45, 14, 18, 245) if on_battery else QColor(20, 25, 33, 245)
        p.setPen(QPen(col, 3.5))
        p.setBrush(bg)
        p.drawRoundedRect(2, 2, 60, 60, 13, 13)

        # Полоска прогресса заряда посередине/снизу
        p.setPen(Qt.NoPen)
        txt_top = "—" if soc is None else f"{int(round(soc))}%"
        txt_bot = core.fmt_minutes(tmin, "tiny")

        p.setPen(QColor("#ffffff"))
        f_top = QFont("Segoe UI", 15 if (soc or 0) < 100 else 13, QFont.Bold)
        p.setFont(f_top)
        p.drawText(QRectF(3, 5, 58, 27), Qt.AlignCenter, txt_top)

        p.setPen(col if tmin else QColor("#94a3b8"))
        f_bot = QFont("Segoe UI", 13, QFont.DemiBold)
        p.setFont(f_bot)
        p.drawText(QRectF(3, 31, 58, 26), Qt.AlignCenter, txt_bot)

    else:
        # Классическое кольцо с процентом
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(22, 27, 34, 240))
        p.drawRoundedRect(2, 2, 60, 60, 16, 16)
        p.setPen(QPen(QColor(55, 65, 81), 5.5))
        rect = QRectF(8.5, 8.5, 47, 47)
        p.drawArc(rect, 0, 360 * 16)

        pen = QPen(col, 6)
        pen.setCapStyle(Qt.RoundCap)
        p.setPen(pen)
        span = int(360 * max(0.0, min(100.0, float(soc or 0))) / 100.0)
        p.drawArc(rect, 90 * 16, -span * 16)

        p.setPen(QColor("#ffffff"))
        p.setFont(QFont("Segoe UI", 19 if (soc or 0) < 100 else 14, QFont.Bold))
        txt = "—" if soc is None else f"{int(round(soc))}"
        p.drawText(px.rect(), Qt.AlignCenter, txt)

    # Индикатор статуса в правом верхнем углу для ring/battery
    if style != "two_line":
        if on_battery:
            p.setBrush(QColor("#ef4444"))
            p.setPen(QPen(QColor("#0d1117"), 1.5))
            p.drawEllipse(46, 4, 14, 14)
        elif charging:
            p.setBrush(QColor("#22c55e"))
            p.setPen(QPen(QColor("#0d1117"), 1.5))
            p.drawEllipse(46, 4, 14, 14)

    p.end()
    return QIcon(px)


def make_time_tray_icon(tmin, on_battery=False):
    """Вторая опциональная иконка трея — специально для остатка времени."""
    px = QPixmap(64, 64)
    px.fill(Qt.transparent)
    p = QPainter(px)
    p.setRenderHint(QPainter.Antialiasing)
    bg = QColor(48, 16, 20, 245) if on_battery else QColor(20, 25, 33, 245)
    border = QColor("#ef4444") if on_battery else QColor("#38bdf8")
    p.setPen(QPen(border, 3))
    p.setBrush(bg)
    p.drawRoundedRect(2, 2, 60, 60, 13, 13)

    if not tmin or tmin <= 0:
        p.setPen(QColor("#94a3b8"))
        p.setFont(QFont("Segoe UI", 18, QFont.Bold))
        p.drawText(px.rect(), Qt.AlignCenter, "—")
    else:
        h, m = divmod(int(round(tmin)), 60)
        l = i18n.get_lang()
        h_s, m_s, min_s = {
            "uk": ("г", "хв", "хв"),
            "ru": ("ч", "м", "мин"),
            "en": ("h", "m", "min"),
        }.get(l, ("г", "хв", "хв"))
        top = f"{h}{h_s}" if h > 0 else f"{m}"
        bot = f"{m:02d}{m_s}" if h > 0 else min_s
        p.setPen(QColor("#ffffff"))
        p.setFont(QFont("Segoe UI", 16, QFont.Bold))
        p.drawText(QRectF(3, 5, 58, 28), Qt.AlignCenter, top)
        p.setPen(border)
        p.setFont(QFont("Segoe UI", 12, QFont.DemiBold))
        p.drawText(QRectF(3, 31, 58, 25), Qt.AlignCenter, bot)
    p.end()
    return QIcon(px)


# ----------------------------------------------------------------------------
#  Win32 помощники для виджета на панели задач возле трея
# ----------------------------------------------------------------------------
if sys.platform == "win32":
    _u32 = ctypes.windll.user32
    _u32.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
    _u32.FindWindowW.restype = wintypes.HWND
    _u32.FindWindowExW.argtypes = [wintypes.HWND, wintypes.HWND, wintypes.LPCWSTR, wintypes.LPCWSTR]
    _u32.FindWindowExW.restype = wintypes.HWND
    _u32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
    _u32.GetWindowRect.restype = wintypes.BOOL
    _u32.GetForegroundWindow.argtypes = []
    _u32.GetForegroundWindow.restype = wintypes.HWND
    _u32.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    _u32.GetClassNameW.restype = ctypes.c_int
    _u32.SetWindowPos.argtypes = [
        wintypes.HWND, wintypes.HWND,
        ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, wintypes.UINT
    ]
    _u32.SetWindowPos.restype = wintypes.BOOL

HWND_TOPMOST = wintypes.HWND(-1)
SWP_NOSIZE = 0x0001
SWP_NOMOVE = 0x0002
SWP_NOACTIVATE = 0x0010
SWP_SHOWWINDOW = 0x0040


def _win32_taskbar_rects():
    """Возвращает (tb_rect, tray_rect) в физических пикселях экрана или (None, None)."""
    if sys.platform != "win32":
        return None, None
    try:
        tb = _u32.FindWindowW("Shell_TrayWnd", None)
        if not tb:
            return None, None
        r_tb = wintypes.RECT()
        if not _u32.GetWindowRect(tb, ctypes.byref(r_tb)):
            return None, None
        if r_tb.right <= r_tb.left or r_tb.bottom <= r_tb.top:
            return None, None
        tn = _u32.FindWindowExW(tb, None, "TrayNotifyWnd", None)
        r_tn = wintypes.RECT()
        if tn and _u32.GetWindowRect(tn, ctypes.byref(r_tn)) and r_tn.right > r_tn.left:
            return (r_tb.left, r_tb.top, r_tb.right, r_tb.bottom), (r_tn.left, r_tn.top, r_tn.right, r_tn.bottom)
        return (r_tb.left, r_tb.top, r_tb.right, r_tb.bottom), None
    except Exception:
        return None, None


def _is_foreground_fullscreen():
    """Проверяет, занят ли экран полноэкранным приложением (игра, видео)."""
    if sys.platform != "win32":
        return False
    try:
        fg = _u32.GetForegroundWindow()
        if not fg:
            return False
        buf = ctypes.create_unicode_buffer(64)
        _u32.GetClassNameW(fg, buf, 64)
        cls = buf.value
        if cls in ("Progman", "WorkerW", "Shell_TrayWnd", "Shell_SecondaryTrayWnd",
                   "Windows.UI.Core.CoreWindow", "XamlExplorerHostIslandWindow"):
            return False
        r_fg = wintypes.RECT()
        if not _u32.GetWindowRect(fg, ctypes.byref(r_fg)):
            return False
        tb_rect, _ = _win32_taskbar_rects()
        if not tb_rect:
            return False
        # Если активное окно перекрывает всю ширину монитора и доходит до низа панели задач
        tb_l, _tb_t, tb_r, tb_b = tb_rect
        if r_fg.left <= tb_l and r_fg.right >= tb_r and r_fg.top <= 0 and r_fg.bottom >= tb_b:
            return True
    except Exception:
        pass
    return False


# ----------------------------------------------------------------------------
#  TaskbarPill — виджет на панели задач прямо возле системного трея (^)
# ----------------------------------------------------------------------------
class TaskbarPill(QWidget):
    clicked = Signal()
    context_requested = Signal(QPoint)
    offset_changed = Signal(int, int)

    def __init__(self, cfg):
        super().__init__(None)
        self.cfg = cfg
        self.soc = None
        self.tmin = None
        self.tmode = "idle"
        self.out_w = None
        self.in_w = None
        self.on_battery = False
        self.charging = False
        self.online = False
        self._hovered = False
        self._drag_start = None
        self._drag_orig_offset = (0, 0)
        self._dragged = False

        self.setWindowFlags(
            Qt.FramelessWindowHint
            | Qt.Tool
            | Qt.WindowStaysOnTopHint
            | Qt.WindowDoesNotAcceptFocus
        )
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        self.setMouseTracking(True)
        self.setCursor(Qt.PointingHandCursor)

        self._timer = QTimer(self)
        self._timer.timeout.connect(self.reposition)
        self._timer.start(450)
        self._recalc_size()

    def apply_config(self, cfg):
        self.cfg = cfg
        self._recalc_size()
        if cfg.get("taskbar_widget", True):
            self.reposition()
            self.show()
        else:
            self.hide()
        self.update()

    def set_metrics(self, soc, tmin, tmode, out_w, in_w, on_battery, charging, online=True):
        self.soc = soc
        self.tmin = tmin
        self.tmode = tmode
        self.out_w = out_w
        self.in_w = in_w
        self.on_battery = on_battery
        self.charging = charging
        self.online = online
        self._recalc_size()
        self.update()

    def _format_texts(self):
        dec = self.cfg.get("soc_decimals", True)
        if self.soc is None:
            soc_s = "—%"
        else:
            soc_s = f"{self.soc:.1f}%" if dec and (self.soc % 1 != 0) else f"{int(round(self.soc))}%"
        time_s = core.fmt_minutes(self.tmin, "compact")
        uw = i18n.tr("unit_w")
        pwr_s = f"{self.out_w} {uw}" if self.out_w is not None else f"— {uw}"
        fmt = self.cfg.get("taskbar_format", "soc_time")

        if fmt == "two_line":
            top = f"{soc_s} · {pwr_s}" if self.out_w is not None else soc_s
            prefix = i18n.tr("pill_pref_full") if self.tmode == "full" else i18n.tr("pill_pref_rem")
            bot = (prefix + time_s) if self.tmin else (
                i18n.tr("pill_on_batt") if self.on_battery else i18n.tr("pill_on_grid")
            )
            return top, bot
        if fmt == "soc_time_power":
            return f"{soc_s}  ·  {time_s}  ·  {pwr_s}", None
        if fmt == "soc_power":
            return f"{soc_s}  ·  {pwr_s}", None
        return f"{soc_s}  ·  {time_s}", None

    def _recalc_size(self):
        fs = int(self.cfg.get("taskbar_font_size", 10))
        top, bot = self._format_texts()
        f1 = QFont("Segoe UI", fs, QFont.DemiBold)
        fm1 = QFontMetrics(f1)
        if bot:
            f2 = QFont("Segoe UI", max(8, fs - 1), QFont.Normal)
            fm2 = QFontMetrics(f2)
            tw = max(fm1.horizontalAdvance(top), fm2.horizontalAdvance(bot))
            h = max(34, fm1.height() + fm2.height() + 6)
        else:
            tw = fm1.horizontalAdvance(top)
            h = max(30, fm1.height() + 10)
        # Симметричные отступы: 11px слева + батарея (22.4px) + зазор 7px + текст + 11px справа
        w = int(round(11.0 + 22.4 + 7.0 + tw + 11.0))
        if self.size() != QSize(w, h):
            self.setFixedSize(w, h)

    def reposition(self):
        if not self.cfg.get("taskbar_widget", True):
            if self.isVisible():
                self.hide()
            return

        if self.cfg.get("taskbar_hide_fullscreen", True) and _is_foreground_fullscreen():
            if self.isVisible():
                self.hide()
            return

        screen = QGuiApplication.primaryScreen()
        if not screen:
            return
        dpr = screen.devicePixelRatio() or 1.0
        off_x = int(self.cfg.get("taskbar_offset_x", 6))
        off_y = int(self.cfg.get("taskbar_offset_y", 0))

        tb_rect, tn_rect = _win32_taskbar_rects()
        if tb_rect:
            tb_l, tb_t, tb_r, tb_b = tb_rect
            phys_w = int(round(self.width() * dpr))
            phys_h = int(round(self.height() * dpr))
            if tn_rect:
                anchor_x = tn_rect[0]
            else:
                # Если TrayNotifyWnd скрыт (напр. кастомная оболочка), отступаем 180 физ. пикс. от правого края
                anchor_x = tb_r - int(180 * dpr)
            phys_x = anchor_x - phys_w - int(round(off_x * dpr))
            phys_y = tb_t + ((tb_b - tb_t) - phys_h) // 2 + int(round(off_y * dpr))

            # Ограничим в пределах экрана
            phys_x = max(tb_l + 4, min(tb_r - phys_w - 4, phys_x))
            if not self.isVisible():
                self.show()
            try:
                hwnd = wintypes.HWND(int(self.winId()))
                _u32.SetWindowPos(
                    hwnd, HWND_TOPMOST,
                    phys_x, phys_y, phys_w, phys_h,
                    SWP_NOACTIVATE | SWP_SHOWWINDOW
                )
                return
            except Exception:
                pass

        # Кроссплатформенный / резервный расчёт через геометрию экрана Qt
        sg = screen.geometry()
        ag = screen.availableGeometry()
        tb_h = sg.bottom() - ag.bottom()
        if tb_h < 24:
            tb_h = 48
        x = sg.right() - 210 - self.width() - off_x
        y = sg.bottom() - tb_h + (tb_h - self.height()) // 2 + off_y
        self.move(x, y)
        if not self.isVisible():
            self.show()
        self.raise_()

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.TextAntialiasing)

        w, h = self.width(), self.height()
        low_thr = int(self.cfg.get("low_soc_threshold", 20))
        crit_thr = int(self.cfg.get("crit_soc_threshold", 10))
        col = soc_color(self.soc, self.on_battery, low_thr, crit_thr)

        alpha = int(round(255 * max(50, min(100, int(self.cfg.get("taskbar_opacity", 95)))) / 100.0))
        if not self.online:
            th = get_theme(self.cfg)
            bg = QColor(42, 34, 18, alpha)
            border_col = QColor("#d97706")
        elif self.on_battery:
            bg = QColor(48, 16, 20, alpha)
            border_col = QColor("#ef4444")
        elif self.soc is not None and self.soc <= low_thr:
            bg = QColor(45, 26, 12, alpha)
            border_col = QColor("#f97316")
        else:
            th = get_theme(self.cfg)
            bg = QColor(th["pill_bg"])
            bg.setAlpha(alpha)
            border_col = QColor("#4b5563") if self._hovered else QColor(th["border"])

        rect = QRectF(1.0, 1.0, w - 2.0, h - 2.0)
        p.setPen(QPen(border_col, 1.3 if not self.on_battery else 1.7))
        p.setBrush(bg)
        p.drawRoundedRect(rect, 9, 9)

        # Мини-иконка батареи слева (оптически по центру высоты)
        pad_x = 11.0
        bx, by, bw, bh = pad_x, (h - 13.0) / 2.0, 19.0, 13.0
        p.setPen(QPen(col, 1.5))
        p.setBrush(Qt.NoBrush)
        p.drawRoundedRect(QRectF(bx, by, bw, bh), 2.8, 2.8)
        # Контакт батареи справа
        p.setPen(Qt.NoPen)
        p.setBrush(col)
        p.drawRoundedRect(QRectF(bx + bw + 1.2, by + 3.5, 2.2, 6.0), 1.0, 1.0)

        # Заполнение батареи
        if self.soc is not None:
            pct = max(0.06, min(1.0, float(self.soc) / 100.0))
            p.setBrush(col)
            p.drawRoundedRect(QRectF(bx + 2.2, by + 2.2, (bw - 4.4) * pct, bh - 4.4), 1.5, 1.5)

        # Молния поверх батареи при зарядке или работе от батареи
        if self.charging or self.on_battery:
            bolt = QPainterPath()
            cx, cy = bx + bw * 0.52, by + bh * 0.5
            bolt.moveTo(cx + 1.5, cy - 5.2)
            bolt.lineTo(cx - 3.0, cy + 0.6)
            bolt.lineTo(cx - 0.2, cy + 0.6)
            bolt.lineTo(cx - 1.5, cy + 5.2)
            bolt.lineTo(cx + 3.0, cy - 0.6)
            bolt.lineTo(cx + 0.2, cy - 0.6)
            bolt.closeSubpath()
            p.setBrush(QColor("#ffffff"))
            p.setPen(QPen(QColor(0, 0, 0, 140), 0.7))
            p.drawPath(bolt)

        # Текст: процент заряда + остаток времени (симметрично по горизонтали и cap-height по вертикали)
        th = get_theme(self.cfg)
        fg_main = QColor("#ffffff") if (self.on_battery or self.cfg.get("theme") != "light") else QColor(th["fg"])
        fg_sub = QColor("#fca5a5") if self.on_battery else QColor(th["sub"])

        fs = int(self.cfg.get("taskbar_font_size", 10))
        top, bot = self._format_texts()
        tx = pad_x + 22.4 + 7.0
        if bot:
            p.setPen(fg_main)
            p.setFont(QFont("Segoe UI", fs, QFont.DemiBold))
            p.drawText(QRectF(tx, 2.0, w - tx - pad_x, h * 0.48), Qt.AlignLeft | Qt.AlignVCenter, top)
            p.setPen(fg_sub)
            p.setFont(QFont("Segoe UI", max(8, fs - 1), QFont.Normal))
            p.drawText(QRectF(tx, h * 0.48, w - tx - pad_x, h * 0.48), Qt.AlignLeft | Qt.AlignVCenter, bot)
        else:
            f1 = QFont("Segoe UI", fs, QFont.DemiBold)
            fm1 = QFontMetrics(f1)
            p.setPen(fg_main)
            p.setFont(f1)
            baseline_y = (h + fm1.capHeight()) / 2.0
            p.drawText(QPointF(tx, baseline_y), top)

        p.end()

    def enterEvent(self, _e):
        self._hovered = True
        self.update()

    def leaveEvent(self, _e):
        self._hovered = False
        self.update()

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self._drag_start = e.globalPosition().toPoint()
            self._drag_orig_offset = (
                int(self.cfg.get("taskbar_offset_x", 6)),
                int(self.cfg.get("taskbar_offset_y", 0)),
            )
            self._dragged = False
        elif e.button() == Qt.RightButton:
            self.context_requested.emit(e.globalPosition().toPoint())

    def mouseMoveEvent(self, e):
        if self._drag_start is not None and not self.cfg.get("taskbar_locked", False):
            cur = e.globalPosition().toPoint()
            dx = cur.x() - self._drag_start.x()
            dy = cur.y() - self._drag_start.y()
            if abs(dx) > 4 or abs(dy) > 4:
                self._dragged = True
                # Движение влево увеличивает taskbar_offset_x
                new_ox = self._drag_orig_offset[0] - dx
                new_oy = max(-40, min(40, self._drag_orig_offset[1] + dy))
                self.cfg["taskbar_offset_x"] = new_ox
                self.cfg["taskbar_offset_y"] = new_oy
                self.reposition()

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.LeftButton:
            was_dragged = self._dragged
            self._drag_start = None
            self._dragged = False
            if was_dragged:
                self.offset_changed.emit(
                    int(self.cfg.get("taskbar_offset_x", 6)),
                    int(self.cfg.get("taskbar_offset_y", 0)),
                )
            else:
                self.clicked.emit()


# ----------------------------------------------------------------------------
#  PopupToast — собственное всплывающее уведомление Windows (поверх экрана)
# ----------------------------------------------------------------------------
class PopupToast(QWidget):
    _active_toasts = []

    def __init__(self, title, message, kind="warning", duration_ms=9000, on_click=None):
        super().__init__(None)
        self._on_click = on_click
        self.setWindowFlags(
            Qt.FramelessWindowHint
            | Qt.Tool
            | Qt.WindowStaysOnTopHint
            | Qt.WindowDoesNotAcceptFocus
        )
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        self.setFixedSize(360, 96)

        colors = {
            "critical": "#ef4444",
            "warning":  "#f59e0b",
            "success":  "#22c55e",
            "info":     "#0ea5e9",
        }
        self._accent = QColor(colors.get(kind, "#0ea5e9"))
        self._title = title
        self._message = message

        close_btn = QPushButton("✕", self)
        close_btn.setGeometry(326, 10, 24, 24)
        close_btn.setCursor(Qt.PointingHandCursor)
        close_btn.setStyleSheet(
            "QPushButton { background:transparent; color:#94a3b8; border:none; font-size:13px; }"
            "QPushButton:hover { color:#ffffff; }"
        )
        close_btn.clicked.connect(self.dismiss)

        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self.dismiss)
        self._timer.start(duration_ms)

    @classmethod
    def show_toast(cls, title, message, kind="warning", duration_ms=9000, on_click=None):
        t = cls(title, message, kind, duration_ms, on_click)
        cls._active_toasts = [x for x in cls._active_toasts if x.isVisible()]
        cls._active_toasts.append(t)
        cls._restack()
        t.show()
        return t

    @classmethod
    def _restack(cls):
        screen = QGuiApplication.primaryScreen()
        if not screen:
            return
        ag = screen.availableGeometry()
        y = ag.bottom() - 14
        for t in reversed(cls._active_toasts):
            y -= t.height()
            t.move(ag.right() - t.width() - 16, y)
            y -= 10

    def dismiss(self):
        if self in PopupToast._active_toasts:
            PopupToast._active_toasts.remove(self)
        self.close()
        self.deleteLater()
        PopupToast._restack()

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            if self._on_click:
                self._on_click()
            self.dismiss()

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()

        p.setPen(QPen(QColor("#2d3748"), 1.2))
        p.setBrush(QColor(17, 22, 30, 246))
        p.drawRoundedRect(QRectF(1, 1, w - 2, h - 2), 14, 14)

        # Цветная акцентная полоска слева
        p.setPen(Qt.NoPen)
        p.setBrush(self._accent)
        p.drawRoundedRect(QRectF(1, 10, 5, h - 20), 2.5, 2.5)

        p.setPen(QColor("#f8fafc"))
        p.setFont(QFont("Segoe UI", 11, QFont.Bold))
        p.drawText(QRectF(18, 12, w - 52, 24), Qt.AlignLeft | Qt.AlignVCenter, self._title)

        p.setPen(QColor("#cbd5e1"))
        p.setFont(QFont("Segoe UI", 10))
        p.drawText(
            QRectF(18, 36, w - 32, h - 46),
            Qt.AlignLeft | Qt.AlignTop | Qt.TextWordWrap,
            self._message,
        )
        p.end()


# ----------------------------------------------------------------------------
#  Виджеты главного окна v2 (SocGauge, PortBadge, PowerChart)
# ----------------------------------------------------------------------------
class SocGauge(QWidget):
    def __init__(self, cfg):
        super().__init__()
        self.cfg = cfg
        self.soc = None
        self.on_battery = False
        self.charging = False
        self.rem_kwh = None
        self.setFixedSize(205, 205)

    def set_state(self, soc, on_battery, charging, rem_kwh=None):
        self.soc = soc
        self.on_battery = on_battery
        self.charging = charging
        self.rem_kwh = rem_kwh
        self.update()

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        th = get_theme(self.cfg)
        low_thr = int(self.cfg.get("low_soc_threshold", 20))
        crit_thr = int(self.cfg.get("crit_soc_threshold", 10))
        col = soc_color(self.soc, self.on_battery, low_thr, crit_thr)

        side = min(w, h) - 24
        rect = QRectF((w - side) / 2, (h - side) / 2, side, side)

        # Мягкое радиальное свечение внутри кольца
        glow = QRadialGradient(QPointF(w / 2, h / 2), side * 0.5)
        gc = QColor(col)
        gc.setAlpha(38 if self.soc is not None else 10)
        glow.setColorAt(0.0, gc)
        gc0 = QColor(col)
        gc0.setAlpha(0)
        glow.setColorAt(1.0, gc0)
        p.setPen(Qt.NoPen)
        p.setBrush(QBrush(glow))
        p.drawEllipse(rect)

        # Фоновая дуга (подкова 270 градусов)
        start_angle = 225 * 16
        total_span = -270 * 16
        track_pen = QPen(QColor(th["muted"]), 13)
        track_pen.setCapStyle(Qt.RoundCap)
        p.setPen(track_pen)
        p.drawArc(rect, start_angle, total_span)

        # Активная дуга заряда
        if self.soc is not None and self.soc > 0:
            pct = max(0.0, min(100.0, float(self.soc))) / 100.0
            val_pen = QPen(col, 13)
            val_pen.setCapStyle(Qt.RoundCap)
            p.setPen(val_pen)
            p.drawArc(rect, start_angle, int(total_span * pct))

        # Центральный текст %
        p.setPen(QColor(th["fg"]))
        dec = self.cfg.get("soc_decimals", True)
        if self.soc is None:
            txt = "—"
        else:
            txt = f"{self.soc:.1f}%" if dec and (self.soc % 1 != 0) else f"{int(round(self.soc))}%"
        p.setFont(QFont("Segoe UI", 31, QFont.Bold))
        p.drawText(rect.adjusted(0, -14, 0, -14), Qt.AlignCenter, txt)

        # Запас в кВт·год / кВт·ч / kWh
        p.setPen(QColor(th["sub"]))
        p.setFont(QFont("Segoe UI", 10, QFont.Medium))
        kwh_txt = (
            f"≈ {self.rem_kwh:.2f} {i18n.tr('unit_kwh')}"
            if self.rem_kwh is not None else i18n.tr("gauge_waiting")
        )
        p.drawText(rect.adjusted(0, 44, 0, 0), Qt.AlignHCenter | Qt.AlignVCenter, kwh_txt)

        # Нижний статус-бейдж
        if self.on_battery:
            badge_txt, badge_col = i18n.tr("badge_on_batt"), QColor("#ef4444")
        elif self.charging:
            badge_txt, badge_col = i18n.tr("badge_charging"), QColor("#22c55e")
        else:
            badge_txt, badge_col = i18n.tr("badge_on_grid"), QColor(get_accent(self.cfg)["main"])

        p.setFont(QFont("Segoe UI", 9, QFont.Bold))
        bw = QFontMetrics(p.font()).horizontalAdvance(badge_txt) + 20
        brect = QRectF((w - bw) / 2, h - 34, bw, 22)
        bg_b = QColor(badge_col)
        bg_b.setAlpha(36)
        p.setPen(QPen(badge_col, 1.0))
        p.setBrush(bg_b)
        p.drawRoundedRect(brect, 11, 11)
        p.setPen(badge_col)
        p.drawText(brect, Qt.AlignCenter, badge_txt)
        p.end()


class PortBadge(QLabel):
    def __init__(self, text):
        super().__init__(text)
        self.active = False
        self.setAlignment(Qt.AlignCenter)
        self.setFixedHeight(26)
        self.setMinimumWidth(58)

    def set_active(self, active, cfg, warn=False):
        self.active = bool(active)
        th = get_theme(cfg)
        acc = get_accent(cfg)["main"]
        if warn:
            self.setStyleSheet(
                "background:rgba(239,68,68,0.18); color:#fca5a5; border:1px solid #ef4444;"
                " border-radius:8px; padding:2px 9px; font-size:11px; font-weight:600;"
            )
        elif self.active:
            self.setStyleSheet(
                f"background:rgba(34,197,94,0.16); color:#4ade80; border:1px solid #22c55e;"
                f" border-radius:8px; padding:2px 9px; font-size:11px; font-weight:600;"
            )
        else:
            self.setStyleSheet(
                f"background:{th['card_alt']}; color:{th['sub']}; border:1px solid {th['border']};"
                f" border-radius:8px; padding:2px 9px; font-size:11px; font-weight:500;"
            )


class PowerChart(QWidget):
    """Двухканальный график мощности (Выход Вт + Вход Вт) с интерактивным наведением."""
    def __init__(self, cfg):
        super().__init__()
        self.cfg = cfg
        self.samples = []  # список (ts_str, out_w, in_w)
        self._hover_x = None
        self.setMinimumHeight(115)
        self.setMouseTracking(True)

    def push(self, out_w, in_w):
        limit = max(30, int(self.cfg.get("chart_points", 180)))
        self.samples.append((time.strftime("%H:%M:%S"), float(out_w or 0), float(in_w or 0)))
        if len(self.samples) > limit:
            self.samples = self.samples[-limit:]
        self.update()

    def clear_data(self):
        self.samples.clear()
        self.update()

    def mouseMoveEvent(self, e):
        self._hover_x = e.position().x()
        self.update()

    def leaveEvent(self, _e):
        self._hover_x = None
        self.update()

    def _draw_series(self, p, vals, mx, left, top, cw, ch, color_hex):
        n = len(vals)
        if n < 2:
            return
        col = QColor(color_hex)
        path = QPainterPath()
        fill = QPainterPath()
        for i, v in enumerate(vals):
            x = left + cw * i / (n - 1)
            y = top + ch - ch * min(1.0, max(0.0, v / mx))
            if i == 0:
                path.moveTo(x, y)
                fill.moveTo(x, top + ch)
                fill.lineTo(x, y)
            else:
                path.lineTo(x, y)
                fill.lineTo(x, y)
        fill.lineTo(left + cw, top + ch)
        fill.closeSubpath()
        grad = QLinearGradient(0, top, 0, top + ch)
        c1 = QColor(col)
        c1.setAlpha(68)
        c2 = QColor(col)
        c2.setAlpha(0)
        grad.setColorAt(0, c1)
        grad.setColorAt(1, c2)
        p.fillPath(fill, QBrush(grad))
        p.setPen(QPen(col, 2.0))
        p.drawPath(path)

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        th = get_theme(self.cfg)
        acc = get_accent(self.cfg)["main"]
        w, h = self.width(), self.height()
        left, right, top, bottom = 42.0, 10.0, 10.0, 16.0
        cw = max(10.0, w - left - right)
        ch = max(10.0, h - top - bottom)

        if len(self.samples) < 2:
            p.setPen(QColor(th["sub"]))
            p.setFont(QFont("Segoe UI", 10))
            p.drawText(self.rect(), Qt.AlignCenter, i18n.tr("chart_wait"))
            p.end()
            return

        outs = [s[1] for s in self.samples]
        ins = [s[2] for s in self.samples]
        mx = max(max(outs), max(ins), 50.0) * 1.12

        # Горизонтальная сетка
        grid_pen = QPen(QColor(th["border"]), 1, Qt.DashLine)
        p.setFont(QFont("Segoe UI", 8))
        for frac in (0.0, 0.5, 1.0):
            y = top + ch - ch * frac
            p.setPen(grid_pen)
            p.drawLine(QPointF(left, y), QPointF(left + cw, y))
            val_lbl = f"{int(round(mx * frac))}"
            p.setPen(QColor(th["sub"]))
            p.drawText(QRectF(0, y - 8, left - 6, 16), Qt.AlignRight | Qt.AlignVCenter, val_lbl)

        # Вход (зелёный) и Выход (акцентный цвет)
        if any(v > 0 for v in ins):
            self._draw_series(p, ins, mx, left, top, cw, ch, "#22c55e")
        self._draw_series(p, outs, mx, left, top, cw, ch, acc)

        # Перекрестие и подсказка при наведении мыши
        if self._hover_x is not None and left <= self._hover_x <= left + cw:
            n = len(self.samples)
            idx = max(0, min(n - 1, int(round((self._hover_x - left) / cw * (n - 1)))))
            ts_s, ow, iw = self.samples[idx]
            hx = left + cw * idx / (n - 1)
            p.setPen(QPen(QColor(th["sub"]), 1, Qt.DotLine))
            p.drawLine(QPointF(hx, top), QPointF(hx, top + ch))

            uw = i18n.tr("unit_w")
            tip = i18n.tr("chart_hover", ts=ts_s, out=int(ow), uw=uw) + (
                i18n.tr("chart_hover_in", inp=int(iw), uw=uw) if iw > 0 else ""
            )
            p.setFont(QFont("Segoe UI", 9, QFont.DemiBold))
            tw = QFontMetrics(p.font()).horizontalAdvance(tip) + 16
            tx = min(max(left, hx - tw / 2), w - tw - 4)
            trect = QRectF(tx, top + 2, tw, 22)
            bg_t = QColor(th["bg"])
            bg_t.setAlpha(230)
            p.setPen(QPen(QColor(th["border"]), 1))
            p.setBrush(bg_t)
            p.drawRoundedRect(trect, 6, 6)
            p.setPen(QColor(th["fg"]))
            p.drawText(trect, Qt.AlignCenter, tip)

        p.end()


# ----------------------------------------------------------------------------
#  Столбчатый график суточного потребления кВт·ч (14 дней)
# ----------------------------------------------------------------------------
class DailyEnergyChart(QWidget):
    def __init__(self, cfg):
        super().__init__()
        self.cfg = cfg
        self.days = []  # список (dd_mm, out_kwh, grid_kwh, pv_kwh)
        self._hover_idx = None
        self.setMinimumHeight(92)
        self.setMouseTracking(True)

    def set_days(self, days_list):
        self.days = list(days_list or [])
        self.update()

    def mouseMoveEvent(self, e):
        if not self.days:
            return
        w = self.width()
        left, right = 10.0, 10.0
        cw = max(10.0, w - left - right)
        x = e.position().x() - left
        if 0 <= x <= cw:
            idx = int(x / (cw / len(self.days)))
            self._hover_idx = max(0, min(len(self.days) - 1, idx))
        else:
            self._hover_idx = None
        self.update()

    def leaveEvent(self, _e):
        self._hover_idx = None
        self.update()

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        th = get_theme(self.cfg)
        acc = get_accent(self.cfg)["main"]
        w, h = self.width(), self.height()

        if not self.days:
            p.setPen(QColor(th["sub"]))
            p.drawText(self.rect(), Qt.AlignCenter, i18n.tr("dchart_wait"))
            p.end()
            return

        left, right, top, bottom = 10.0, 10.0, 18.0, 20.0
        cw = max(10.0, w - left - right)
        ch = max(10.0, h - top - bottom)
        n = len(self.days)
        mx = max([max(d[1], d[2], d[3]) for d in self.days] + [0.1]) * 1.15
        slot_w = cw / n

        p.setFont(QFont("Segoe UI", 8))
        for i, (lbl, out_k, grid_k, pv_k) in enumerate(self.days):
            sx = left + i * slot_w
            bw = max(6.0, slot_w * 0.56)
            bx = sx + (slot_w - bw) / 2.0

            # Фоновый столбик-трек
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(th["card_alt"]))
            p.drawRoundedRect(QRectF(bx, top, bw, ch), 4, 4)

            # Столбик расхода (out_kwh)
            val = max(out_k, grid_k)
            if val > 0:
                bh = max(3.0, ch * min(1.0, val / mx))
                col = QColor(acc)
                if self._hover_idx == i:
                    col = QColor(get_accent(self.cfg)["hover"])
                p.setBrush(col)
                p.drawRoundedRect(QRectF(bx, top + ch - bh, bw, bh), 4, 4)

            # Зелёная точка/полоска если была солнечная генерация PV
            if pv_k > 0.01:
                ph = max(3.0, ch * min(1.0, pv_k / mx))
                p.setBrush(QColor("#22c55e"))
                p.drawRoundedRect(QRectF(bx + bw * 0.25, top + ch - ph, bw * 0.5, ph), 2, 2)

            # Подпись даты (каждый второй день или при широком окне все)
            if n <= 10 or i % 2 == 1 or i == n - 1 or self._hover_idx == i:
                p.setPen(QColor(th["fg"] if self._hover_idx == i else th["sub"]))
                p.drawText(QRectF(sx - 4, top + ch + 3, slot_w + 8, 16), Qt.AlignCenter, lbl)

        if self._hover_idx is not None and 0 <= self._hover_idx < n:
            lbl, out_k, grid_k, pv_k = self.days[self._hover_idx]
            uk = i18n.tr("unit_kwh")
            tip = i18n.tr("dchart_tip", d=lbl, o=out_k, g=grid_k, u=uk)
            if pv_k > 0.001:
                tip += i18n.tr("dchart_tip_pv", p=pv_k, u=uk)
            p.setFont(QFont("Segoe UI", 8, QFont.DemiBold))
            p.setPen(QColor(th["fg"]))
            p.drawText(QRectF(left, 1, cw, 15), Qt.AlignRight | Qt.AlignVCenter, tip)

        p.end()


# ----------------------------------------------------------------------------
#  Календарь — тепловая карта отключений света (14 дней × 24 часа)
# ----------------------------------------------------------------------------
class OutageHeatmapWidget(QWidget):
    def __init__(self, cfg):
        super().__init__()
        self.cfg = cfg
        self.rows = []          # (label, date_iso, is_weekend, mon_24, out_24)
        self.hourly_pct = [0] * 24
        self._hover_cell = None  # (row_idx, hour_idx)
        self.setMinimumHeight(235)
        self.setMouseTracking(True)

    def set_matrix(self, rows, hourly_pct):
        self.rows = list(rows or [])
        self.hourly_pct = list(hourly_pct or [0] * 24)
        self.update()

    def _grid_geom(self):
        w, h = self.width(), self.height()
        left = 68.0
        right = 10.0
        top = 20.0
        bottom = 38.0
        n_rows = max(1, len(self.rows))
        gw = max(24.0, w - left - right)
        gh = max(20.0, h - top - bottom)
        return left, top, gw / 24.0, gh / n_rows

    def mouseMoveEvent(self, e):
        if not self.rows:
            return
        left, top, cw, rh = self._grid_geom()
        x = e.position().x() - left
        y = e.position().y() - top
        c = int(x // cw) if cw > 0 else -1
        r = int(y // rh) if rh > 0 else -1
        if 0 <= r < len(self.rows) and 0 <= c < 24:
            self._hover_cell = (r, c)
        else:
            self._hover_cell = None
        self.update()

    def leaveEvent(self, _e):
        self._hover_cell = None
        self.update()

    @staticmethod
    def _cell_color(mon_min, out_min, th):
        if out_min >= 40.0:
            return QColor("#ef4444")          # 40..60 мин без света — красный
        if out_min >= 15.0:
            return QColor("#f97316")          # 15..40 мин — оранжевый
        if out_min >= 0.5:
            return QColor("#eab308")          # 1..15 мин — жёлтый
        if mon_min >= 1.0:
            c = QColor("#22c55e")             # свет был — спокойный зелёный
            c.setAlpha(95)
            return c
        return QColor(th["card_alt"])         # нет данных мониторинга

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        th = get_theme(self.cfg)
        acc = get_accent(self.cfg)["main"]
        w, h = self.width(), self.height()

        if not self.rows:
            p.setPen(QColor(th["sub"]))
            p.drawText(self.rect(), Qt.AlignCenter, i18n.tr("hm_no_data"))
            p.end()
            return

        left, top, cw, rh = self._grid_geom()
        now_h = time.localtime().tm_hour

        # Заголовки часов 00..23
        p.setFont(QFont("Segoe UI", 8, QFont.DemiBold))
        for hr in range(24):
            p.setPen(QColor(acc if hr == now_h else th["sub"]))
            p.drawText(QRectF(left + hr * cw, 2, cw, 16), Qt.AlignCenter, f"{hr:02d}")

        # Строки дней
        p.setFont(QFont("Segoe UI", 8))
        for r_idx, (lbl, _ds, is_wknd, mon_24, out_24) in enumerate(self.rows):
            ry = top + r_idx * rh
            p.setPen(QColor("#f59e0b" if is_wknd else th["sub"]))
            p.drawText(QRectF(4, ry, left - 8, rh), Qt.AlignRight | Qt.AlignVCenter, lbl)

            for hr in range(24):
                cx = left + hr * cw
                rect = QRectF(cx + 1.2, ry + 1.2, max(3.0, cw - 2.4), max(3.0, rh - 2.4))
                col = self._cell_color(mon_24[hr], out_24[hr], th)
                is_hov = (self._hover_cell == (r_idx, hr))
                p.setPen(QPen(QColor("#ffffff" if is_hov else th["border"]), 1.2 if is_hov else 0.5))
                p.setBrush(col)
                p.drawRoundedRect(rect, 3.0, 3.0)

        # Строка «Часто %» + легенда или подсказка по ячейке внизу
        leg_y = h - 20.0
        p.setFont(QFont("Segoe UI", 8, QFont.DemiBold))
        if self._hover_cell is not None:
            r_idx, hr = self._hover_cell
            lbl, ds, _wk, mon_24, out_24 = self.rows[r_idx]
            om = out_24[hr]
            mm = mon_24[hr]
            pct = self.hourly_pct[hr]
            if om >= 0.5:
                st_txt = i18n.tr("hm_tip_out", m=int(round(om)))
            elif mm >= 1.0:
                st_txt = i18n.tr("hm_tip_ok", m=int(round(mm)))
            else:
                st_txt = i18n.tr("hm_tip_none")
            risk_txt = i18n.tr("hm_tip_risk", p=pct)
            info = f"{lbl} ({ds}), {hr:02d}:00–{(hr+1)%24:02d}:00  •  {st_txt}  •  {risk_txt}"
            p.setPen(QColor(th["fg"]))
            p.drawText(QRectF(6, leg_y - 2, w - 12, 20), Qt.AlignLeft | Qt.AlignVCenter, info)
        else:
            items = [
                (QColor(34, 197, 94, 130), i18n.tr("hm_leg_ok")),
                (QColor("#eab308"), i18n.tr("hm_leg_15")),
                (QColor("#f97316"), i18n.tr("hm_leg_40")),
                (QColor("#ef4444"), i18n.tr("hm_leg_60")),
                (QColor(th["card_alt"]), i18n.tr("hm_leg_none")),
            ]
            lx = left
            p.setFont(QFont("Segoe UI", 8))
            for c_box, text in items:
                p.setPen(QPen(QColor(th["border"]), 0.8))
                p.setBrush(c_box)
                p.drawRoundedRect(QRectF(lx, leg_y + 2, 11, 11), 2.5, 2.5)
                lx += 15
                p.setPen(QColor(th["sub"]))
                tw = QFontMetrics(p.font()).horizontalAdvance(text)
                p.drawText(QRectF(lx, leg_y - 1, tw + 6, 17), Qt.AlignLeft | Qt.AlignVCenter, text)
                lx += tw + 14

        p.end()
