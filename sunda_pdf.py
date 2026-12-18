#!/usr/bin/env python3
"""Sunda PDF - pembaca PDF ringan ala SumatraPDF, tanpa titlebar bawaan sistem.

Fitur utama
  * Menu bar lengkap (File / Edit / View / Go / Help) yang diekspor ke GLOBAL MENU
    KDE Plasma (dbusmenu). Bila global menu tidak tersedia, menu otomatis muncul
    sebagai tombol di dalam titlebar.
  * Sidebar daftar isi (bookmark), find bar (Ctrl+F), mode halaman tunggal /
    berkelanjutan, zoom 10%-800%, mode presentasi (F5), layar penuh (F11).
  * Daftar file terakhir, posisi halaman + zoom diingat per file, print, save as,
    properties, back/forward history, geser dengan drag, drag & drop file.

Syarat : pip install PySide6   (Qt 6.6+ dengan QtPdf)
Global menu di Plasma: paket plasma-integration + widget "Global Menu" di panel.
Jalankan: python sunda_pdf.py [file.pdf]

Variabel lingkungan opsional:
  SUNDA_GLOBAL_MENU=0  paksa menu di dalam jendela
  SUNDA_GLOBAL_MENU=1  paksa ekspor ke global menu
"""
import hashlib
import os
import shutil
import sys

from PySide6.QtCore import (
    QEvent, QMargins, QModelIndex, QPointF, QSettings, QSize, Qt, QTimer, QUrl,
    qVersion,
)
from PySide6.QtGui import (
    QAction, QActionGroup, QDesktopServices, QGuiApplication, QIcon, QImage,
    QKeySequence, QPainter, QPalette, QPixmap, QShortcut, QStandardItem,
    QStandardItemModel,
)
from PySide6.QtPdf import QPdfBookmarkModel, QPdfDocument, QPdfSearchModel
from PySide6.QtPdfWidgets import QPdfView
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWidgets import (
    QApplication, QComboBox, QDialog, QFileDialog, QFrame, QGridLayout,
    QHBoxLayout, QInputDialog, QLabel, QLineEdit, QMainWindow, QMenu,
    QMessageBox, QPushButton, QScrollArea, QSizePolicy, QSpinBox, QSplitter,
    QStackedWidget, QStyleFactory, QTabBar, QToolButton, QTreeView, QVBoxLayout,
    QWidget,
)

try:  # QtDBus dipakai hanya untuk mendeteksi global menu
    from PySide6.QtDBus import QDBusConnection
except ImportError:  # pragma: no cover
    QDBusConnection = None

try:  # QtPrintSupport bersifat opsional
    from PySide6.QtPrintSupport import QAbstractPrintDialog, QPrintDialog, QPrinter
except ImportError:  # pragma: no cover
    QPrintDialog = QPrinter = QAbstractPrintDialog = None

APP_NAME = "Sunda PDF"
APP_VERSION = "1.0.46"
EDGE = 5                      # lebar area resize di tepi jendela (px)
MAX_RECENT = 10
IPC_NAME = "sunda-pdf-single-instance"
ZOOM_MIN, ZOOM_MAX = 0.10, 8.0
ZOOM_STEPS = (0.10, 0.25, 0.50, 0.75, 1.0, 1.25, 1.5, 2.0, 3.0, 4.0, 6.0, 8.0)
ZOOM_PRESETS = (25, 50, 75, 100, 125, 150, 200, 300, 400, 800)

def build_style(p):
    """Bangun stylesheet dari palet sistem (mengikuti tema terang/gelap)."""
    def col(role):
        return p.color(role).name()
    window = col(QPalette.ColorRole.Window)
    text = col(QPalette.ColorRole.WindowText)
    base = col(QPalette.ColorRole.Base)
    mid = col(QPalette.ColorRole.Mid)
    highlight = col(QPalette.ColorRole.Highlight)
    htext = col(QPalette.ColorRole.HighlightedText)
    muted = col(QPalette.ColorRole.PlaceholderText)
    canvas = p.color(QPalette.ColorRole.Window).darker(118).name()
    hover = p.color(QPalette.ColorRole.Button).lighter(112).name()
    handle = p.color(QPalette.ColorRole.Mid).lighter(108).name()
    sidebar = p.color(QPalette.ColorRole.Window).lighter(104).name()
    sel = p.color(QPalette.ColorRole.Highlight).lighter(108).name()
    return f"""
QMainWindow {{ background: transparent; }}
#holder {{ background: transparent; }}
#root {{ background: {window}; border: 1px solid {mid}; border-radius: 10px; }}
QSplitter, QStackedWidget, QPdfView, QTreeView {{ background: transparent; }}
#titlebar {{ background: transparent; }}
#tabbar {{ background: {window}; border-bottom: 1px solid {mid}; }}
#tabbar::tab {{ background: transparent; color: {text}; padding: 4px 10px;
               border: none; border-right: 1px solid {mid}; }}
#tabbar::tab:selected {{ background: {base}; }}
#tabbar::tab:hover {{ background: {hover}; }}
#tabbar::close-button {{ subcontrol-position: right; }}
QPushButton, QToolButton {{ border: none; background: transparent; padding: 4px 9px;
              color: {text}; font-size: 13px; }}
QPushButton:hover, QToolButton:hover {{ background: {hover}; }}
QPushButton:checked {{ background: {sel}; }}
QToolButton::menu-indicator {{ image: none; width: 0; }}
#close:hover {{ background: #e81123; color: white; }}
#winbtn, #close {{
    border-radius: 11px; border: none; padding: 0px;
    background: #f7f8fa; color: #333333;
    font-size: 11px; line-height: 1;
}}
#winbtn:hover {{ background: rgba(255,255,255,0.45); color: #333333; }}
#close:hover {{ background: #e81123; color: white; }}
QLabel {{ color: {text}; }}
QSpinBox, QLineEdit, QComboBox {{ border: 1px solid {mid}; background: {base};
              padding: 1px 3px; color: {text}; selection-background-color: {highlight};
              selection-color: {htext}; }}
QSpinBox {{ min-width: 48px; padding: 0 3px; }}
QSpinBox::up-button, QSpinBox::down-button {{
    border: none;
    background: transparent;
    width: 15px;
    height: 10px;
    margin: 0;
}}
QSpinBox::up-button:hover, QSpinBox::down-button:hover {{
    background: {hover};
    border-radius: 2px;
}}
QSpinBox::up-arrow {{ width: 7px; height: 7px; }}
QSpinBox::down-arrow {{ width: 7px; height: 7px; }}
QComboBox {{ min-height: 20px; }}
QComboBox::drop-down {{ border: none; width: 16px; }}
QComboBox QAbstractItemView {{ background: {base}; color: {text}; border: 1px solid {mid};
              selection-background-color: {highlight}; selection-color: {htext}; }}
QPdfView {{ background: {canvas}; border: none; }}
QScrollBar:vertical {{ background: {window}; width: 12px; }}
QScrollBar::handle:vertical {{ background: {handle}; min-height: 30px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; width: 0; }}
QScrollBar:horizontal {{ background: {window}; height: 12px; }}
QScrollBar::handle:horizontal {{ background: {handle}; min-width: 30px; }}
#sidebar {{ background: {sidebar}; }}
#sidebar QTreeView {{ background: {sidebar}; border: none; color: {text}; outline: 0; }}
#sidebar QTreeView::item {{ padding: 3px 2px; margin: 0; border: none; }}
#sidebar QTreeView::item:selected {{ background: {highlight}; color: {htext}; }}
#sidebar QTreeView::item:hover:!selected {{ background: {hover}; padding: 3px 2px; margin: 0; border: none; }}
#nobookmarks {{ color: {muted}; padding: 14px; }}
QSplitter::handle {{ background: {mid}; width: 1px; }}
QSplitter::handle:hover {{ background: {mid}; width: 1px; }}
#findbar {{ background: {window}; border-top: 1px solid {mid}; }}
#findbar QLineEdit {{ min-width: 220px; padding: 3px 5px; }}
QMenu {{
    background: {base};
    border: 1px solid {mid};
    padding: 4px 0;
    color: {text};
    font-size: 13px;
}}
QMenu::item {{
    padding: 6px 32px 6px 28px;
    margin: 1px 6px;
    border-radius: 4px;
}}
QMenu::item:selected {{ background: {highlight}; color: {htext}; }}
QMenu::item:disabled {{ color: {muted}; }}
QMenu::separator {{
    height: 1px;
    background: {mid};
    margin: 4px 12px;
}}
QMenu::indicator {{ width: 12px; height: 12px; left: 6px; }}
QMenu::icon {{ left: 6px; }}
#welcome {{ background: transparent; }}
#welcomeTitle {{ font-size: 15px; font-weight: bold; color: {text}; }}
#welcomeEmpty {{ color: {muted}; padding: 40px; }}
#welcomeCard {{
    background: {base};
    border: 1px solid {mid};
    border-radius: 6px;
}}
#welcomeCard:hover {{
    background: {hover};
    border: 1px solid {highlight};
}}
#welcomeCard QLabel {{ color: {text}; }}
#welcomeClose {{
    background: {base}; color: {muted}; border: 1px solid {mid};
    border-radius: 10px; font-size: 11px; padding: 0px;
}}
#welcomeClose:hover {{ background: #e81123; color: white; border: 1px solid #e81123; }}
QToolTip {{ background: {base}; color: {text}; border: 1px solid {mid}; }}
"""

