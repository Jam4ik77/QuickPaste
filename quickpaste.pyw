"""
QuickPaste — text templates by hotkey (Windows).

Run:  pip install PySide6   ->   double-click quickpaste.pyw
Default menu hotkey: Ctrl+Shift+Space
Each template can also have its own hotkey (instant paste, no menu).
Everything is configured in the editor (tray icon -> double-click).
Interface language: English / Russian (auto-detected, switch in the tray menu).
Data: %APPDATA%\\QuickPaste\\templates.json
"""
import sys
import os
import json
import ctypes
from ctypes import wintypes

from PySide6.QtCore import Qt, QThread, Signal, QTimer
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtGui import QAction, QActionGroup, QCursor, QIcon, QPixmap, QPainter, QColor, QFont
from PySide6.QtWidgets import (
    QApplication, QMenu, QSystemTrayIcon, QDialog, QListWidget, QListWidgetItem,
    QLineEdit, QPlainTextEdit, QPushButton, QVBoxLayout, QHBoxLayout, QLabel,
    QInputDialog, QAbstractItemView,
)

APP_NAME = "QuickPaste"
VERSION = "1.0.2"
SERVER_NAME = "QuickPaste-single-instance"
DIR = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), APP_NAME)
FILE = os.path.join(DIR, "templates.json")
DEFAULT_HOTKEY = "ctrl+shift+space"
# quick-select keys in the menu (no e and n: they are used by "Edit" and "New")
KEYS = "1234567890abcdfghijklmopqrstuvwxyz"

user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32
user32.GetForegroundWindow.restype = wintypes.HWND
user32.SetForegroundWindow.argtypes = [wintypes.HWND]
user32.IsWindow.argtypes = [wintypes.HWND]
user32.IsIconic.argtypes = [wintypes.HWND]
user32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
user32.GetWindowThreadProcessId.restype = wintypes.DWORD
user32.AttachThreadInput.argtypes = [wintypes.DWORD, wintypes.DWORD, wintypes.BOOL]
kernel32.GetCurrentThreadId.restype = wintypes.DWORD


# ---------------------------------------------------------------- translations
STR = {
    "en": {
        "tray_editor": "Templates and hotkeys…",
        "tray_autostart": "Start with Windows",
        "tray_language": "Language",
        "lang_auto": "Auto",
        "tray_quit": "Quit",
        "menu_word": "menu",
        "menu_empty": "(no templates)",
        "menu_new": "➕  &New from clipboard",
        "menu_edit": "✏️  &Edit…",
        "msg_clipboard_empty": "Clipboard is empty.",
        "msg_added": "Template added.",
        "msg_hotkey_failed": "Could not register: {names}. The combination is used by "
                             "another program or is duplicated. Change it in the editor.",
        "new_title": "New template",
        "new_label": "Name:",
        "editor_title": "QuickPaste — templates and hotkeys",
        "editor_menu_hk": "<b>Hotkey that opens the menu:</b>",
        "editor_order": "Order = order in the menu (drag to reorder)",
        "btn_add": "＋ Add",
        "btn_dup": "Duplicate",
        "btn_del": "Delete",
        "lbl_name": "Name",
        "ph_name": "Name (as shown in the menu)",
        "lbl_text": "Text",
        "ph_text": "Template text…",
        "lbl_tpl_hk": "Template hotkey (pastes instantly, no menu)",
        "ph_hk": "Click here and press the combination…",
        "editor_hint": "Changes are saved when you close this window. "
                       "Backspace in a hotkey field clears it.",
        "new_tpl_name": "New template",
        "copy_suffix": " (copy)",
        "unnamed": "(unnamed)",
        "default_1_name": "Greeting",
        "default_1_text": "Hello! Thank you for reaching out.",
        "default_2_name": "Thank you",
        "default_2_text": "Thank you so much for your help!",
    },
    "ru": {
        "tray_editor": "Шаблоны и горячие клавиши…",
        "tray_autostart": "Запускать с Windows",
        "tray_language": "Язык",
        "lang_auto": "Авто",
        "tray_quit": "Выход",
        "menu_word": "меню",
        "menu_empty": "(шаблонов нет)",
        "menu_new": "➕  Новый из буфера обмена (&N)",
        "menu_edit": "✏️  Редактировать… (&E)",
        "msg_clipboard_empty": "Буфер обмена пуст.",
        "msg_added": "Шаблон добавлен.",
        "msg_hotkey_failed": "Не удалось занять: {names}. Комбинация уже используется "
                             "другой программой или повторяется. Измените её в редакторе.",
        "new_title": "Новый шаблон",
        "new_label": "Название:",
        "editor_title": "QuickPaste — шаблоны и горячие клавиши",
        "editor_menu_hk": "<b>Горячая клавиша вызова меню:</b>",
        "editor_order": "Порядок = порядок в меню (тяните мышью)",
        "btn_add": "＋ Добавить",
        "btn_dup": "Дублировать",
        "btn_del": "Удалить",
        "lbl_name": "Название",
        "ph_name": "Название (как в меню)",
        "lbl_text": "Текст",
        "ph_text": "Текст шаблона…",
        "lbl_tpl_hk": "Горячая клавиша шаблона (вставка сразу, без меню)",
        "ph_hk": "Кликните сюда и нажмите комбинацию…",
        "editor_hint": "Изменения сохраняются при закрытии окна. "
                       "Backspace в поле клавиши — очистить.",
        "new_tpl_name": "Новый шаблон",
        "copy_suffix": " (копия)",
        "unnamed": "(без названия)",
        "default_1_name": "Приветствие",
        "default_1_text": "Здравствуйте! Спасибо за обращение.",
        "default_2_name": "Благодарность",
        "default_2_text": "Большое спасибо за помощь!",
    },
}


