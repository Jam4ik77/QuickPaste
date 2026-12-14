"""
QuickPaste — шаблоны текста по горячей клавише (Windows).

Запуск:  pip install PySide6   →   двойной клик по quickpaste.pyw
Горячая клавиша меню по умолчанию: Ctrl+Shift+Space
У каждого шаблона может быть своя горячая клавиша (вставка сразу, без меню).
Всё настраивается в редакторе (иконка в трее → двойной клик).
Данные: %APPDATA%\\QuickPaste\\templates.json
"""
import sys
import os
import json
import ctypes
from ctypes import wintypes

from PySide6.QtCore import Qt, QThread, Signal, QTimer
from PySide6.QtGui import QAction, QCursor, QIcon, QPixmap, QPainter, QColor, QFont
from PySide6.QtWidgets import (
    QApplication, QMenu, QSystemTrayIcon, QDialog, QListWidget, QListWidgetItem,
    QLineEdit, QPlainTextEdit, QPushButton, QVBoxLayout, QHBoxLayout, QLabel,
    QInputDialog, QAbstractItemView,
)

APP_NAME = "QuickPaste"
DIR = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), APP_NAME)
FILE = os.path.join(DIR, "templates.json")
DEFAULT_HOTKEY = "ctrl+shift+space"
# клавиши быстрого выбора в меню (без e и n — они заняты пунктами «Редактировать» и «Новый»)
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


# ---------------------------------------------------------------- хоткеи
MODS = {"alt": 0x1, "ctrl": 0x2, "control": 0x2, "shift": 0x4, "win": 0x8}
NAMED = {"space": 0x20, "enter": 0x0D, "insert": 0x2D, "`": 0xC0}


def parse_hotkey(s):
    """'ctrl+shift+space' -> (mods, vk) или None."""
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
        user32.PeekMessageW(ctypes.byref(msg), None, 0, 0, 0)  # создать очередь сообщений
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


# ---------------------------------------------------------------- фокус и вставка
def force_foreground(hwnd):
    """Надёжно вернуть фокус в окно hwnd."""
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
    # отпустить Alt / Shift / Win, если ещё зажаты
    for vk in (0x12, 0x10, 0x5B, 0x5C):
        if user32.GetAsyncKeyState(vk) & 0x8000:
            _key(vk, up=True)
    _key(0x11)
    _key(0x56)
    _key(0x56, up=True)
    _key(0x11, up=True)


def modifiers_down():
    return any(user32.GetAsyncKeyState(v) & 0x8000 for v in (0x10, 0x11, 0x12, 0x5B, 0x5C))


# ---------------------------------------------------------------- данные
def load_config():
    default = {
        "hotkey": DEFAULT_HOTKEY,
        "templates": [
            {"name": "Приветствие", "text": "Здравствуйте! Спасибо за обращение.", "hotkey": ""},
            {"name": "Благодарность", "text": "Большое спасибо за помощь!", "hotkey": ""},
        ],
    }
    try:
        with open(FILE, "r", encoding="utf-8") as f:
            cfg = json.load(f)
        cfg.setdefault("hotkey", DEFAULT_HOTKEY)
        cfg.setdefault("templates", [])
        for t in cfg["templates"]:
            t.setdefault("hotkey", "")
        return cfg
    except Exception:
        return default


def save_config(cfg):
    os.makedirs(DIR, exist_ok=True)
    with open(FILE, "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)


# ---------------------------------------------------------------- автозапуск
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


# ---------------------------------------------------------------- редактор
class HotkeyEdit(QLineEdit):
    """Поле: поставьте курсор и нажмите нужную комбинацию. Крестик справа — очистить."""

    def __init__(self):
        super().__init__()
        self.setPlaceholderText("Кликните сюда и нажмите комбинацию…")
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
        if not parts:  # нужен хотя бы один модификатор
            return
        self.setText("+".join(parts + [name]))

    def keyReleaseEvent(self, e):
        pass

    def inputMethodEvent(self, e):
        pass


class Editor(QDialog):
    def __init__(self, menu_hotkey, templates):
        super().__init__()
        self.setWindowTitle("QuickPaste — шаблоны и горячие клавиши")
        self.resize(820, 520)
        self.setWindowFlag(Qt.WindowStaysOnTopHint, True)
        self._loading = False

        # --- верхняя панель: хоткей меню
        self.menu_hk = HotkeyEdit()
        self.menu_hk.setText(menu_hotkey)
        top = QHBoxLayout()
        top.addWidget(QLabel("<b>Горячая клавиша вызова меню:</b>"))
        top.addWidget(self.menu_hk, 1)

        # --- левая часть: список
        self.list = QListWidget()
        self.list.setDragDropMode(QAbstractItemView.InternalMove)
        self.list.setMinimumWidth(240)
        b_add = QPushButton("＋ Добавить")
        b_dup = QPushButton("Дублировать")
        b_del = QPushButton("Удалить")
        b_add.clicked.connect(self.add)
        b_dup.clicked.connect(self.duplicate)
        b_del.clicked.connect(self.delete)
        left = QVBoxLayout()
        left.addWidget(QLabel("Порядок = порядок в меню (тяните мышью)"))
        left.addWidget(self.list)
        row = QHBoxLayout()
        for b in (b_add, b_dup, b_del):
            row.addWidget(b)
        left.addLayout(row)

        # --- правая часть: поля шаблона
        self.name = QLineEdit()
        self.name.setPlaceholderText("Название (как в меню)")
        self.text = QPlainTextEdit()
        self.text.setPlaceholderText("Текст шаблона…")
        self.hk = HotkeyEdit()
        right = QVBoxLayout()
        right.addWidget(QLabel("Название"))
        right.addWidget(self.name)
        right.addWidget(QLabel("Текст"))
        right.addWidget(self.text, 1)
        right.addWidget(QLabel("Горячая клавиша шаблона (вставка сразу, без меню)"))
        right.addWidget(self.hk)

        cols = QHBoxLayout()
        cols.addLayout(left, 1)
        cols.addLayout(right, 2)

        root = QVBoxLayout(self)
        root.addLayout(top)
        root.addLayout(cols, 1)
        hint = QLabel("Изменения сохраняются при закрытии окна. "
                      "Backspace в поле клавиши — очистить.")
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
        it = self._append({"name": "Новый шаблон", "text": "", "hotkey": ""})
        self.list.setCurrentItem(it)
        self.name.setFocus()
        self.name.selectAll()

    def duplicate(self):
        it = self.list.currentItem()
        if it:
            d = dict(it.data(Qt.UserRole))
            d["name"] += " (копия)"
            d["hotkey"] = ""  # хоткей не дублируем — он должен быть уникальным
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
                    "name": d.get("name", "").strip() or "(без названия)",
                    "text": d.get("text", ""),
                    "hotkey": d.get("hotkey", "").strip(),
                })
        return out