SHORTCUTS_HTML = """
<table cellspacing="0" cellpadding="3">
<tr><td colspan="2"><b>File</b></td></tr>
<tr><td>Ctrl+O</td><td>Open file</td></tr>
<tr><td>Ctrl+R</td><td>Reload</td></tr>
<tr><td>Ctrl+W</td><td>Close document</td></tr>
<tr><td>Ctrl+S</td><td>Save a copy</td></tr>
<tr><td>Ctrl+P</td><td>Print</td></tr>
<tr><td>Ctrl+D</td><td>Properties</td></tr>
<tr><td>Ctrl+Q</td><td>Quit</td></tr>
<tr><td colspan="2"><br><b>Navigation</b></td></tr>
<tr><td>Right / N</td><td>Next page</td></tr>
<tr><td>Left / P</td><td>Previous page</td></tr>
<tr><td>Home / End</td><td>First / last page</td></tr>
<tr><td>Space / Shift+Space</td><td>Scroll down / up one screen</td></tr>
<tr><td>Ctrl+G</td><td>Go to page</td></tr>
<tr><td>Alt+Left / Alt+Right</td><td>Back / forward (also mouse buttons)</td></tr>
<tr><td colspan="2"><br><b>View</b></td></tr>
<tr><td>Ctrl+0</td><td>Fit page</td></tr>
<tr><td>Ctrl+1</td><td>Actual size (100%)</td></tr>
<tr><td>Ctrl+2</td><td>Fit width</td></tr>
<tr><td>Ctrl + / Ctrl -</td><td>Zoom in / out (also Ctrl+wheel)</td></tr>
<tr><td>Ctrl+6 / Ctrl+7</td><td>Single page / continuous</td></tr>
<tr><td>F12</td><td>Show / hide sidebar</td></tr>
<tr><td>F5</td><td>Presentation mode</td></tr>
<tr><td>F11</td><td>Full screen</td></tr>
<tr><td>Esc</td><td>Close find bar / leave full screen</td></tr>
<tr><td colspan="2"><br><b>Find</b></td></tr>
<tr><td>Ctrl+F</td><td>Find</td></tr>
<tr><td>F3 / Shift+F3</td><td>Next / previous match</td></tr>
</table>
"""


def global_menu_available():
    """True bila ada registrar dbusmenu (KDE Plasma / Unity) di session bus."""
    forced = os.environ.get("SUNDA_GLOBAL_MENU", "").strip().lower()
    if forced in ("0", "false", "no"):
        return False
    if forced in ("1", "true", "yes"):
        return True
    if QDBusConnection is None:
        return False
    bus = QDBusConnection.sessionBus()
    if not bus.isConnected():
        return False
    reply = bus.interface().isServiceRegistered("com.canonical.AppMenu.Registrar")
    return bool(reply.value())


class ElidedLabel(QLabel):
    """Label yang memotong teks di tengah bila terlalu panjang."""

    def __init__(self, text=""):
        super().__init__(text)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.setMinimumWidth(40)

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setPen(self.palette().color(self.foregroundRole()))
        shown = self.fontMetrics().elidedText(
            self.text(), Qt.TextElideMode.ElideMiddle, self.width())
        p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, shown)


class TitleBar(QWidget):
    """Strip atas: (menu fallback) + toolbar + area drag + kontrol jendela."""

    def __init__(self, win, fallback_menus=None):
        super().__init__()
        self.win = win
        self.setObjectName("titlebar")
        self.setFixedHeight(34)

        lay = QHBoxLayout(self)
        lay.setContentsMargins(6, 0, 10, 0)
        lay.setSpacing(2)

        # Ikon aplikasi di titlebar
        self.icon = QLabel()
        ic = win.windowIcon()
        if ic.isNull():
            ic = QIcon.fromTheme(
                "sunda-pdf",
                QIcon("/usr/share/icons/hicolor/256x256/apps/sunda-pdf.png"))
        self.icon.setPixmap(ic.pixmap(16, 16))
        lay.addWidget(self.icon)
        lay.addSpacing(4)

        def btn(text, slot, tip="", name=None, checkable=False, icon=None):
            b = QPushButton(text)
            if icon:
                ic = QIcon.fromTheme(icon)
                if not ic.isNull():
                    b.setIcon(ic)
                    b.setIconSize(QSize(16, 16))
                    b.setText("")
                elif not text:
                    b.setText(icon)
            b.setToolTip(tip)
            b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            b.setCheckable(checkable)
            if name:
                b.setObjectName(name)
            b.clicked.connect(lambda _=False: slot())
            lay.addWidget(b)
            return b

        # Menu utama: satu tombol hamburger berisi submenu File/Edit/View/Go/Help
        if fallback_menus:
            top = QMenu(self)
            for _label, menu in fallback_menus:
                top.addMenu(menu)
            mh = QToolButton()
            ic = QIcon.fromTheme("application-menu")
            if not ic.isNull():
                mh.setIcon(ic)
                mh.setIconSize(QSize(16, 16))
            else:
                mh.setText("☰")
            mh.setToolTip("Menu")
            mh.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            mh.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
            mh.setMenu(top)
            lay.addWidget(mh)
            lay.addSpacing(6)

        self.side_btn = btn("", win.toggle_sidebar, "Show / hide sidebar (F12)",
                            checkable=True, icon="sidebar-collapse-left")
        btn("", win.open_dialog, "Open file (Ctrl+O)", icon="document-open")
        btn("", win.prev_page, "Previous page", icon="go-previous")

        self.spin = QSpinBox()
        self.spin.setMinimum(1)
        self.spin.setKeyboardTracking(False)
        self.spin.setFixedHeight(22)
        self.spin.valueChanged.connect(win.goto_page)
        lay.addWidget(self.spin)

        self.total = QLabel("/ 0")
        lay.addWidget(self.total)

        btn("", win.next_page, "Next page", icon="go-next")
        btn("", win.zoom_out, "Zoom out (Ctrl+-)", icon="zoom-out")

        self.zoom = QComboBox()
        self.zoom.setEditable(False)
        self.zoom.addItems(["Fit Page", "Fit Width", "Actual Size"]
                           + [f"{p}%" for p in ZOOM_PRESETS])
        self.zoom.setFixedWidth(96)
        self.zoom.setToolTip("Zoom")
        self.zoom.activated.connect(win.zoom_combo_activated)
        lay.addWidget(self.zoom)

        btn("", win.zoom_in, "Zoom in (Ctrl++)", icon="zoom-in")
        btn("", win.fit_width, "Fit width (Ctrl+2)", icon="zoom-fit-width")
        btn("", win.fit_page, "Fit page (Ctrl+0)", icon="zoom-fit-best")

        self.title = ElidedLabel(APP_NAME)
        lay.addWidget(self.title, 1)  # area drag

        b = btn("—", win.showMinimized, "Minimize", name="winbtn")
        b.setFixedSize(22, 22)
        self.max_btn = btn("☐", win.toggle_max, "Maximize", name="winbtn")
        self.max_btn.setFixedSize(22, 22)
        b = btn("✕", win.close, "Close", name="close")
        b.setFixedSize(22, 22)

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            wh = self.win.windowHandle()
            if wh is not None:
                wh.startSystemMove()

    def mouseDoubleClickEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self.win.toggle_max()


class RecentCard(QFrame):
    """Kartu thumbnail satu file PDF terakhir."""

    def __init__(self, path, thumb, open_cb, remove_cb=None, parent=None):
        super().__init__(parent)
        self.setObjectName("welcomeCard")
        self.setFixedWidth(152)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Maximum)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._path = path
        self._open = open_cb
        lay = QVBoxLayout(self)
        lay.setContentsMargins(6, 6, 6, 6)
        lay.setSpacing(4)
        wrap = QWidget()
        iw, ih = (140, 198)
        if not thumb.isNull():
            iw, ih = thumb.width(), thumb.height()
        wrap.setFixedSize(iw, ih)
        wl = QVBoxLayout(wrap)
        wl.setContentsMargins(0, 0, 0, 0)
        img = QLabel()
        img.setAlignment(Qt.AlignmentFlag.AlignCenter)
        if not thumb.isNull():
            img.setPixmap(thumb)
        else:
            img.setText("PDF")
        wl.addWidget(img)
        if remove_cb is not None:
            close = QToolButton(wrap)
            close.setText("✕")
            close.setObjectName("welcomeClose")
            close.setToolTip("Remove from recent")
            close.setCursor(Qt.CursorShape.PointingHandCursor)
            close.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            close.setGeometry(iw - 22, 2, 20, 20)
            close.clicked.connect(lambda _=False, p=path: remove_cb(p))
        lay.addWidget(wrap)
        name = QLabel(os.path.basename(path))
        name.setAlignment(Qt.AlignmentFlag.AlignLeft
                          | Qt.AlignmentFlag.AlignVCenter)
        name.setToolTip(path)
        lay.addWidget(name)

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self._open(self._path)
        super().mousePressEvent(e)