def detect_system_lang():
    try:
        lid = kernel32.GetUserDefaultUILanguage()
        return "ru" if (lid & 0x3FF) == 0x19 else "en"
    except Exception:
        return "en"


LANG = detect_system_lang()


def resolve_lang(code):
    return code if code in STR else detect_system_lang()


def set_lang(code):
    global LANG
    LANG = resolve_lang(code)


def tr(key, **kw):
    s = STR[LANG].get(key) or STR["en"][key]
    return s.format(**kw) if kw else s


# ---------------------------------------------------------------- hotkeys
MODS = {"alt": 0x1, "ctrl": 0x2, "control": 0x2, "shift": 0x4, "win": 0x8}
NAMED = {"space": 0x20, "enter": 0x0D, "insert": 0x2D, "`": 0xC0}


def parse_hotkey(s):
    """'ctrl+shift+space' -> (mods, vk) or None."""
    mods, vk = 0, None
    for p in [x.strip().lower() for x in (s or "").split("+") if x.strip()]:
        if p in MODS:
            mods |= MODS[p]
        elif p in NAMED:
            vk = NAMED[p]
        elif len(p) == 1 and p.isascii() and p.isalnum():
            vk = ord(p.upper())
        elif p.startswith("f") and p[1:].isdigit() and 1 <= int(p[1:]) <= 12:
            vk = 0x6F + int(p[1:])
        else:
            return None
    if vk is None or mods == 0:
        return None
    return mods, vk


def vk_to_name(vk):
    if 0x30 <= vk <= 0x39 or 0x41 <= vk <= 0x5A:
        return chr(vk).lower()
    if 0x70 <= vk <= 0x7B:
        return f"f{vk - 0x6F}"
    return {0x20: "space", 0x0D: "enter", 0x2D: "insert", 0xC0: "`"}.get(vk)


def pretty(hk):
    return "+".join(p.capitalize() for p in hk.split("+")) if hk else ""


class HotkeyThread(QThread):
    pressed = Signal(int)
    failed = Signal(str)

    def __init__(self, items):
        super().__init__()
        self.items = items  # [(id, mods, vk, label)]
        self.tid = None

    def run(self):
        msg = wintypes.MSG()
        user32.PeekMessageW(ctypes.byref(msg), None, 0, 0, 0)  # create the message queue
        self.tid = kernel32.GetCurrentThreadId()
        ok, bad = [], []
        for id_, mods, vk, label in self.items:
            if user32.RegisterHotKey(None, id_, mods | 0x4000, vk):  # MOD_NOREPEAT
                ok.append(id_)
            else:
                bad.append(label)
        if bad:
            self.failed.emit(", ".join(bad))
        while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            if msg.message == 0x0312:  # WM_HOTKEY
                self.pressed.emit(int(msg.wParam))
        for id_ in ok:
            user32.UnregisterHotKey(None, id_)

    def stop(self):
        for _ in range(100):
            if self.tid:
                break
            self.msleep(10)
        if self.tid:
            user32.PostThreadMessageW(self.tid, 0x0012, 0, 0)  # WM_QUIT
        self.wait(2000)