# ---------------------------------------------------------------- приложение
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
        self.cfg = load_config()
        self.menu = None
        self.editor = None
        self.thread = None
        self.prev_hwnd = None
        self.hk_texts = {}

        self.tray = QSystemTrayIcon(make_icon())
        tm = QMenu()
        tm.addAction("Шаблоны и горячие клавиши…").triggered.connect(self.open_editor)
        self.a_auto = QAction("Запускать с Windows", tm, checkable=True)
        self.a_auto.setChecked(autostart_enabled())
        self.a_auto.toggled.connect(set_autostart)
        tm.addAction(self.a_auto)
        tm.addSeparator()
        tm.addAction("Выход").triggered.connect(self.quit)
        self.tray_menu = tm
        self.tray.setContextMenu(tm)
        self.tray.activated.connect(
            lambda r: self.open_editor()
            if r in (QSystemTrayIcon.Trigger, QSystemTrayIcon.DoubleClick) else None)
        self.tray.show()

        self.start_hotkeys()

    # --- хоткеи
    def start_hotkeys(self):
        if self.thread:
            self.thread.stop()
            self.thread = None
        items = []
        mh = parse_hotkey(self.cfg["hotkey"])
        if not mh:
            self.cfg["hotkey"] = DEFAULT_HOTKEY
            mh = parse_hotkey(DEFAULT_HOTKEY)
        items.append((1, mh[0], mh[1], f"меню ({pretty(self.cfg['hotkey'])})"))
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
        self.tray.setToolTip(f"{APP_NAME}: {pretty(self.cfg['hotkey'])}")

    def hotkey_failed(self, names):
        self.tray.showMessage(
            APP_NAME,
            f"Не удалось занять: {names}. Комбинация уже используется "
            "другой программой или повторяется. Измените её в редакторе.",
            QSystemTrayIcon.Warning, 8000)

    def on_hotkey(self, id_):
        if id_ == 1:
            self.show_menu()
        elif id_ in self.hk_texts:
            self.paste_direct(self.hk_texts[id_])

    # --- меню шаблонов
    def show_menu(self):
        if self.menu is not None and self.menu.isVisible():
            self.menu.close()
            return
        self.prev_hwnd = user32.GetForegroundWindow()  # куда потом вставлять
        m = QMenu()
        m.setToolTipsVisible(True)
        tpls = self.cfg["templates"]
        if not tpls:
            m.addAction("(шаблонов нет)").setEnabled(False)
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
        m.addAction("➕  &Новый из буфера обмена").triggered.connect(self.add_from_clipboard)
        m.addAction("✏️  Р&едактировать…").triggered.connect(self.open_editor)
        self.menu = m
        m.popup(QCursor.pos())
        user32.SetForegroundWindow(int(m.winId()))
        m.activateWindow()

    # --- вставка
    def _set_clipboard(self, text):
        cb = QApplication.clipboard()
        old = cb.text()
        cb.setText(text)
        if old and old != text:
            QTimer.singleShot(1500, lambda: cb.setText(old))

    def paste_from_menu(self, text):
        """Выбор из меню: вернуть фокус в прежнее окно и нажать Ctrl+V."""
        target = self.prev_hwnd
        self._set_clipboard(text)

        def refocus():
            force_foreground(target)
            QTimer.singleShot(150, send_ctrl_v)

        QTimer.singleShot(80, refocus)

    def paste_direct(self, text):
        """Хоткей шаблона: фокус уже в нужном окне; ждём, пока отпустят клавиши."""
        self._set_clipboard(text)
        tries = [0]

        def poll():
            tries[0] += 1
            if modifiers_down() and tries[0] < 50:
                QTimer.singleShot(15, poll)
                return
            QTimer.singleShot(40, send_ctrl_v)

        poll()

    # --- редактирование
    def add_from_clipboard(self):
        text = QApplication.clipboard().text()
        if not text.strip():
            self.tray.showMessage(APP_NAME, "Буфер обмена пуст.", QSystemTrayIcon.Information, 2500)
            return
        first = text.strip().splitlines()[0][:30]
        dlg = QInputDialog()
        dlg.setWindowFlag(Qt.WindowStaysOnTopHint, True)
        dlg.setWindowTitle("Новый шаблон")
        dlg.setLabelText("Название:")
        dlg.setTextValue(first)
        if dlg.exec() == QInputDialog.Accepted and dlg.textValue().strip():
            self.cfg["templates"].append(
                {"name": dlg.textValue().strip(), "text": text, "hotkey": ""})
            save_config(self.cfg)
            self.tray.showMessage(APP_NAME, "Шаблон добавлен.", QSystemTrayIcon.Information, 1500)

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
