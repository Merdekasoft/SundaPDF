# Sunda PDF

Pembaca PDF ringan ala SumatraPDF, dibangun dengan **Python + PySide6 (Qt 6.6+ / QtPdf)**. Tanpa titlebar sistem, dengan dukungan Global Menu KDE Plasma.

![Sunda PDF Screenshot](screenshots/sundapdf.png)

## Fitur Utama

### Antarmuka
- **Frameless window** dengan custom titlebar (drag to move, resize edge 5px, rounded corners)
- **Menu bar lengkap** (File / Edit / View / Go / Help) diekspor ke **Global Menu** KDE Plasma via `dbusmenu`. Fallback otomatis ke titlebar jika global menu tidak tersedia.
- **Sidebar** daftar isi (bookmark/outline) dengan `QPdfBookmarkModel`
- **Find bar** (Ctrl+F) dengan `QPdfSearchModel` — highlight semua kemunculan, navigasi next/prev
- **Mode tampilan**: halaman tunggal / berkelanjutan (continuous)
- **Zoom 10%–800%** dengan preset (25, 50, 75, 100, 125, 150, 200, 300, 400, 800%), fit-to-width/page
- **Mode presentasi** (F5) & **Fullscreen** (F11)
- **Drag & drop** file PDF ke jendela
- **Recent files** (maks 10) dengan posisi halaman & zoom diingat per file

### Navigasi & History
- Back/Forward history (Alt+Left/Right)
- Go to page (Ctrl+G)
- Keyboard shortcuts lengkap

### File Operations
- Print (via `QPrintDialog`)
- Save As
- Properties (metadata PDF)
- Single instance: membuka file kedua memfokuskan window existing

### Shortcuts
| Shortcut | Aksi |
|---|---|
| `Ctrl+O` | Buka file |
| `Ctrl+F` | Find bar |
| `Ctrl+G` | Go to page |
| `Ctrl+P` | Print |
| `Ctrl+S` | Save As |
| `Ctrl++` / `Ctrl+-` | Zoom in/out |
| `Ctrl+0` | Fit page |
| `F5` | Presentasi |
| `F11` | Fullscreen |
| `Alt+Left/Right` | Back/Forward |
| `Space` / `Shift+Space` | Scroll down/up |
| `PgDn` / `PgUp` | Next/Prev page |

## Prasyarat

```bash
# Ubuntu 22.04+, Debian 12+, Fedora 38+
pip install PySide6

# System dependencies (untuk QtPdf):
# Ubuntu/Debian: libqt6pdfwidgets6 libqt6pdf6
# Arch: qt6-pdf
# Fedora: qt6-qtpdf
```

Butuh **Qt 6.6+** dengan modul `QtPdf` dan `QtPdfWidgets`.

## Build & Jalankan

```bash
# Jalankan langsung
python3 sunda_pdf.py [file.pdf]

# Atau buat executable (PyInstaller)
pip install pyinstaller
pyinstaller --onefile --windowed --name sunda-pdf \
  --add-data "pdf_logo_transparent.svg:." \
  --icon=pdf_logo_transparent.svg \
  sunda_pdf.py
```

### Debian Package (optional)

```bash
# Butuh: dh-python, pybuild
dpkg-buildpackage -us -uc
```

## Variabel Lingkungan

| Variabel | Nilai | Deskripsi |
|---|---|---|
| `SUNDA_GLOBAL_MENU` | `0` | Paksa menu di dalam titlebar |
| `SUNDA_GLOBAL_MENU` | `1` | Paksa ekspor ke Global Menu Plasma |

Default: auto-detect (Plasma → global menu, lainnya → titlebar).

## Global Menu di KDE Plasma

1. Install paket: `plasma-integration` + `libdbusmenu-qt5` (atau qt6 equivalent)
2. Tambah widget **"Global Menu"** ke panel
3. Sunda PDF akan otomatis mengekspor menu bar ke panel

## Struktur Source

```
├── sunda_pdf.py          # Main application (single file ~1900 lines)
├── pdf_logo_transparent.svg  # Application icon
├── screenshots/              # Screenshots for README
└── .gitignore
```

Kode utama dalam satu file `sunda_pdf.py` mencakup:
- `PdfWindow` — main window, frameless, custom titlebar
- `PdfTab` — tab per PDF dengan QPdfView, sidebar bookmark, find bar
- `RecentManager` — kelola recent files + restore state
- `GlobalMenuExporter` — ekspor QMenuBar ke DBusMenu (Plasma)
- `SingleInstance` — QLocalServer untuk single-instance behavior
- Stylesheet dinamis mengikuti palet sistem (light/dark auto)

## Dependensi

- Python 3.8+
- PySide6 ≥ 6.6 (QtCore, QtGui, QtWidgets, QtPdf, QtPdfWidgets, QtDBus, QtPrintSupport, QtNetwork)
- Qt 6.6+ dengan QtPdf module

## Lisensi

GPL-3.0-or-later