# ---------------------------------------------------------------- focus and paste
def force_foreground(hwnd):
    """Reliably return focus to the window hwnd."""
    if not hwnd or not user32.IsWindow(hwnd):
        return
    if user32.IsIconic(hwnd):
        user32.ShowWindow(hwnd, 9)  # SW_RESTORE
    fg = user32.GetForegroundWindow()
    if fg == hwnd:
        return
    cur = kernel32.GetCurrentThreadId()
    fg_tid = user32.GetWindowThreadProcessId(fg, None) if fg else 0
    attached = False
    if fg_tid and fg_tid != cur:
        attached = bool(user32.AttachThreadInput(cur, fg_tid, True))
    user32.SetForegroundWindow(hwnd)
    if attached:
        user32.AttachThreadInput(cur, fg_tid, False)


def _key(vk, up=False):
    scan = user32.MapVirtualKeyW(vk, 0)
    user32.keybd_event(vk, scan, 2 if up else 0, 0)


def send_ctrl_v():
    # release Alt / Shift / Win if they are still held
    for vk in (0x12, 0x10, 0x5B, 0x5C):
        if user32.GetAsyncKeyState(vk) & 0x8000:
            _key(vk, up=True)
    _key(0x11)
    _key(0x56)
    _key(0x56, up=True)
    _key(0x11, up=True)


def modifiers_down():
    return any(user32.GetAsyncKeyState(v) & 0x8000 for v in (0x10, 0x11, 0x12, 0x5B, 0x5C))


# ---------------------------------------------------------------- data
def default_templates():
    return [
        {"name": tr("default_1_name"), "text": tr("default_1_text"), "hotkey": ""},
        {"name": tr("default_2_name"), "text": tr("default_2_text"), "hotkey": ""},
    ]


def load_config():
    try:
        with open(FILE, "r", encoding="utf-8") as f:
            cfg = json.load(f)
        cfg.setdefault("hotkey", DEFAULT_HOTKEY)
        cfg.setdefault("templates", [])
        cfg.setdefault("language", "auto")
        for t in cfg["templates"]:
            t.setdefault("hotkey", "")
        return cfg
    except Exception:
        return {"hotkey": DEFAULT_HOTKEY, "language": "auto", "templates": default_templates()}