class WelcomeWidget(QWidget):
    """Tampilan awal: daftar PDF terakhir dengan thumbnail."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("welcome")
        self._open = None
        self._remove = None
        self._cache = {}
        outer = QVBoxLayout(self)
        outer.setContentsMargins(18, 16, 18, 16)
        outer.setSpacing(10)
        title = QLabel("Recently Opened")
        title.setObjectName("welcomeTitle")
        outer.addWidget(title)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.container = QWidget()
        self.grid = QGridLayout(self.container)
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.grid.setSpacing(12)
        self.grid.setAlignment(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop)
        self.scroll.setWidget(self.container)
        outer.addWidget(self.scroll, 1)

    def set_open_callback(self, fn):
        self._open = fn

    def set_remove_callback(self, fn):
        self._remove = fn

    def _thumb(self, path):
        if path in self._cache:
            return self._cache[path]
        pix = QPixmap()
        try:
            doc = QPdfDocument()
            if doc.load(path) == QPdfDocument.Error.None_:
                ps = doc.pagePointSize(0)
                w = 140.0
                h = w * (ps.height() / ps.width()) if ps.width() > 0 else 198.0
                h = max(60.0, min(h, 320.0))
                pix = QPixmap.fromImage(doc.render(0, QSize(int(w), int(h))))
        except Exception:
            pix = QPixmap()
        self._cache[path] = pix
        return pix

    def refresh(self, paths):
        while self.grid.count():
            item = self.grid.takeAt(0)
            w = item.widget()
            if w is not None:
                w.deleteLater()
        paths = [p for p in paths if os.path.isfile(p)]
        if not paths:
            empty = QLabel("No recent documents.")
            empty.setObjectName("welcomeEmpty")
            empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.grid.addWidget(empty, 0, 0, 1, 4)
            return
        cols = 4
        for c in range(cols):
            self.grid.setColumnStretch(c, 0)
        for r in range((len(paths) + cols - 1) // cols):
            self.grid.setRowStretch(r, 0)
        for i, p in enumerate(paths):
            r, c = divmod(i, cols)
            self.grid.addWidget(RecentCard(p, self._thumb(p), self._open, self._remove), r, c)


class Tab:
    """Satu dokumen terbuka: dokumen, view, pencarian, bookmark, halaman."""

    def __init__(self):
        self.path = None
        self.doc = None
        self.view = None
        self.search = None
        self.bookmarks = None
        self.page_model = None
        self.ready = False
        self.has_bookmarks = False
        self._max_w = 612.0
        self._find_idx = -1


class SundaPDF(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowFlags(Qt.WindowType.Window | Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setWindowTitle(APP_NAME)  # tetap tampil di taskbar
        self.setMinimumSize(560, 360)
        self.setMouseTracking(True)
        self.setAcceptDrops(True)

        self.settings = QSettings("Merdekasoft", "sunda-pdf")
        self.tabs = []
        self._cur = -1
        self._blank = Tab()
        self.path = None
        self.ready = False
        self.presentation = False
        self._pres_saved = None
        self._was_max = False
        self._max_w = 612.0
        self._find_idx = -1
        self._pan = None
        self._panned = False
        self._sidebar_pref = self.settings.value("sidebar", True, type=bool)
        self._sidebar_forced = False
        self._has_bookmarks = False
        self.act = {}

        # ---- dokumen & view ----
        self.doc = QPdfDocument(self)
        self.view = QPdfView()
        self.view.setDocument(self.doc)
        self.view.setPageMode(QPdfView.PageMode.MultiPage)
        self.view.setZoomMode(QPdfView.ZoomMode.FitToWidth)
        self.view.setPageSpacing(6)
        self.view.setDocumentMargins(QMargins(6, 6, 6, 6))
        # FitToWidth: lebar viewport memengaruhi zoom, sehingga muncul/hilangnya
        # scrollbar vertikal bisa memicu loop tak berujung (CPU 100%).
        # Ruang scrollbar dipesan permanen agar lebar fit stabil.
        self.view.setVerticalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOn)
        self.view.viewport().installEventFilter(self)
        self.view.installEventFilter(self)
        nav = self.view.pageNavigator()
        nav.currentPageChanged.connect(self._page_changed)
        nav.backAvailableChanged.connect(lambda v: self._set_enabled("back", v))
        nav.forwardAvailableChanged.connect(lambda v: self._set_enabled("forward", v))
        self.view.zoomModeChanged.connect(lambda *_: self._sync_zoom_ui())
        self.view.zoomFactorChanged.connect(lambda *_: self._sync_zoom_ui())

        self.search = QPdfSearchModel(self)
        self.search.setDocument(self.doc)
        self.view.setSearchModel(self.search)

        self.bookmarks = QPdfBookmarkModel(self)
        self.bookmarks.setDocument(self.doc)

        # ---- aksi & menu (harus sebelum titlebar, untuk fallback) ----
        self._build_actions()
        self.menus = self._build_menus()
        self.use_global_menu = global_menu_available()
        if self.use_global_menu:
            mb = self.menuBar()          # diekspor ke global menu KDE Wayland (dbusmenu)
            for _label, menu in self.menus:
                mb.addMenu(menu)
        # menu hamburger di titlebar selalu tersedia (in-window)

        self.titlebar = TitleBar(
            self, [(name.replace("&", ""), menu) for name, menu in self.menus])

        # ---- sidebar ----
        self.toc = QTreeView()
        self.toc.setStyle(QStyleFactory.create("Fusion"))
        self.toc.setModel(self.bookmarks)
        self.toc.setHeaderHidden(True)
        self.toc.setEditTriggers(QTreeView.EditTrigger.NoEditTriggers)
        self.toc.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.toc.clicked.connect(self._toc_activated)
        self.toc.activated.connect(self._toc_activated)
        # Fallback: daftar halaman (bisa diklik) bila PDF tanpa outline
        self.page_model = QStandardItemModel(self)
        self.no_bm = QLabel("This document has no bookmarks.")
        self.no_bm.setObjectName("nobookmarks")
        self.no_bm.setWordWrap(True)
        self.no_bm.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        self.sidebar = QStackedWidget()
        self.sidebar.setObjectName("sidebar")
        self.sidebar.addWidget(self.toc)
        self.sidebar.addWidget(self.no_bm)
        self.sidebar.setMinimumWidth(140)
        self.bookmarks.modelReset.connect(self._bookmarks_changed)
        self.bookmarks.rowsInserted.connect(self._bookmarks_changed)

        # ---- find bar ----
        self.findbar = self._build_findbar()
        self.findbar.hide()
        self._find_timer = QTimer(self)
        self._find_timer.setSingleShot(True)
        self._find_timer.setInterval(200)
        self._find_timer.timeout.connect(self._run_search)
        self._settle_timer = QTimer(self)
        self._settle_timer.setSingleShot(True)
        self._settle_timer.setInterval(300)
        self._settle_timer.timeout.connect(self._search_settled)
        self.search.rowsInserted.connect(self._search_changed)
        self.search.modelReset.connect(self._search_changed)

        # ---- susunan ----
        self.welcome = WelcomeWidget()
        self.welcome.set_open_callback(self.open_file)
        self.welcome.set_remove_callback(self._remove_recent)
        self.tabbar = QTabBar()
        self.tabbar.setObjectName("tabbar")
        self.tabbar.setTabsClosable(True)
        self.tabbar.setMovable(True)
        self.tabbar.setExpanding(False)
        self.tabbar.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.tabbar.tabBarClicked.connect(self._on_tab_clicked)
        self.tabbar.tabCloseRequested.connect(self._close_tab)
        self.stack = QStackedWidget()
        self.stack.addWidget(self.welcome)
        self.stack.setCurrentWidget(self.welcome)

        right = QWidget()
        rl = QVBoxLayout(right)
        rl.setContentsMargins(0, 0, 0, 0)
        rl.setSpacing(0)
        rl.addWidget(self.tabbar)
        rl.addWidget(self.stack, 1)
        rl.addWidget(self.findbar)

        self.splitter = QSplitter(Qt.Orientation.Horizontal)
        self.splitter.setChildrenCollapsible(False)
        self.splitter.setHandleWidth(1)
        self.splitter.addWidget(self.sidebar)
        self.splitter.addWidget(right)
        self.splitter.setStretchFactor(0, 0)
        self.splitter.setStretchFactor(1, 1)
        self.splitter.setSizes([240, 760])

        root = QWidget()
        self.root = root
        root.setObjectName("root")
        root.setCursor(Qt.CursorShape.ArrowCursor)  # cegah kursor resize "menempel"
        v = QVBoxLayout(root)
        v.setContentsMargins(1, 1, 1, 1)
        v.setSpacing(0)
        v.addWidget(self.titlebar)
        v.addWidget(self.splitter, 1)

        # Margin EDGE: tepi jendela milik QMainWindow -> bisa di-resize
        self.holder = QWidget()
        self.holder.setObjectName("holder")
        self.holder.setMouseTracking(True)
        self.holder_layout = QVBoxLayout(self.holder)
        self.holder_layout.setContentsMargins(EDGE, EDGE, EDGE, EDGE)
        self.holder_layout.addWidget(root)
        self.setCentralWidget(self.holder)
        self.setStyleSheet(build_style(self.palette()))
        # Ikuti perubahan tema sistem (terang/gelap) secara dinamis
        try:
            QGuiApplication.styleHints().colorSchemeChanged.connect(
                lambda *_: self.setStyleSheet(build_style(QGuiApplication.palette())))
        except Exception:
            pass

        # ---- doc signals ----
        self.doc.statusChanged.connect(self._doc_status)
        self.doc.passwordRequired.connect(
            lambda: QTimer.singleShot(0, self._ask_password))

        # ---- ukuran awal ----
        size = self.settings.value("size")
        self.resize(size if isinstance(size, QSize) else QSize(1000, 750))
        self._rebuild_recent()
        self._update_actions()
        self._apply_sidebar()
        self._sync_zoom_ui()
        self._update_window_state()
        self.welcome.refresh(self._recent())
        self.stack.setCurrentWidget(self.welcome)
        self._rebuild_tabbar()

    # ---- delegasi ke tab aktif ----
    @property
    def current(self):
        if 0 <= self._cur < len(self.tabs):
            return self.tabs[self._cur]
        return self._blank

    def _delegate(name):
        def getter(self):
            return getattr(self.current, name)

        def setter(self, value):
            setattr(self.current, name, value)

        return property(getter, setter)

    doc = _delegate("doc")
    view = _delegate("view")
    search = _delegate("search")
    bookmarks = _delegate("bookmarks")
    page_model = _delegate("page_model")
    ready = _delegate("ready")
    path = _delegate("path")
    _max_w = _delegate("_max_w")
    _has_bookmarks = _delegate("has_bookmarks")
    _find_idx = _delegate("_find_idx")

    # =====================================================================
    # aksi & menu
    # =====================================================================
    def _act(self, key, text, slot, shortcut=None, checkable=False, icon=None):
        a = QAction(text, self)
        if icon:
            a.setIcon(QIcon.fromTheme(icon))
        if shortcut:
            keys = shortcut if isinstance(shortcut, (list, tuple)) else [shortcut]
            a.setShortcuts([QKeySequence(k) for k in keys])
            a.setShortcutContext(Qt.ShortcutContext.WindowShortcut)
        a.setCheckable(checkable)
        if checkable:
            a.triggered.connect(slot)
        else:
            a.triggered.connect(lambda _=False: slot())
        # Pasang di jendela: shortcut tetap hidup walau menu bar disembunyikan
        self.addAction(a)
        self.act[key] = a
        return a

    def _build_actions(self):
        S = QKeySequence.StandardKey
        # File
        self._act("open", "&Open...", self.open_dialog, S.Open, icon="document-open")
        self._act("reload", "&Reload", self.reload, "Ctrl+R", icon="document-revert")
        self._act("close_doc", "&Close", self.close_document, "Ctrl+W",
                  icon="document-close")
        self._act("save_as", "&Save a Copy As...", self.save_as, "Ctrl+S",
                  icon="document-save-as")
        self._act("print", "&Print...", self.print_document, "Ctrl+P",
                  icon="document-print")
        self._act("folder", "Show in &Folder", self.show_in_folder,
                  icon="system-file-manager")
        self._act("props", "Propert&ies", self.show_properties, "Ctrl+D",
                  icon="document-properties")
        self._act("quit", "&Quit", self.close, "Ctrl+Q", icon="application-exit")
        # Edit
        self._act("copy_page", "&Copy Page Text", self.copy_page_text, "Ctrl+Shift+C",
                  icon="edit-copy")
        self._act("find", "&Find...", self.show_find, S.Find, icon="edit-find")
        self._act("find_next", "Find &Next", lambda: self.find_step(1), "F3",
                  icon="go-next")
        self._act("find_prev", "Find &Previous", lambda: self.find_step(-1), "Shift+F3",
                  icon="go-previous")
        # View
        self._act("single", "&Single Page", lambda: self.set_page_mode(
            QPdfView.PageMode.SinglePage), "Ctrl+6", checkable=True,
            icon="view-pages-single")
        self._act("continuous", "&Continuous", lambda: self.set_page_mode(
            QPdfView.PageMode.MultiPage), "Ctrl+7", checkable=True,
            icon="view-pages-continuous")
        self.act["continuous"].setChecked(True)
        grp = QActionGroup(self)
        grp.addAction(self.act["single"])
        grp.addAction(self.act["continuous"])
        self._act("fit_page", "Fit &Page", self.fit_page, "Ctrl+0",
                  icon="zoom-fit-best")
        self._act("actual", "&Actual Size", lambda: self.set_zoom(1.0), "Ctrl+1",
                  icon="zoom-original")
        self._act("fit_width", "Fit &Width", self.fit_width, "Ctrl+2",
                  icon="zoom-fit-width")
        self._act("zoom_in", "Zoom &In", self.zoom_in, ["Ctrl++", "Ctrl+="],
                  icon="zoom-in")
        self._act("zoom_out", "Zoom &Out", self.zoom_out, "Ctrl+-", icon="zoom-out")
        self._act("sidebar", "Show &Sidebar", self.toggle_sidebar, "F12",
                  checkable=True, icon="sidebar-collapse-left")
        self._act("present", "Pre&sentation", self.toggle_presentation, "F5",
                  icon="view-presentation")
        self._act("full", "&Full Screen", self.toggle_full, "F11",
                  icon="view-fullscreen")
        # Go
        self._act("next", "&Next Page", self.next_page, ["Right", "N"], icon="go-next")
        self._act("prev", "&Previous Page", self.prev_page, ["Left", "P"],
                  icon="go-previous")
        self._act("first", "&First Page", lambda: self.goto_page(1), "Home",
                  icon="go-first")
        self._act("last", "&Last Page", lambda: self.goto_page(self.doc.pageCount()),
                  "End", icon="go-last")
        self._act("goto", "&Go to Page...", self.goto_dialog, "Ctrl+G", icon="go-jump")
        self._act("back", "&Back", self.nav_back, "Alt+Left", icon="go-previous")
        self._act("forward", "&Forward", self.nav_forward, "Alt+Right", icon="go-next")
        # Help
        self._act("keys", "&Keyboard Shortcuts", self.show_shortcuts, "F1",
                  icon="help-contents")
        self._act("about", "&About Sunda PDF", self.show_about, icon="help-about")
        # Tanpa menu
        self._act("scroll_down", "Scroll Down", lambda: self.scroll_page(1), "Space")
        self._act("scroll_up", "Scroll Up", lambda: self.scroll_page(-1), "Shift+Space")
        self._act("escape", "Escape", self._escape, "Esc")

    def _build_menus(self):
        A = self.act

        def make(title, items):
            menu = QMenu(title, self)
            for it in items:
                if it is None:
                    menu.addSeparator()
                elif isinstance(it, QMenu):
                    menu.addMenu(it)
                else:
                    menu.addAction(A[it])
            return menu

        self.recent_menu = QMenu("Open &Recent", self)
        self.recent_menu.setIcon(QIcon.fromTheme("document-open-recent"))

        zoom_menu = QMenu("&Zoom", self)
        zoom_menu.setIcon(QIcon.fromTheme("zoom-in"))
        for pct in ZOOM_PRESETS:
            a = zoom_menu.addAction(f"{pct}%")
            a.triggered.connect(lambda _=False, p=pct: self.set_zoom(p / 100.0))

        file_m = make("&File", ["open", self.recent_menu, "reload", "close_doc", None,
                                "save_as", "print", None, "folder", "props", None,
                                "quit"])
        edit_m = make("&Edit", ["copy_page", None, "find", "find_next", "find_prev"])
        view_m = make("&View", ["single", "continuous", None, "fit_page", "actual",
                                "fit_width", zoom_menu, "zoom_in", "zoom_out", None,
                                "sidebar", None, "present", "full"])
        go_m = make("&Go", ["next", "prev", "first", "last", None, "goto", None,
                            "back", "forward"])
        help_m = make("&Help", ["keys", None, "about"])
        for menu, icon in ((file_m, "document-open"), (edit_m, "edit-copy"),
                           (view_m, "view-pages-single"), (go_m, "go-jump"),
                           (help_m, "help-contents")):
            menu.setIcon(QIcon.fromTheme(icon))
        return [("&File", file_m), ("&Edit", edit_m), ("&View", view_m),
                ("&Go", go_m), ("&Help", help_m)]

    def _set_enabled(self, key, value):
        self.act[key].setEnabled(bool(value) and self.ready)

    def _update_actions(self):
        needs_doc = ("reload", "close_doc", "save_as", "print", "folder", "props",
                     "copy_page", "find", "find_next", "find_prev", "single",
                     "continuous", "fit_page", "actual", "fit_width", "zoom_in",
                     "zoom_out", "present", "next", "prev", "first", "last", "goto",
                     "scroll_down", "scroll_up")
        for k in needs_doc:
            self.act[k].setEnabled(self.ready)
        nav = self.view.pageNavigator()
        self.act["back"].setEnabled(self.ready and nav.backAvailable())
        self.act["forward"].setEnabled(self.ready and nav.forwardAvailable())
        self.act["print"].setEnabled(self.ready and QPrintDialog is not None)

    def _build_findbar(self):
        bar = QWidget()
        bar.setObjectName("findbar")
        lay = QHBoxLayout(bar)
        lay.setContentsMargins(8, 4, 4, 4)
        lay.setSpacing(4)
        lay.addWidget(QLabel("Find:"))
        self.find_edit = QLineEdit()
        self.find_edit.setClearButtonEnabled(True)
        self.find_edit.textChanged.connect(lambda _t: self._find_timer.start())
        self.find_edit.returnPressed.connect(lambda: self.find_step(1))
        lay.addWidget(self.find_edit)
        for text, step, tip in (("◀", -1, "Previous match (Shift+F3)"),
                                ("▶", 1, "Next match (F3)")):
            b = QPushButton(text)
            b.setToolTip(tip)
            b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            b.clicked.connect(lambda _=False, s=step: self.find_step(s))
            lay.addWidget(b)
        self.find_label = QLabel("")
        self.find_label.setMinimumWidth(90)
        lay.addWidget(self.find_label)
        lay.addStretch(1)
        close = QPushButton("✕")
        close.setToolTip("Close (Esc)")
        close.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        close.clicked.connect(self.hide_find)
        lay.addWidget(close)
        return bar

    # =====================================================================
    # dokumen
    # =====================================================================
    def _pos_key(self, path):
        return "pos/" + hashlib.sha1(path.encode("utf-8")).hexdigest()[:20]

    def _create_tab(self, path):
        tab = Tab()
        tab.path = path
        tab.doc = QPdfDocument(self)
        tab.view = QPdfView()
        tab.view.setDocument(tab.doc)
        tab.view.setPageMode(QPdfView.PageMode.MultiPage)
        tab.view.setZoomMode(QPdfView.ZoomMode.FitToWidth)
        tab.view.setPageSpacing(6)
        tab.view.setDocumentMargins(QMargins(6, 6, 6, 6))
        # Lihat catatan di __init__: cegah loop scrollbar pada mode FitToWidth.
        tab.view.setVerticalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOn)
        tab.view.viewport().installEventFilter(self)
        tab.view.installEventFilter(self)
        nav = tab.view.pageNavigator()
        nav.currentPageChanged.connect(lambda p, t=tab: self._page_changed(p, t))
        nav.backAvailableChanged.connect(
            lambda v, t=tab: self._set_enabled("back", v) if t is self.current else None)
        nav.forwardAvailableChanged.connect(
            lambda v, t=tab: self._set_enabled("forward", v) if t is self.current else None)
        tab.view.zoomModeChanged.connect(
            lambda *_: self._sync_zoom_ui() if tab is self.current else None)
        tab.view.zoomFactorChanged.connect(
            lambda *_: self._sync_zoom_ui() if tab is self.current else None)
        tab.search = QPdfSearchModel(self)
        tab.search.setDocument(tab.doc)
        tab.view.setSearchModel(tab.search)
        tab.search.rowsInserted.connect(
            lambda *_: self._search_changed() if tab is self.current else None)
        tab.search.modelReset.connect(
            lambda *_: self._search_changed() if tab is self.current else None)
        tab.bookmarks = QPdfBookmarkModel(self)
        tab.bookmarks.setDocument(tab.doc)
        tab.bookmarks.modelReset.connect(lambda *_: self._bookmarks_changed(tab=tab))
        tab.bookmarks.rowsInserted.connect(lambda *_: self._bookmarks_changed(tab=tab))
        tab.page_model = QStandardItemModel(self)
        tab.doc.statusChanged.connect(lambda s, t=tab: self._doc_status(s, t))
        tab.doc.passwordRequired.connect(
            lambda t=tab: QTimer.singleShot(0, lambda: self._ask_password(t)))
        return tab

    def _rebuild_tabbar(self):
        self.tabbar.blockSignals(True)
        while self.tabbar.count():
            self.tabbar.removeTab(0)
        for t in self.tabs:
            i = self.tabbar.addTab(os.path.basename(t.path or ""))
            self.tabbar.setTabToolTip(i, t.path or "")
        if 0 <= self._cur < len(self.tabs):
            self.tabbar.setCurrentIndex(self._cur)
        self.tabbar.setVisible(len(self.tabs) > 1)
        self.tabbar.blockSignals(False)

    def _set_current(self, i):
        if i == self._cur and 0 <= i < len(self.tabs):
            return
        self._save_position()
        self.hide_find()
        self._cur = i
        tab = self.current
        if tab.view is not None and self.stack.indexOf(tab.view) == -1:
            self.stack.addWidget(tab.view)
        self.stack.setCurrentWidget(tab.view if tab.view is not None else self.welcome)
        self._rebuild_tabbar()
        self._sync_current_ui()

    def _sync_current_ui(self):
        tab = self.current
        self._has_bookmarks = tab.has_bookmarks
        if tab.ready and tab.doc is not None:
            n = tab.doc.pageCount()
            self._max_w = max((tab.doc.pagePointSize(i).width() for i in range(n)),
                              default=612.0) or 612.0
            tb = self.titlebar
            tb.spin.blockSignals(True)
            tb.spin.setMaximum(max(n, 1))
            tb.spin.setValue(tab.view.pageNavigator().currentPage() + 1)
            tb.spin.blockSignals(False)
            tb.total.setText(f"/ {n}")
            name = os.path.basename(tab.path)
            tb.title.setText(name)
            self.setWindowTitle(f"{name} - {APP_NAME}")
        else:
            self._reset_ui()
        self._bookmarks_changed(tab=tab)
        self._sync_zoom_ui()
        self._update_actions()
        self._apply_sidebar()

    def _on_tab_clicked(self, i):
        self._set_current(i)

    def _close_tab(self, i):
        if not (0 <= i < len(self.tabs)):
            return
        tab = self.tabs[i]
        if i == self._cur:
            self._save_position()
            self.hide_find()
        if tab.doc is not None:
            tab.doc.close()
        if tab.view is not None:
            self.stack.removeWidget(tab.view)
            tab.view.deleteLater()
        self.tabs.pop(i)
        if not self.tabs:
            self._cur = -1
            self._rebuild_tabbar()
            self._reset_ui()
            return
        newi = min(i, len(self.tabs) - 1)
        self._cur = -1
        self._set_current(newi)

    def open_file(self, path):
        if not path:
            return
        path = os.path.abspath(path)
        if not os.path.isfile(path):
            QMessageBox.warning(self, APP_NAME, f"File not found:\n{path}")
            return
        for i, t in enumerate(self.tabs):
            if t.path == path:
                self._set_current(i)
                return
        self._save_position()
        self.hide_find()
        self._sidebar_forced = False
        tab = self._create_tab(path)
        self.tabs.append(tab)
        self._cur = -1
        self._set_current(len(self.tabs) - 1)
        err = tab.doc.load(path)
        if err not in (QPdfDocument.Error.None_, QPdfDocument.Error.IncorrectPassword):
            self._load_failed(err, tab)

    def open_dialog(self):
        start = self.settings.value("last_dir", os.path.expanduser("~"), type=str)
        path, _ = QFileDialog.getOpenFileName(
            self, "Open PDF", start, "PDF Document (*.pdf);;All files (*)")
        if path:
            self.settings.setValue("last_dir", os.path.dirname(path))
            self.open_file(path)

    def reload(self):
        if self.path:
            self.open_file(self.path)

    def close_document(self):
        if 0 <= self._cur < len(self.tabs):
            self._close_tab(self._cur)

    def _load_failed(self, err, tab=None):
        tab = tab or self.current
        name = os.path.basename(tab.path or "")
        tab.path = None
        tab.ready = False
        QMessageBox.warning(self, APP_NAME,
                            f"Cannot open this file.\n{name}\n\n({err.name})")
        if tab in self.tabs:
            self._close_tab(self.tabs.index(tab))

    def _ask_password(self, tab=None):
        tab = tab or self.current
        pw, ok = QInputDialog.getText(
            self, "Password required", "This document is password protected:",
            QLineEdit.EchoMode.Password)
        if ok:
            tab.doc.setPassword(pw)
        elif tab in self.tabs:
            self._close_tab(self.tabs.index(tab))

    def _doc_status(self, status, tab=None):
        tab = tab or self.current
        if status == QPdfDocument.Status.Ready:
            self._doc_ready(tab)
        elif status == QPdfDocument.Status.Null:
            tab.ready = False
            if tab is self.current:
                self._reset_ui()
        elif status == QPdfDocument.Status.Error:
            if tab.doc.error() != QPdfDocument.Error.IncorrectPassword:
                self._load_failed(tab.doc.error(), tab)

    def _reset_ui(self):
        tb = self.titlebar
        tb.spin.blockSignals(True)
        tb.spin.setMaximum(1)
        tb.spin.setValue(1)
        tb.spin.blockSignals(False)
        tb.total.setText("/ 0")
        tb.title.setText(APP_NAME)
        self.setWindowTitle(APP_NAME)
        self._has_bookmarks = False
        self._apply_sidebar()
        self._update_actions()
        self.stack.setCurrentWidget(self.welcome)
        self.welcome.refresh(self._recent())

    def _doc_ready(self, tab=None):
        tab = tab or self.current
        n = tab.doc.pageCount()
        tab.ready = True
        if tab is not self.current:
            return
        self.stack.setCurrentWidget(tab.view)
        self._max_w = max((tab.doc.pagePointSize(i).width() for i in range(n)),
                          default=612.0) or 612.0
        nav = tab.view.pageNavigator()
        nav.clear()  # buang history & halaman sisa dokumen sebelumnya
        tb = self.titlebar
        tb.spin.blockSignals(True)
        tb.spin.setMaximum(max(n, 1))
        tb.spin.setValue(nav.currentPage() + 1)
        tb.spin.blockSignals(False)
        tb.total.setText(f"/ {n}")
        name = os.path.basename(tab.path)
        tb.title.setText(name)
        self.setWindowTitle(f"{name} - {APP_NAME}")
        self._add_recent(tab.path)
        self._rebuild_tabbar()
        self._update_actions()
        self._restore_position()
        self._bookmarks_changed(tab=tab)
        tab.view.setFocus()

    # ---- posisi tersimpan per file ----
    def _save_position(self):
        if not (self.path and self.ready):
            return
        zm = self.view.zoomMode()
        if zm == QPdfView.ZoomMode.FitToWidth:
            tok = "w"
        elif zm == QPdfView.ZoomMode.FitInView:
            tok = "p"
        else:
            tok = f"{self.view.zoomFactor():.4f}"
        page = self.view.pageNavigator().currentPage()
        self.settings.setValue(self._pos_key(self.path), f"{page}|{tok}")

    def _restore_position(self):
        page, tok = 0, "w"
        saved = self.settings.value(self._pos_key(self.path), "", type=str)
        if saved and "|" in saved:
            p, tok = saved.split("|", 1)
            page = int(p) if p.isdigit() else 0
        if page >= self.doc.pageCount():
            page = 0

        def apply_zoom():
            if tok == "p":
                self.fit_page()
            elif tok == "w":
                self.fit_width()
            else:
                try:
                    self.set_zoom(float(tok))
                except ValueError:
                    self.fit_width()
            if page > 0:
                self._jump_when_laid_out(page, tries=30)

        QTimer.singleShot(40, apply_zoom)

    def _jump_when_laid_out(self, page, tries):
        """Loncat ke halaman setelah layout view selesai (scrollbar sudah punya rentang)."""
        if not self.ready:
            return
        if self.view.verticalScrollBar().maximum() > 0 or tries <= 0:
            self.goto_page(page + 1)
            QTimer.singleShot(80, lambda: self.goto_page(page + 1)
                              if self.view.pageNavigator().currentPage() != page
                              and self.ready else None)
        else:
            QTimer.singleShot(40, lambda: self._jump_when_laid_out(page, tries - 1))

    # ---- file terakhir ----
    def _recent(self):
        value = self.settings.value("recent", [])
        if isinstance(value, str):
            value = [value]
        return [p for p in (value or []) if isinstance(p, str)]

    def _add_recent(self, path):
        items = [p for p in self._recent() if p != path]
        items.insert(0, path)
        self.settings.setValue("recent", items[:MAX_RECENT])
        self._rebuild_recent()

    def _clear_recent(self):
        self.settings.setValue("recent", [])
        self._rebuild_recent()

    def _remove_recent(self, path):
        items = [p for p in self._recent() if p != path]
        self.settings.setValue("recent", items)
        self._rebuild_recent()
        if self.stack.currentWidget() is self.welcome:
            self.welcome.refresh(self._recent())

    def _rebuild_recent(self):
        m = self.recent_menu
        m.clear()
        items = [p for p in self._recent() if os.path.isfile(p)]
        if not items:
            a = m.addAction("(empty)")
            a.setEnabled(False)
            return
        for p in items:
            a = m.addAction(os.path.basename(p))
            a.setToolTip(p)
            a.triggered.connect(lambda _=False, path=p: self.open_file(path))
        m.addSeparator()
        m.addAction("Clear List").triggered.connect(lambda _=False: self._clear_recent())

    # ---- save / print / info ----
    def save_as(self):
        if not self.path:
            return
        target, _ = QFileDialog.getSaveFileName(
            self, "Save a Copy As", self.path, "PDF Document (*.pdf)")
        if not target or os.path.abspath(target) == self.path:
            return
        try:
            shutil.copyfile(self.path, target)
        except OSError as exc:
            QMessageBox.warning(self, APP_NAME, f"Cannot save the file:\n{exc}")

    def show_in_folder(self):
        if self.path:
            QDesktopServices.openUrl(QUrl.fromLocalFile(os.path.dirname(self.path)))

    def print_document(self):
        if not (self.ready and QPrintDialog is not None):
            return
        n = self.doc.pageCount()
        printer = QPrinter(QPrinter.PrinterMode.HighResolution)
        printer.setResolution(300)
        dlg = QPrintDialog(printer, self)
        dlg.setOption(QAbstractPrintDialog.PrintDialogOption.PrintPageRange, True)
        dlg.setMinMax(1, n)
        if not dlg.exec():
            return
        first, last = 1, n
        if printer.printRange() == QPrinter.PrintRange.PageRange:
            first = max(1, printer.fromPage())
            last = min(n, printer.toPage() or n)
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        painter = QPainter()
        try:
            if not painter.begin(printer):
                raise RuntimeError("Cannot start the printer.")
            for page in range(first - 1, last):
                if page > first - 1:
                    printer.newPage()
                size = self.doc.pagePointSize(page)
                rect = printer.pageRect(QPrinter.Unit.DevicePixel)
                scale = min(rect.width() / size.width(), rect.height() / size.height())
                img = self.doc.render(page, QSize(int(size.width() * scale),
                                                  int(size.height() * scale)))
                painter.drawImage(0, 0, img)
        except Exception as exc:  # noqa: BLE001 - tampilkan apa pun kegagalannya
            QMessageBox.warning(self, APP_NAME, f"Printing failed:\n{exc}")
        finally:
            if painter.isActive():
                painter.end()
            QApplication.restoreOverrideCursor()

    def show_properties(self):
        if not self.ready:
            return
        F = QPdfDocument.MetaDataField

        def meta(field):
            v = self.doc.metaData(field)
            if hasattr(v, "toString"):
                v = v.toString("yyyy-MM-dd HH:mm") if v.isValid() else ""
            return str(v or "-").replace("<", "&lt;")

        size_kb = os.path.getsize(self.path) / 1024
        size = f"{size_kb / 1024:.2f} MB" if size_kb >= 1024 else f"{size_kb:.0f} KB"
        rows = [("File", self.path.replace("<", "&lt;")), ("Size", size),
                ("Pages", str(self.doc.pageCount())),
                ("Title", meta(F.Title)), ("Author", meta(F.Author)),
                ("Subject", meta(F.Subject)), ("Keywords", meta(F.Keywords)),
                ("Creator", meta(F.Creator)), ("Producer", meta(F.Producer)),
                ("Created", meta(F.CreationDate)),
                ("Modified", meta(F.ModificationDate))]
        html = "<table cellpadding='3'>" + "".join(
            f"<tr><td><b>{k}</b></td><td>{v}</td></tr>" for k, v in rows) + "</table>"
        QMessageBox.information(self, "Properties", html)

    def copy_page_text(self):
        if self.ready:
            page = self.view.pageNavigator().currentPage()
            QApplication.clipboard().setText(self.doc.getAllText(page).text())

    def show_shortcuts(self):
        dlg = QDialog(self)
        dlg.setWindowTitle("Keyboard Shortcuts")
        lay = QVBoxLayout(dlg)
        label = QLabel(SHORTCUTS_HTML)
        label.setTextFormat(Qt.TextFormat.RichText)
        lay.addWidget(label)
        dlg.exec()

    def show_about(self):
        QMessageBox.about(
            self, f"About {APP_NAME}",
            f"<h3>{APP_NAME}</h3>"
            f"<p>A lightweight, fast PDF document viewer built with PySide6 and "
            f"QtPdf. It provides a clean interface with a document outline, "
            f"full-text search, zoom controls, and presentation mode.</p>"
            f"<p><b>Version {APP_VERSION}</b><br>"
            f"Qt {qVersion()} &middot; QtPdf</p>"
            f"<p style='color:#888;'>Released under the MIT License.</p>")

    # =====================================================================
    # navigasi
    # =====================================================================
    def _page_changed(self, page, tab=None):
        tab = tab or self.current
        if tab is not self.current:
            return
        self.titlebar.spin.blockSignals(True)
        self.titlebar.spin.setValue(page + 1)
        self.titlebar.spin.blockSignals(False)

    def goto_page(self, n):
        if not self.ready:
            return
        n = max(1, min(int(n), self.doc.pageCount()))
        nav = self.view.pageNavigator()
        nav.jump(n - 1, QPointF(0, 0))
        self._page_changed(nav.currentPage())  # sinkronkan spinbox walau halaman sama
        if not self.titlebar.zoom.hasFocus():
            self.view.setFocus()

    def goto_dialog(self):
        if not self.ready:
            return
        n = self.doc.pageCount()
        cur = self.view.pageNavigator().currentPage() + 1
        page, ok = QInputDialog.getInt(self, "Go to Page", f"Page (1-{n}):", cur, 1, n)
        if ok:
            self.goto_page(page)

    def next_page(self):
        self.goto_page(self.view.pageNavigator().currentPage() + 2)

    def prev_page(self):
        self.goto_page(self.view.pageNavigator().currentPage())

    def nav_back(self):
        nav = self.view.pageNavigator()
        if nav.backAvailable():
            nav.back()

    def nav_forward(self):
        nav = self.view.pageNavigator()
        if nav.forwardAvailable():
            nav.forward()

    def scroll_page(self, direction):
        if self.presentation:
            self.next_page() if direction > 0 else self.prev_page()
            return
        sb = self.view.verticalScrollBar()
        single = self.view.pageMode() == QPdfView.PageMode.SinglePage
        step = max(int(sb.pageStep() * 0.9), 1)
        if direction > 0:
            if single and sb.value() >= sb.maximum():
                self.next_page()
            else:
                sb.setValue(sb.value() + step)
        else:
            if single and sb.value() <= sb.minimum():
                self.prev_page()
            else:
                sb.setValue(sb.value() - step)

    def set_page_mode(self, mode):
        cur = self.view.pageNavigator().currentPage()
        self.view.setPageMode(mode)
        QTimer.singleShot(0, lambda: self.goto_page(cur + 1))

    # ---- daftar isi ----
    def _bookmarks_changed(self, *_, tab=None):
        tab = tab or self.current
        tab.has_bookmarks = bool(tab.ready and tab.bookmarks is not None
                                 and tab.bookmarks.rowCount() > 0)
        if tab is not self.current:
            return
        self._has_bookmarks = tab.has_bookmarks
        if tab.has_bookmarks:
            self.toc.setModel(tab.bookmarks)
            self.sidebar.setCurrentWidget(self.toc)
            self.toc.expandToDepth(0)
        elif tab.ready and tab.doc is not None and tab.doc.pageCount() > 0:
            self._populate_page_list(tab)
            self.toc.setModel(tab.page_model)
            self.sidebar.setCurrentWidget(self.toc)
        else:
            self.sidebar.setCurrentWidget(self.no_bm)
        self._apply_sidebar()

    def _populate_page_list(self, tab=None):
        tab = tab or self.current
        tab.page_model.clear()
        for i in range(tab.doc.pageCount()):
            it = QStandardItem(f"Page {i + 1}")
            it.setData(i, Qt.ItemDataRole.UserRole)
            it.setEditable(False)
            tab.page_model.appendRow(it)

    def _toc_activated(self, idx):
        if self.toc.model() is self.page_model:
            page = idx.data(Qt.ItemDataRole.UserRole)
            if page is None:
                return
            self.view.pageNavigator().jump(int(page), QPointF(0, 0))
            return
        page = idx.data(QPdfBookmarkModel.Role.Page.value)
        if page is None:
            return
        loc = idx.data(QPdfBookmarkModel.Role.Location.value)
        if not (isinstance(loc, QPointF) and loc == loc
                and abs(loc.x()) < 1e6 and abs(loc.y()) < 1e6):
            loc = QPointF(0, 0)
        self.view.pageNavigator().jump(int(page), loc)

    def toggle_sidebar(self, *_):
        self._sidebar_pref = not self.sidebar.isVisible()
        self._sidebar_forced = True
        self.settings.setValue("sidebar", self._sidebar_pref)
        self._apply_sidebar()

    def _apply_sidebar(self):
        visible = (self._sidebar_pref and (self._has_bookmarks or self._sidebar_forced)
                   and not self.presentation)
        self.sidebar.setVisible(visible)
        self.act["sidebar"].setChecked(visible)
        self.titlebar.side_btn.setChecked(visible)

    # =====================================================================
    # cari teks
    # =====================================================================
    def show_find(self):
        if not self.ready:
            return
        self.findbar.show()
        self.find_edit.setFocus()
        self.find_edit.selectAll()

    def hide_find(self):
        if not self.findbar.isVisible() and not self.find_edit.text():
            return
        self.findbar.hide()
        self._find_timer.stop()
        self._settle_timer.stop()
        self.find_edit.blockSignals(True)
        self.find_edit.clear()
        self.find_edit.blockSignals(False)
        self.search.setSearchString("")
        self._find_idx = -1
        self.find_label.setText("")
        if self.ready:
            self.view.setFocus()

    def _run_search(self):
        self._find_idx = -1
        text = self.find_edit.text()
        self.search.setSearchString(text)
        self.find_label.setText("" if not text else "Searching...")
        if text:
            self._settle_timer.start()

    def _result_count(self):
        return self.search.rowCount(QModelIndex())

    def _search_changed(self, *_):
        text = self.find_edit.text()
        if not text:
            return
        n = self._result_count()
        if self._find_idx < 0:
            self._pick_first(final=False)
        elif n:
            self.find_label.setText(f"{self._find_idx + 1} / {n}")
        self._settle_timer.start()

    def _search_settled(self):
        if not self.find_edit.text():
            return
        if self._result_count() == 0:
            self.find_label.setText("No results")
        elif self._find_idx < 0:
            self._pick_first(final=True)

    def _pick_first(self, final):
        """Pilih hasil pertama pada/setelah halaman aktif (hasil mengalir bertahap)."""
        n = self._result_count()
        cur = self.view.pageNavigator().currentPage()
        for i in range(n):
            if self.search.resultAtIndex(i).page() >= cur:
                self._select_result(i)
                return
        if final and n:
            self._select_result(0)

    def _select_result(self, i):
        n = self._result_count()
        if n == 0:
            return
        i %= n
        self._find_idx = i
        self.view.setCurrentSearchResultIndex(i)
        r = self.search.resultAtIndex(i)
        loc = r.location()
        self.view.pageNavigator().jump(r.page(), QPointF(0, max(0.0, loc.y() - 120)))
        self.find_label.setText(f"{i + 1} / {n}")

    def find_step(self, step):
        if not self.ready:
            return
        if not self.findbar.isVisible():
            self.show_find()
            return
        n = self._result_count()
        if n == 0:
            return
        if self._find_idx < 0:
            self._select_result(0 if step > 0 else n - 1)
        else:
            self._select_result(self._find_idx + step)

    # =====================================================================
    # zoom
    # =====================================================================
    def effective_zoom(self):
        """Zoom nyata (QPdfView tidak melaporkannya di mode Fit)."""
        if self.view.zoomMode() == QPdfView.ZoomMode.Custom:
            return self.view.zoomFactor()
        screen = self.screen() or QGuiApplication.primaryScreen()
        res = (screen.logicalDotsPerInch() if screen else 96.0) / 72.0
        m = self.view.documentMargins()
        vp = self.view.viewport()
        aw = max(vp.width() - m.left() - m.right(), 50)
        z = aw / (self._max_w * res)
        if self.view.zoomMode() == QPdfView.ZoomMode.FitInView and self.ready:
            size = self.doc.pagePointSize(self.view.pageNavigator().currentPage())
            ah = max(vp.height() - m.top() - m.bottom(), 50)
            z = min(aw / (size.width() * res), ah / (size.height() * res))
        return z

    def set_zoom(self, z):
        z = max(ZOOM_MIN, min(float(z), ZOOM_MAX))
        self.view.setZoomMode(QPdfView.ZoomMode.Custom)
        self.view.setZoomFactor(z)
        self._sync_zoom_ui()

    def zoom_in(self):
        cur = self.effective_zoom()
        self.set_zoom(next((s for s in ZOOM_STEPS if s > cur * 1.01), ZOOM_MAX))

    def zoom_out(self):
        cur = self.effective_zoom()
        self.set_zoom(next((s for s in reversed(ZOOM_STEPS) if s < cur / 1.01),
                           ZOOM_MIN))

    def fit_width(self):
        self.view.setZoomMode(QPdfView.ZoomMode.FitToWidth)
        self._sync_zoom_ui()

    def fit_page(self):
        self.view.setZoomMode(QPdfView.ZoomMode.FitInView)
        self._sync_zoom_ui()

    def _sync_zoom_ui(self):
        zm = self.view.zoomMode()
        if zm == QPdfView.ZoomMode.FitToWidth:
            text = "Fit Width"
        elif zm == QPdfView.ZoomMode.FitInView:
            text = "Fit Page"
        else:
            text = f"{round(self.view.zoomFactor() * 100)}%"
        combo = self.titlebar.zoom
        combo.blockSignals(True)
        combo.setCurrentText(text)
        combo.blockSignals(False)

    def _apply_zoom_text(self, text):
        t = text.strip().lower()
        if t in ("fit page", "page", "fit"):
            self.fit_page()
        elif t in ("fit width", "width"):
            self.fit_width()
        elif t in ("actual size", "actual"):
            self.set_zoom(1.0)
        else:
            try:
                self.set_zoom(float(t.rstrip("%").strip()) / 100.0)
            except ValueError:
                self._sync_zoom_ui()
        self.view.setFocus()

    def zoom_combo_activated(self, index):
        self._apply_zoom_text(self.titlebar.zoom.itemText(index))

    def zoom_combo_typed(self):
        self._apply_zoom_text(self.titlebar.zoom.lineEdit().text())

    # =====================================================================
    # event: wheel / drag-pan / presentasi
    # =====================================================================
    def eventFilter(self, obj, ev):
        t = ev.type()
        if obj is self.view and t == QEvent.Type.KeyPress and self.presentation:
            key = ev.key()
            if key in (Qt.Key.Key_Down, Qt.Key.Key_PageDown, Qt.Key.Key_Return,
                       Qt.Key.Key_Enter):
                self.next_page()
                return True
            if key in (Qt.Key.Key_Up, Qt.Key.Key_PageUp, Qt.Key.Key_Backspace):
                self.prev_page()
                return True
            return False
        if obj is not self.view.viewport():
            return super().eventFilter(obj, ev)

        if t == QEvent.Type.Wheel:
            dy = ev.angleDelta().y()
            if self.presentation:
                if dy < 0:
                    self.next_page()
                elif dy > 0:
                    self.prev_page()
                return True
            if ev.modifiers() & Qt.KeyboardModifier.ControlModifier:
                if dy:
                    self.set_zoom(self.effective_zoom() * (1.1 if dy > 0 else 1 / 1.1))
                return True
            return False

        if t == QEvent.Type.MouseButtonPress:
            b = ev.button()
            if b == Qt.MouseButton.BackButton:
                self.nav_back()
                return True
            if b == Qt.MouseButton.ForwardButton:
                self.nav_forward()
                return True
            if b == Qt.MouseButton.LeftButton and not self.presentation:
                self._pan = ev.globalPosition().toPoint()
                self._panned = False
            return False

        if t == QEvent.Type.MouseMove:
            if self._pan is not None and ev.buttons() & Qt.MouseButton.LeftButton:
                p = ev.globalPosition().toPoint()
                d = p - self._pan
                if not self._panned and d.manhattanLength() < 5:
                    return False
                self._panned = True
                self._pan = p
                h, v = self.view.horizontalScrollBar(), self.view.verticalScrollBar()
                h.setValue(h.value() - d.x())
                v.setValue(v.value() - d.y())
                self.view.viewport().setCursor(Qt.CursorShape.ClosedHandCursor)
            return False

        if t == QEvent.Type.MouseButtonRelease:
            b = ev.button()
            if b == Qt.MouseButton.LeftButton:
                was_pan = self._panned
                self._pan, self._panned = None, False
                self.view.viewport().unsetCursor()
                if was_pan:
                    return True
                if self.presentation:
                    self.next_page()
                    return True
            elif b == Qt.MouseButton.RightButton and self.presentation:
                self.prev_page()
                return True
            return False

        return super().eventFilter(obj, ev)

    # =====================================================================
    # jendela: maximize / fullscreen / presentasi
    # =====================================================================
    def toggle_max(self):
        self.showNormal() if self.isMaximized() else self.showMaximized()
        self._sync_max_icon()

    def _sync_max_icon(self):
        btn = self.titlebar.max_btn
        btn.setText("❐" if self.isMaximized() else "☐")
        btn.setToolTip("Restore" if self.isMaximized() else "Maximize")

    def toggle_full(self):
        if self.presentation:
            return
        if self.isFullScreen():
            self.showMaximized() if self._was_max else self.showNormal()
        else:
            self._was_max = self.isMaximized()
            self.showFullScreen()

    def toggle_presentation(self):
        if self.presentation:
            self._leave_presentation()
        elif self.ready:
            self._enter_presentation()

    def _enter_presentation(self):
        self._pres_saved = {
            "mode": self.view.pageMode(), "zmode": self.view.zoomMode(),
            "zoom": self.view.zoomFactor(), "page": self.view.pageNavigator()
            .currentPage(), "max": self.isMaximized(), "full": self.isFullScreen(),
        }
        self.presentation = True
        self.view.setPageMode(QPdfView.PageMode.SinglePage)
        self.view.setZoomMode(QPdfView.ZoomMode.FitInView)
        self.view.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.view.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.view.setStyleSheet("QPdfView { background: #000; }")
        self.view.setCursor(Qt.CursorShape.ArrowCursor)
        self.findbar.hide()
        if not self.isFullScreen():
            self.showFullScreen()
        self._update_window_state()
        page = self._pres_saved["page"]
        QTimer.singleShot(150, lambda: self.goto_page(page + 1))

    def _leave_presentation(self):
        s = self._pres_saved or {}
        self.presentation = False
        self.view.setStyleSheet("")
        self.view.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOn)
        self.view.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.view.setPageMode(s.get("mode", QPdfView.PageMode.MultiPage))
        if s.get("zmode", QPdfView.ZoomMode.FitToWidth) == QPdfView.ZoomMode.Custom:
            self.set_zoom(s.get("zoom", 1.0))
        else:
            self.view.setZoomMode(s.get("zmode"))
        if not s.get("full"):
            self.showMaximized() if s.get("max") else self.showNormal()
        self._update_window_state()
        page = s.get("page", 0)
        QTimer.singleShot(150, lambda: self.goto_page(page + 1))
        self._pres_saved = None

    def _escape(self):
        if self.findbar.isVisible():
            self.hide_find()
        elif self.presentation:
            self._leave_presentation()
        elif self.isFullScreen():
            self.toggle_full()

    def changeEvent(self, e):
        if e.type() == QEvent.Type.WindowStateChange:
            self._update_window_state()
        super().changeEvent(e)

    def _update_window_state(self):
        windowed = not (self.isMaximized() or self.isFullScreen())
        m = EDGE if windowed else 0
        self.holder_layout.setContentsMargins(m, m, m, m)
        self.titlebar.max_btn.setText("☐" if windowed else "❐")
        self.titlebar.max_btn.setToolTip("Maximize" if windowed else "Restore")
        self.titlebar.setVisible(not self.isFullScreen() and not self.presentation)
        self._apply_sidebar()

    def _apply_round_mask(self, radius=10):
        self.root.clearMask()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._apply_round_mask()

    # ---------- resize dari tepi ----------
    def _edges_at(self, pos):
        if self.isMaximized() or self.isFullScreen():
            return Qt.Edge(0)
        e = Qt.Edge(0)
        if pos.x() <= EDGE:
            e |= Qt.Edge.LeftEdge
        if pos.x() >= self.width() - EDGE:
            e |= Qt.Edge.RightEdge
        if pos.y() <= EDGE:
            e |= Qt.Edge.TopEdge
        if pos.y() >= self.height() - EDGE:
            e |= Qt.Edge.BottomEdge
        return e

    def mouseMoveEvent(self, e):
        edges = self._edges_at(e.position().toPoint())
        E = Qt.Edge
        if edges in (E.LeftEdge | E.TopEdge, E.RightEdge | E.BottomEdge):
            self.setCursor(Qt.CursorShape.SizeFDiagCursor)
        elif edges in (E.RightEdge | E.TopEdge, E.LeftEdge | E.BottomEdge):
            self.setCursor(Qt.CursorShape.SizeBDiagCursor)
        elif edges & (E.LeftEdge | E.RightEdge):
            self.setCursor(Qt.CursorShape.SizeHorCursor)
        elif edges & (E.TopEdge | E.BottomEdge):
            self.setCursor(Qt.CursorShape.SizeVerCursor)
        else:
            self.unsetCursor()

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            edges = self._edges_at(e.position().toPoint())
            wh = self.windowHandle()
            if edges and wh is not None:
                wh.startSystemResize(edges)

    # ---------- drag & drop ----------
    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dropEvent(self, e):
        for url in e.mimeData().urls():
            if url.toLocalFile().lower().endswith(".pdf"):
                self.open_file(url.toLocalFile())
                break

    # ---------- tutup ----------
    def closeEvent(self, e):
        self._save_position()
        if not (self.isMaximized() or self.isFullScreen() or self.presentation):
            self.settings.setValue("size", self.size())
        self.settings.sync()
        srv = getattr(self, "_ipc_server", None)
        if srv is not None:
            srv.close()
            QLocalServer.removeServer(IPC_NAME)
        super().closeEvent(e)


def main():
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setOrganizationName("Merdekasoft")
    # Wayland app_id = nama file desktop (tanpa .desktop) -> cocokkan ikon
    app.setDesktopFileName("sunda-pdf")
    app.setWindowIcon(QIcon.fromTheme(
        "sunda-pdf",
        QIcon("/usr/share/icons/hicolor/256x256/apps/sunda-pdf.png")))

    paths = [p for p in sys.argv[1:] if p]
    # Coba teruskan ke instance yang sudah berjalan (buka sebagai tab).
    sock = QLocalSocket()
    sock.connectToServer(IPC_NAME)
    if sock.waitForConnected(300):
        for p in paths:
            sock.write((p + "\n").encode("utf-8"))
        sock.flush()
        sock.waitForBytesWritten(800)
        sock.disconnectFromServer()
        return 0

    # Instance utama: sediakan server untuk instance berikutnya.
    QLocalServer.removeServer(IPC_NAME)
    server = QLocalServer()
    server.listen(IPC_NAME)

    win = SundaPDF()
    win.show()

    def _deliver(socket):
        if socket.bytesAvailable() == 0:
            socket.waitForReadyRead(1000)
        data = bytes(socket.readAll()).decode("utf-8", "replace")
        for line in data.splitlines():
            line = line.strip()
            if line:
                win.open_file(line)
        socket.disconnectFromServer()

    def _on_new():
        s = server.nextPendingConnection()
        if s is not None:
            s.readyRead.connect(lambda s=s: _deliver(s))

    server.newConnection.connect(_on_new)
    win._ipc_server = server

    for p in paths:
        win.open_file(p)
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