def save_config(cfg):
    os.makedirs(DIR, exist_ok=True)
    with open(FILE, "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)


# ---------------------------------------------------------------- autostart
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"


def _autostart_cmd():
    if getattr(sys, "frozen", False):
        return f'"{sys.executable}"'
    exe = sys.executable
    pyw = os.path.join(os.path.dirname(exe), "pythonw.exe")
    if os.path.exists(pyw):
        exe = pyw
    return f'"{exe}" "{os.path.abspath(__file__)}"'


def autostart_enabled():
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as k:
            winreg.QueryValueEx(k, APP_NAME)
            return True
    except OSError:
        return False


def set_autostart(on):
    import winreg
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as k:
        if on:
            winreg.SetValueEx(k, APP_NAME, 0, winreg.REG_SZ, _autostart_cmd())
        else:
            try:
                winreg.DeleteValue(k, APP_NAME)
            except OSError:
                pass


# ---------------------------------------------------------------- editor
class HotkeyEdit(QLineEdit):
    """Click the field and press the combination. The cross on the right clears it."""

    def __init__(self):
        super().__init__()
        self.setPlaceholderText(tr("ph_hk"))
        self.setClearButtonEnabled(True)
        self.setContextMenuPolicy(Qt.NoContextMenu)

    def keyPressEvent(self, e):
        mods = e.modifiers()
        if e.key() in (Qt.Key_Backspace, Qt.Key_Delete) and not (
                mods & (Qt.ControlModifier | Qt.AltModifier | Qt.ShiftModifier)):
            self.clear()
            return
        name = vk_to_name(e.nativeVirtualKey())
        if not name:
            return
        parts = []
        if mods & Qt.ControlModifier:
            parts.append("ctrl")
        if mods & Qt.AltModifier:
            parts.append("alt")
        if mods & Qt.ShiftModifier:
            parts.append("shift")
        if not parts:  # at least one modifier is required
            return
        self.setText("+".join(parts + [name]))

    def keyReleaseEvent(self, e):
        pass

    def inputMethodEvent(self, e):
        pass


class Editor(QDialog):
    def __init__(self, menu_hotkey, templates):
        super().__init__()
        self.setWindowTitle(tr("editor_title"))
        self.resize(820, 520)
        self.setWindowFlag(Qt.WindowStaysOnTopHint, True)
        self._loading = False

        # --- top bar: menu hotkey
        self.menu_hk = HotkeyEdit()
        self.menu_hk.setText(menu_hotkey)
        top = QHBoxLayout()
        top.addWidget(QLabel(tr("editor_menu_hk")))
        top.addWidget(self.menu_hk, 1)

        # --- left: list
        self.list = QListWidget()
        self.list.setDragDropMode(QAbstractItemView.InternalMove)
        self.list.setMinimumWidth(240)
        b_add = QPushButton(tr("btn_add"))
        b_dup = QPushButton(tr("btn_dup"))
        b_del = QPushButton(tr("btn_del"))
        b_add.clicked.connect(self.add)
        b_dup.clicked.connect(self.duplicate)
        b_del.clicked.connect(self.delete)
        left = QVBoxLayout()
        left.addWidget(QLabel(tr("editor_order")))
        left.addWidget(self.list)
        row = QHBoxLayout()
        for b in (b_add, b_dup, b_del):
            row.addWidget(b)
        left.addLayout(row)

        # --- right: template fields
        self.name = QLineEdit()
        self.name.setPlaceholderText(tr("ph_name"))
        self.text = QPlainTextEdit()
        self.text.setPlaceholderText(tr("ph_text"))
        self.hk = HotkeyEdit()
        right = QVBoxLayout()
        right.addWidget(QLabel(tr("lbl_name")))
        right.addWidget(self.name)
        right.addWidget(QLabel(tr("lbl_text")))
        right.addWidget(self.text, 1)
        right.addWidget(QLabel(tr("lbl_tpl_hk")))
        right.addWidget(self.hk)

        cols = QHBoxLayout()
        cols.addLayout(left, 1)
        cols.addLayout(right, 2)

        root = QVBoxLayout(self)
        root.addLayout(top)
        root.addLayout(cols, 1)
        hint = QLabel(tr("editor_hint"))
        hint.setStyleSheet("color: gray;")
        root.addWidget(hint)

        for t in templates:
            self._append(dict(t))
        self.list.currentItemChanged.connect(self.on_select)
        self.name.textChanged.connect(self.on_name)
        self.text.textChanged.connect(self.on_text)
        self.hk.textChanged.connect(self.on_hk)
        if self.list.count():
            self.list.setCurrentRow(0)

    def _append(self, d):
        d.setdefault("hotkey", "")
        it = QListWidgetItem(d.get("name", ""))
        it.setData(Qt.UserRole, d)
        self.list.addItem(it)
        return it

    def on_select(self, cur, _prev):
        self._loading = True
        if cur:
            d = cur.data(Qt.UserRole)
            self.name.setText(d.get("name", ""))
            self.text.setPlainText(d.get("text", ""))
            self.hk.setText(d.get("hotkey", ""))
        else:
            self.name.clear()
            self.text.clear()
            self.hk.clear()
        self._loading = False

    def _update(self, key, value):
        it = self.list.currentItem()
        if self._loading or not it:
            return
        d = it.data(Qt.UserRole)
        d[key] = value
        it.setData(Qt.UserRole, d)

    def on_name(self, s):
        self._update("name", s)
        it = self.list.currentItem()
        if not self._loading and it:
            it.setText(s)

    def on_text(self):
        self._update("text", self.text.toPlainText())

    def on_hk(self, s):
        self._update("hotkey", s)

    def add(self):
        it = self._append({"name": tr("new_tpl_name"), "text": "", "hotkey": ""})
        self.list.setCurrentItem(it)
        self.name.setFocus()
        self.name.selectAll()

    def duplicate(self):
        it = self.list.currentItem()
        if it:
            d = dict(it.data(Qt.UserRole))
            d["name"] += tr("copy_suffix")
            d["hotkey"] = ""  # hotkeys must be unique, so do not copy it
            self.list.setCurrentItem(self._append(d))

    def delete(self):
        r = self.list.currentRow()
        if r >= 0:
            self.list.takeItem(r)

    def result_menu_hotkey(self):
        return self.menu_hk.text().strip()

    def result_templates(self):
        out = []
        for i in range(self.list.count()):
            d = self.list.item(i).data(Qt.UserRole)
            if d.get("name", "").strip() or d.get("text", "").strip():
                out.append({
                    "name": d.get("name", "").strip() or tr("unnamed"),
                    "text": d.get("text", ""),
                    "hotkey": d.get("hotkey", "").strip(),
                })
        return out


# ---------------------------------------------------------------- single instance
def notify_running_instance():
    """If QuickPaste is already running, ask it to open the editor and return True."""
    sock = QLocalSocket()
    sock.connectToServer(SERVER_NAME)
    if sock.waitForConnected(500):
        sock.write(b"show")
        sock.flush()
        sock.waitForBytesWritten(500)
        sock.disconnectFromServer()
        return True
    return False


# ---------------------------------------------------------------- application
def make_icon():
    pm = QPixmap(64, 64)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.setBrush(QColor("#3b82f6"))
    p.setPen(Qt.NoPen)
    p.drawRoundedRect(4, 4, 56, 56, 14, 14)
    p.setPen(QColor("white"))
    p.setFont(QFont("Segoe UI", 30, QFont.Bold))
    p.drawText(pm.rect(), Qt.AlignCenter, "Q")
    p.end()
    return QIcon(pm)


class QuickPaste:
    def __init__(self):
        self.app = QApplication(sys.argv)
        self.app.setQuitOnLastWindowClosed(False)

        # only one copy at a time: a second launch just opens the editor of the first one
        if notify_running_instance():
            sys.exit(0)
        QLocalServer.removeServer(SERVER_NAME)  # clean up a stale socket after a crash
        self.server = QLocalServer()
        self.server.listen(SERVER_NAME)
        self.server.newConnection.connect(self.on_second_launch)

        self.cfg = load_config()
        set_lang(self.cfg.get("language", "auto"))
        self.menu = None
        self.editor = None
        self.thread = None
        self.prev_hwnd = None
        self.hk_texts = {}
        self.tray_menu = None

        self.tray = QSystemTrayIcon(make_icon())
        self.build_tray_menu()
        self.tray.activated.connect(
            lambda r: self.open_editor()
            if r in (QSystemTrayIcon.Trigger, QSystemTrayIcon.DoubleClick) else None)
        self.tray.show()

        self.start_hotkeys()

    def on_second_launch(self):
        sock = self.server.nextPendingConnection()
        if sock:
            sock.close()
        self.open_editor()

    # --- tray menu
    def build_tray_menu(self):
        tm = QMenu()
        tm.addAction(tr("tray_editor")).triggered.connect(self.open_editor)

        a_auto = QAction(tr("tray_autostart"), tm, checkable=True)
        a_auto.setChecked(autostart_enabled())
        a_auto.toggled.connect(set_autostart)
        tm.addAction(a_auto)

        lang_menu = tm.addMenu(tr("tray_language"))
        group = QActionGroup(lang_menu)
        group.setExclusive(True)
        current = self.cfg.get("language", "auto")
        for code, label in (("auto", tr("lang_auto")), ("en", "English"), ("ru", "Русский")):
            a = lang_menu.addAction(label)
            a.setCheckable(True)
            a.setChecked(current == code)
            group.addAction(a)
            a.triggered.connect(lambda _=False, c=code: self.set_language(c))

        tm.addSeparator()
        tm.addAction(tr("tray_quit")).triggered.connect(self.quit)
        self.tray.setContextMenu(tm)
        self.tray_menu = tm  # keep a reference

    def set_language(self, code):
        self.cfg["language"] = code
        save_config(self.cfg)
        # rebuild after the current menu handler has finished
        QTimer.singleShot(0, self._apply_language)

    def _apply_language(self):
        set_lang(self.cfg["language"])
        self.build_tray_menu()
        self.start_hotkeys()  # refreshes labels used in warnings and the tooltip

    # --- hotkeys
    def start_hotkeys(self):
        if self.thread:
            self.thread.stop()
            self.thread = None
        items = []
        mh = parse_hotkey(self.cfg["hotkey"])
        if not mh:
            self.cfg["hotkey"] = DEFAULT_HOTKEY
            mh = parse_hotkey(DEFAULT_HOTKEY)
        items.append((1, mh[0], mh[1], f"{tr('menu_word')} ({pretty(self.cfg['hotkey'])})"))
        self.hk_texts = {}
        for i, t in enumerate(self.cfg["templates"]):
            p = parse_hotkey(t.get("hotkey", ""))
            if p:
                id_ = 100 + i
                items.append((id_, p[0], p[1], f"{t['name']} ({pretty(t['hotkey'])})"))
                self.hk_texts[id_] = t["text"]
        self.thread = HotkeyThread(items)
        self.thread.pressed.connect(self.on_hotkey)
        self.thread.failed.connect(self.hotkey_failed)
        self.thread.start()
        self.tray.setToolTip(f"{APP_NAME} {VERSION}: {pretty(self.cfg['hotkey'])}")

    def hotkey_failed(self, names):
        self.tray.showMessage(APP_NAME, tr("msg_hotkey_failed", names=names),
                              QSystemTrayIcon.Warning, 8000)

    def on_hotkey(self, id_):
        if id_ == 1:
            self.show_menu()
        elif id_ in self.hk_texts:
            self.paste_direct(self.hk_texts[id_])

    # --- template menu
    def show_menu(self):
        if self.menu is not None and self.menu.isVisible():
            self.menu.close()
            return
        self.prev_hwnd = user32.GetForegroundWindow()  # where to paste afterwards
        m = QMenu()
        m.setToolTipsVisible(True)
        tpls = self.cfg["templates"]
        if not tpls:
            m.addAction(tr("menu_empty")).setEnabled(False)
        for i, t in enumerate(tpls):
            name = t["name"].replace("&", "&&")
            label = f"&{KEYS[i]}   {name}" if i < len(KEYS) else name
            if t.get("hotkey"):
                label += "\t" + pretty(t["hotkey"])
            act = m.addAction(label)
            tip = t["text"] if len(t["text"]) < 400 else t["text"][:400] + "…"
            act.setToolTip(tip)
            act.triggered.connect(lambda _=False, txt=t["text"]: self.paste_from_menu(txt))
        m.addSeparator()
        m.addAction(tr("menu_new")).triggered.connect(self.add_from_clipboard)
        m.addAction(tr("menu_edit")).triggered.connect(self.open_editor)
        self.menu = m
        m.popup(QCursor.pos())
        user32.SetForegroundWindow(int(m.winId()))
        m.activateWindow()

    # --- paste
    def _set_clipboard(self, text):
        cb = QApplication.clipboard()
        old = cb.text()
        cb.setText(text)
        if old and old != text:
            QTimer.singleShot(1500, lambda: cb.setText(old))

    def paste_from_menu(self, text):
        """Picked from the menu: return focus to the previous window, then Ctrl+V."""
        target = self.prev_hwnd
        self._set_clipboard(text)

        def refocus():
            force_foreground(target)
            QTimer.singleShot(150, send_ctrl_v)

        QTimer.singleShot(80, refocus)

    def paste_direct(self, text):
        """Template hotkey: focus is already in the right window; wait for the keys to be released."""
        self._set_clipboard(text)
        tries = [0]

        def poll():
            tries[0] += 1
            if modifiers_down() and tries[0] < 50:
                QTimer.singleShot(15, poll)
                return
            QTimer.singleShot(40, send_ctrl_v)

        poll()

    # --- editing
    def add_from_clipboard(self):
        text = QApplication.clipboard().text()
        if not text.strip():
            self.tray.showMessage(APP_NAME, tr("msg_clipboard_empty"),
                                  QSystemTrayIcon.Information, 2500)
            return
        first = text.strip().splitlines()[0][:30]
        dlg = QInputDialog()
        dlg.setWindowFlag(Qt.WindowStaysOnTopHint, True)
        dlg.setWindowTitle(tr("new_title"))
        dlg.setLabelText(tr("new_label"))
        dlg.setTextValue(first)
        if dlg.exec() == QInputDialog.Accepted and dlg.textValue().strip():
            self.cfg["templates"].append(
                {"name": dlg.textValue().strip(), "text": text, "hotkey": ""})
            save_config(self.cfg)
            self.tray.showMessage(APP_NAME, tr("msg_added"), QSystemTrayIcon.Information, 1500)

    def open_editor(self):
        if self.editor is not None and self.editor.isVisible():
            self.editor.raise_()
            self.editor.activateWindow()
            return
        self.editor = Editor(self.cfg["hotkey"], self.cfg["templates"])
        self.editor.finished.connect(self.editor_closed)
        self.editor.show()
        self.editor.raise_()
        self.editor.activateWindow()

    def editor_closed(self, _):
        hk = self.editor.result_menu_hotkey()
        if hk and parse_hotkey(hk):
            self.cfg["hotkey"] = hk
        self.cfg["templates"] = self.editor.result_templates()
        save_config(self.cfg)
        self.start_hotkeys()

    def quit(self):
        if self.thread:
            self.thread.stop()
        self.tray.hide()
        self.app.quit()

    def run(self):
        if not os.path.exists(FILE):
            save_config(self.cfg)
        sys.exit(self.app.exec())


if __name__ == "__main__":
    QuickPaste().run()
