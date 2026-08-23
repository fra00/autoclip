import os
import sys
import re
import json
import time
import shutil
import tempfile
import subprocess
from pathlib import Path
from datetime import datetime

from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QTabWidget, QGroupBox, QLabel, QLineEdit, QPushButton,
    QCheckBox, QRadioButton, QComboBox, QSpinBox, QSlider,
    QListWidget, QListWidgetItem, QPlainTextEdit, QFileDialog,
    QMessageBox, QSplitter, QFrame, QSizePolicy, QButtonGroup,
    QToolBar, QTextBrowser, QToolButton, QMenu, QProgressBar,
    QScrollArea,
)
from PyQt6.QtCore import (
    Qt, QProcess, QTimer, QUrl, QProcessEnvironment,
    QThread, QMutex, QMutexLocker, QWaitCondition, pyqtSignal,
)
from PyQt6.QtGui import QFont, QIcon, QAction, QKeySequence, QColor

from autoclip.utils.ffmpeg import FFMPEG, FFPROBE
from autoclip.assemble.blur import probe_blur_tool, default_blur_tool_dir

sys.path.insert(0, str(Path(__file__).parent.parent))

OUTPUT_DIR = Path(__file__).parent.parent / "output"
OUTPUT_DIR.mkdir(exist_ok=True)
EXPORTED_DIR = Path(__file__).parent.parent / "exported"
EXPORTED_DIR.mkdir(exist_ok=True)
SETTINGS_FILE = Path(__file__).parent.parent / ".autoclip_state.json"

VIDEO_EXTENSIONS = {".mp4", ".mov", ".avi", ".mkv", ".mts", ".m2ts", ".mpg", ".mpeg"}
AUDIO_EXTENSIONS = {".mp3", ".wav", ".flac", ".aac", ".ogg", ".m4a", ".wma"}
LOG_TAIL = 200

STYLE = """
QMainWindow { background: #1e1e2e; }
QWidget { color: #cdd6f4; font-size: 13px; }
QGroupBox {
    font-weight: bold; border: 1px solid #45475a; border-radius: 8px;
    margin-top: 12px; padding: 16px 12px 12px;
    background: #181825;
}
QGroupBox::title { subcontrol-origin: margin; left: 12px; padding: 0 6px; }
QLineEdit, QSpinBox, QComboBox, QPlainTextEdit, QListWidget {
    background: #11111b; border: 1px solid #45475a; border-radius: 4px;
    padding: 4px 8px; color: #cdd6f4; alternate-background-color: #181825;
}
QComboBox::drop-down {
    border: none; width: 26px;
}
QComboBox::down-arrow {
    width: 14px; height: 14px;
}
QComboBox QAbstractItemView {
    background: #11111b; color: #cdd6f4;
    border: 1px solid #45475a; outline: none;
    selection-background-color: #313244; selection-color: #89b4fa;
}
QPushButton {
    background: #45475a; border: none; border-radius: 6px;
    padding: 8px 20px; font-weight: bold; color: #cdd6f4;
}
QPushButton:hover { background: #585b70; }
QPushButton:pressed { background: #6c7086; }
QPushButton#primary {
    background: #89b4fa; color: #1e1e2e;
}
QPushButton#primary:hover { background: #b4d0fb; }
QPushButton#stop {
    background: #f38ba8; color: #1e1e2e;
}
QPushButton#stop:hover { background: #f6a9bc; }
QPushButton#info {
    background: transparent; border: 1px solid #6c7086;
    border-radius: 12px; padding: 2px 8px; font-size: 16px;
}
QCheckBox { spacing: 8px; color: #cdd6f4; }
QCheckBox::indicator {
    width: 16px; height: 16px; border-radius: 3px;
    border: 2px solid #89b4fa; background: #11111b;
}
QCheckBox::indicator:checked { background: #89b4fa; }
QCheckBox::indicator:hover { border-color: #b4d0fb; }
QSlider::groove:horizontal {
    height: 6px; background: #313244; border-radius: 3px;
}
QSlider::handle:horizontal {
    background: #89b4fa; width: 16px; height: 16px; margin: -5px 0;
    border-radius: 8px;
}
QTabWidget::pane { border: 1px solid #45475a; background: #1e1e2e; }
QTabBar::tab {
    background: #181825; padding: 8px 20px; border: 1px solid #45475a;
    border-bottom: none; border-top-left-radius: 6px; border-top-right-radius: 6px;
}
QTabBar::tab:selected { background: #313244; color: #89b4fa; }
QToolBar { background: #181825; border: 1px solid #45475a; border-radius: 6px; spacing: 6px; padding: 4px; }
QToolBar QToolButton {
    background: #45475a; border: none; border-radius: 6px;
    padding: 6px 16px; font-weight: bold; color: #cdd6f4;
}
QToolBar QToolButton:hover { background: #585b70; }
QMenu {
    background: #11111b; color: #cdd6f4;
    border: 1px solid #45475a; padding: 4px;
}
QMenu::item { padding: 6px 24px; border-radius: 4px; }
QMenu::item:selected { background: #313244; color: #89b4fa; }
QMenu::item:disabled { color: #6c7086; }
QProgressBar {
    background: #11111b; border: 1px solid #45475a; border-radius: 4px;
    text-align: center; color: #cdd6f4;
}
QProgressBar::chunk { background: #89b4fa; border-radius: 3px; }
"""


def _md_escape(text: str) -> str:
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _arrow_png_path() -> str:
    p = Path(tempfile.gettempdir()) / "autoclip_down_arrow.png"
    if p.exists():
        return str(p)
    from PyQt6.QtCore import QPointF
    from PyQt6.QtGui import QColor, QPainter, QPixmap, QPolygonF
    pix = QPixmap(14, 14)
    pix.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pix)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setBrush(QColor("#cdd6f4"))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.drawPolygon(QPolygonF([QPointF(1.5, 3.5), QPointF(12.5, 3.5), QPointF(7.0, 11.5)]))
    painter.end()
    pix.save(str(p))
    return str(p)


def _md_inline(text: str) -> str:
    text = _md_escape(text)
    text = re.sub(r"`([^`]+)`", r"<code style='background:#11111b;padding:1px 5px;border-radius:3px;'>\1</code>", text)
    text = re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", text)
    text = re.sub(
        r"\[([^\]]+)\]\((https?://[^)]+)\)",
        r'<a href="\2" style="color:#89b4fa;text-decoration:none;">\1</a>',
        text,
    )
    return text


def markdown_to_html(md: str) -> str:
    lines = md.splitlines()
    html = ["<html><body style='font-family:Segoe UI, sans-serif; font-size:14px; color:#cdd6f4;'>"]
    i, n = 0, len(lines)
    while i < n:
        line = lines[i]
        stripped = line.strip()
        if stripped.startswith("```"):
            code = []
            i += 1
            while i < n and not lines[i].strip().startswith("```"):
                code.append(lines[i])
                i += 1
            i += 1
            html.append(
                "<pre style='background:#11111b;padding:10px;border-radius:6px;"
                "border:1px solid #45475a;overflow-x:auto;'>"
                "<code>" + _md_escape("\n".join(code)) + "</code></pre>"
            )
            continue
        if stripped.startswith("|"):
            table = []
            while i < n and lines[i].strip().startswith("|"):
                table.append(lines[i])
                i += 1
            rows = []
            for r in table:
                rows.append([c.strip() for c in r.strip().strip("|").split("|")])
            if len(rows) >= 2 and all(re.fullmatch(r":?-+:?", c) for c in rows[1]):
                header, body = rows[0], rows[2:]
                html.append("<table style='border-collapse:collapse;margin:8px 0;'>")
                html.append("<tr>" + "".join(
                    f"<th style='border:1px solid #45475a;padding:5px 10px;background:#181825;'>{_md_inline(c)}</th>"
                    for c in header) + "</tr>")
                for row in body:
                    html.append("<tr>" + "".join(
                        f"<td style='border:1px solid #45475a;padding:5px 10px;'>{_md_inline(c)}</td>"
                        for c in row) + "</tr>")
                html.append("</table>")
            else:
                for row in rows:
                    html.append("<p>" + " | ".join(_md_inline(c) for c in row) + "</p>")
            continue
        if stripped.startswith("####"):
            html.append(f"<h4 style='color:#89b4fa;margin:16px 0 6px;'>{_md_inline(stripped[5:])}</h4>")
        elif stripped.startswith("###"):
            html.append(f"<h3 style='color:#89b4fa;margin:18px 0 8px;'>{_md_inline(stripped[4:])}</h3>")
        elif stripped.startswith("##"):
            html.append(f"<h2 style='color:#89b4fa;margin:22px 0 8px;border-bottom:1px solid #45475a;padding-bottom:4px;'>{_md_inline(stripped[3:])}</h2>")
        elif stripped.startswith("# "):
            html.append(f"<h1 style='color:#89b4fa;margin:24px 0 10px;'>{_md_inline(stripped[2:])}</h1>")
        elif stripped == "---":
            html.append("<hr style='border:none;border-top:1px solid #45475a;margin:14px 0;'>")
        elif re.match(r"^\d+\.\s", stripped):
            items = []
            while i < n and re.match(r"^\s*\d+\.\s", lines[i]):
                items.append("<li>" + _md_inline(lines[i].strip()) + "</li>")
                i += 1
            html.append("<ol style='margin:6px 0;'>" + "".join(items) + "</ol>")
            continue
        elif re.match(r"^-\s", stripped):
            items = []
            while i < n and re.match(r"^\s*-\s", lines[i]):
                items.append("<li>" + _md_inline(lines[i].strip()) + "</li>")
                i += 1
            html.append("<ul style='margin:6px 0;'>" + "".join(items) + "</ul>")
            continue
        elif stripped:
            html.append(f"<p>{_md_inline(stripped)}</p>")
        i += 1
    html.append("</body></html>")
    return "".join(html)


def load_state() -> dict:
    try:
        if SETTINGS_FILE.exists():
            return json.loads(SETTINGS_FILE.read_text())
    except Exception:
        pass
    return {}


def save_state(**kwargs):
    try:
        data = load_state()
        data.update(kwargs)
        SETTINGS_FILE.write_text(json.dumps(data, indent=2))
    except Exception:
        pass


def music_volume_percent_from_state() -> int:
    raw = load_state().get("music_volume", 30)
    try:
        n = float(raw)
    except (TypeError, ValueError):
        return 30
    if 0 <= n <= 1:
        n = n * 100
    return max(0, min(100, int(round(n))))


def add_music_volume_row(parent_layout) -> tuple[QSlider, QLabel]:
    row = QHBoxLayout()
    vol_label = QLabel("Volume:")
    vol_label.setToolTip(
        "Volume della musica di sottofondo nel video generato. "
        "L'audio originale dei clip è sempre muto. Default 30%."
    )
    row.addWidget(vol_label)
    slider = QSlider(Qt.Orientation.Horizontal)
    slider.setRange(0, 100)
    slider.setValue(music_volume_percent_from_state())
    slider.setToolTip(vol_label.toolTip())
    label = QLabel(f"{slider.value()}%")
    label.setMinimumWidth(40)
    slider.valueChanged.connect(lambda v: (
        label.setText(f"{v}%"),
        save_state(music_volume=v),
    ))
    row.addWidget(slider, 1)
    row.addWidget(label)
    parent_layout.addLayout(row)
    return slider, label


class BlurSettingsGroup(QGroupBox):
    """Shared UI: checkbox + folder picker for bike-plate-blur."""

    def __init__(self, parent=None):
        super().__init__("Oscura targhe", parent)
        layout = QVBoxLayout()
        layout.setContentsMargins(0, 8, 0, 0)
        layout.setSpacing(6)

        row_en = QHBoxLayout()
        self.enabled_check = QCheckBox("Oscura le targhe nel montaggio")
        self.info_btn = QPushButton("ℹ️")
        self.info_btn.setObjectName("info")
        self.info_btn.setFixedSize(28, 28)
        row_en.addWidget(self.enabled_check)
        row_en.addWidget(self.info_btn)
        row_en.addStretch()
        layout.addLayout(row_en)

        row = QHBoxLayout()
        self.dir_input = QLineEdit(placeholderText="Cartella di bike-plate-blur")
        self.browse_btn = QPushButton("Sfoglia")
        row.addWidget(self.dir_input)
        row.addWidget(self.browse_btn)
        layout.addLayout(row)

        self.status = QLabel("Disattivato")
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        self.setLayout(layout)

        self.enabled_check.toggled.connect(self._on_change)
        self.dir_input.editingFinished.connect(self._on_change)
        self.browse_btn.clicked.connect(self._browse)
        self.info_btn.clicked.connect(self._show_info)

    def _browse(self):
        folder = QFileDialog.getExistingDirectory(
            self, "Seleziona cartella bike-plate-blur"
        )
        if folder:
            self.dir_input.setText(folder)
            self._on_change()

    def _show_info(self):
        QMessageBox.information(
            self,
            "Oscura targhe",
            "Usa il progetto bike-plate-blur (repo separato) per oscurare le targhe "
            "dopo i tagli e prima dei fade.\n\n"
            "Scegli la cartella che contiene blur_plates.py, config.toml e il venv.\n\n"
            "Esempio: C:\\OpenCode\\bike-plate-blur",
        )

    def _on_change(self):
        self._refresh_status()
        save_state(
            blur_enabled=self.enabled_check.isChecked(),
            blur_tool_dir=self.dir_input.text().strip(),
        )

    def _refresh_status(self):
        folder = self.dir_input.text().strip()
        ok, msg = probe_blur_tool(folder) if folder else (False, "")
        if not self.enabled_check.isChecked():
            if ok:
                self.status.setText("Cartella ok — spunta la casella per attivare")
            elif folder:
                self.status.setText(msg)
            else:
                self.status.setText("Disattivato — seleziona la cartella di bike-plate-blur")
            return
        self.status.setText(msg or "Seleziona la cartella di bike-plate-blur")

    def restore(self):
        state = load_state()
        folder = (state.get("blur_tool_dir") or "").strip() or default_blur_tool_dir()
        self.dir_input.blockSignals(True)
        self.dir_input.setText(folder)
        self.dir_input.blockSignals(False)
        self.enabled_check.blockSignals(True)
        self.enabled_check.setChecked(bool(state.get("blur_enabled", False)))
        self.enabled_check.blockSignals(False)
        self._refresh_status()
        if folder and not (state.get("blur_tool_dir") or "").strip():
            save_state(blur_tool_dir=folder)

    def is_enabled(self) -> bool:
        return self.enabled_check.isChecked()

    def tool_dir(self) -> str:
        return self.dir_input.text().strip()

    def validate_for_run(self) -> None:
        if not self.is_enabled():
            return
        ok, msg = probe_blur_tool(self.tool_dir())
        if not ok:
            raise ValueError(f"Oscura targhe: {msg}")

    def cli_flags(self) -> list[str]:
        if self.is_enabled():
            return ["--blur", "--blur-dir", self.tool_dir()]
        return ["--no-blur"]


def _wrap_left_panel(left: QWidget) -> QScrollArea:
    scroll = QScrollArea()
    scroll.setWidgetResizable(True)
    scroll.setFrameShape(QFrame.Shape.NoFrame)
    scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    scroll.setWidget(left)
    scroll.setFixedWidth(438)
    return scroll


def get_video_files(folder: str) -> list[str]:
    if not folder or not os.path.isdir(folder):
        return []
    return sorted(
        str(f) for f in Path(folder).iterdir()
        if f.suffix.lower() in VIDEO_EXTENSIONS and f.is_file()
    )


def get_duration(filepath: str) -> float:
    try:
        r = subprocess.run(
            [FFPROBE, "-v", "quiet",
             "-show_entries", "format=duration",
             "-of", "csv=p=0", filepath],
            capture_output=True, text=True, timeout=30,
        )
        return float(r.stdout.strip())
    except Exception:
        return 0.0


def get_audio_files(folder: str) -> list[str]:
    if not folder or not os.path.isdir(folder):
        return []
    return sorted(
        str(f) for f in Path(folder).iterdir()
        if f.suffix.lower() in AUDIO_EXTENSIONS and f.is_file()
    )


def get_subfolders(root: str) -> list[str]:
    if not root or not os.path.isdir(root):
        return []
    result = []
    for entry in sorted(os.scandir(root), key=lambda e: e.name):
        if entry.is_dir():
            videos = [f for f in os.listdir(entry.path)
                      if f.lower().endswith(tuple(VIDEO_EXTENSIONS))]
            if videos:
                result.append(entry.path)
    return result


def format_elapsed(seconds: float) -> str:
    m, s = divmod(int(seconds), 60)
    return f"{m}m {s:02d}s"


class RunningState:
    FILE = SETTINGS_FILE

    @classmethod
    def save(cls, pid: int, output_path: str, start_time: float, cmd: list[str]):
        try:
            data = load_state()
            data["running"] = {
                "pid": pid,
                "output_path": output_path,
                "log_path": output_path + ".progress.log",
                "start_time": start_time,
                "cmd": " ".join(cmd),
            }
            SETTINGS_FILE.write_text(json.dumps(data, indent=2))
        except Exception:
            pass

    @classmethod
    def load(cls) -> dict | None:
        try:
            data = load_state()
            return data.get("running")
        except Exception:
            return None

    @classmethod
    def clear(cls):
        try:
            data = load_state()
            data.pop("running", None)
            SETTINGS_FILE.write_text(json.dumps(data, indent=2))
        except Exception:
            pass

    @classmethod
    def is_alive(cls, pid: int) -> bool:
        try:
            proc = subprocess.run(
                ["tasklist", "/FI", f"PID eq {pid}"],
                capture_output=True, text=True, timeout=5
            )
            return str(pid) in proc.stdout
        except Exception:
            return False


class LogWidget(QPlainTextEdit):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setReadOnly(True)
        self.setFont(QFont("Consolas", 10))
        self.setMaximumBlockCount(2000)
        self.setPlaceholderText("Log in attesa...")

    def append_line(self, text: str):
        self.appendPlainText(text)
        self.verticalScrollBar().setValue(self.verticalScrollBar().maximum())
        QApplication.processEvents()

    def append_log(self, text: str):
        for line in text.splitlines():
            self.append_line(line)

    def load_tail(self, log_path: str):
        try:
            if os.path.exists(log_path):
                lines = Path(log_path).read_text(encoding="utf-8", errors="replace").splitlines()
                start = max(0, len(lines) - LOG_TAIL)
                for line in lines[start:]:
                    self.append_line(line)
        except Exception:
            pass


class SingleTab(QWidget):
    def __init__(self, main_win):
        super().__init__()
        self.main = main_win
        self.process = None
        self.process_start = 0.0
        self.was_killed = False
        self.timer = QTimer()
        self.timer.timeout.connect(self._update_timer)
        self._folder_total_gb = 0.0
        self._folder_total_min = 0.0
        self._setup_ui()
        self._connect_signals()
        self._restore_state()

    def _setup_ui(self):
        layout = QHBoxLayout(self)

        left = QWidget()
        left.setMinimumWidth(400)
        left_layout = QVBoxLayout(left)
        left_layout.setSpacing(8)

        grp_input = QGroupBox("Input")
        gi_w = QWidget()
        gi = QVBoxLayout(gi_w)
        gi.setContentsMargins(0, 0, 0, 0)
        row = QHBoxLayout()
        self.folder_input = QLineEdit(placeholderText="es. C:\\ClipTest\\...")
        self.browse_btn = QPushButton("Sfoglia")
        row.addWidget(self.folder_input)
        row.addWidget(self.browse_btn)
        gi.addLayout(row)
        self.file_list = QListWidget()
        self.file_list.setMaximumHeight(160)
        self.file_list.setSelectionMode(QListWidget.SelectionMode.ExtendedSelection)
        gi.addWidget(self.file_list)
        sel_row = QHBoxLayout()
        self.sel_all_btn = QPushButton("Seleziona tutti")
        self.sel_none_btn = QPushButton("Deseleziona tutti")
        sel_row.addWidget(self.sel_all_btn)
        sel_row.addWidget(self.sel_none_btn)
        gi.addLayout(sel_row)
        self.folder_info = QLabel("Nessuna cartella selezionata")
        gi.addWidget(self.folder_info)
        grp_input.setLayout(gi)
        left_layout.addWidget(grp_input)

        grp_settings = QGroupBox("Impostazioni")
        gs_w = QWidget()
        gs = QVBoxLayout(gs_w)
        gs.setContentsMargins(0, 0, 0, 0)

        dur_row = QHBoxLayout()
        dur_row.addWidget(QLabel("Durata:"))
        self.duration_spin = QSpinBox()
        self.duration_spin.setRange(10, 1800)
        self.duration_spin.setValue(60)
        self.duration_spin.setSuffix("s")
        self.duration_spin.setSingleStep(10)
        dur_row.addWidget(self.duration_spin)
        gs.addLayout(dur_row)

        res_row = QHBoxLayout()
        res_row.addWidget(QLabel("Risoluzione:"))
        self.resolution = QComboBox()
        self.resolution.addItems(["1920x1080", "2560x1440", "3840x2160", "1280x720", "originale"])
        res_row.addWidget(self.resolution)
        gs.addLayout(res_row)

        self.trans_group = QButtonGroup(self)
        trans_row = QHBoxLayout()
        trans_row.addWidget(QLabel("Transizione:"))
        self.trans_cut = QRadioButton("Cut")
        self.trans_group.addButton(self.trans_cut)
        self.trans_cut.setChecked(True)
        self.trans_xfade = QRadioButton("Crossfade")
        self.trans_group.addButton(self.trans_xfade)
        trans_row.addWidget(self.trans_cut)
        trans_row.addWidget(self.trans_xfade)
        gs.addLayout(trans_row)

        sort_row = QHBoxLayout()
        sort_row.addWidget(QLabel("Ordine:"))
        self.sort_order = QComboBox()
        self.sort_order.addItems(["Nome file", "Data file", "Punteggio"])
        sort_row.addWidget(self.sort_order)
        gs.addLayout(sort_row)

        workers_row = QHBoxLayout()
        workers_row.addWidget(QLabel("Worker:"))
        self.workers = QSpinBox()
        self.workers.setRange(0, 8)
        self.workers.setValue(0)
        self.workers.setSpecialValueText("Auto")
        workers_row.addWidget(self.workers)
        gs.addLayout(workers_row)

        gpu_row = QHBoxLayout()
        self.gpu_check = QCheckBox("Accelerazione GPU (NVENC)")
        self.gpu_info_btn = QPushButton("ℹ️")
        self.gpu_info_btn.setObjectName("info")
        self.gpu_info_btn.setFixedSize(28, 28)
        gpu_row.addWidget(self.gpu_check)
        gpu_row.addWidget(self.gpu_info_btn)
        gpu_row.addStretch()
        gs.addLayout(gpu_row)

        traffic_row = QHBoxLayout()
        self.traffic_hint_check = QCheckBox("Favorisci pezzi con altre moto")
        self.traffic_hint_info_btn = QPushButton("ℹ️")
        self.traffic_hint_info_btn.setObjectName("info")
        self.traffic_hint_info_btn.setFixedSize(28, 28)
        traffic_row.addWidget(self.traffic_hint_check)
        traffic_row.addWidget(self.traffic_hint_info_btn)
        traffic_row.addStretch()
        gs.addLayout(traffic_row)
        grp_settings.setLayout(gs)
        left_layout.addWidget(grp_settings)

        grp_music = QGroupBox("Musica (opzionale)")
        gm_w = QWidget()
        gm = QVBoxLayout(gm_w)
        gm.setContentsMargins(0, 0, 0, 0)
        music_row = QHBoxLayout()
        self.music_folder_input = QLineEdit(placeholderText="es. C:\\musica")
        self.music_browse = QPushButton("Sfoglia")
        music_row.addWidget(self.music_folder_input)
        music_row.addWidget(self.music_browse)
        gm.addLayout(music_row)
        self.music_file = QComboBox()
        gm.addWidget(self.music_file)
        self.music_status = QLabel("Nessun file audio")
        gm.addWidget(self.music_status)
        self.music_volume_slider, self.music_volume_label = add_music_volume_row(gm)
        grp_music.setLayout(gm)
        left_layout.addWidget(grp_music)

        self.blur_group = BlurSettingsGroup()
        left_layout.addWidget(self.blur_group)

        self.output_name = QLineEdit(placeholderText="montaggio.mp4 (default: auto)")
        left_layout.addWidget(QLabel("Nome output:"))
        left_layout.addWidget(self.output_name)

        btn_row = QHBoxLayout()
        self.run_btn = QPushButton("Genera montaggio")
        self.run_btn.setObjectName("primary")
        self.stop_btn = QPushButton("Ferma")
        self.stop_btn.setObjectName("stop")
        self.stop_btn.setEnabled(False)
        btn_row.addWidget(self.run_btn)
        btn_row.addWidget(self.stop_btn)
        left_layout.addLayout(btn_row)
        left_layout.addStretch()

        right = QWidget()
        right_layout = QVBoxLayout(right)
        self.log = LogWidget()
        right_layout.addWidget(QLabel("Log:"))
        right_layout.addWidget(self.log)

        layout.addWidget(_wrap_left_panel(left))
        layout.addWidget(right, 1)

    def _connect_signals(self):
        self.browse_btn.clicked.connect(self._browse_folder)
        self.folder_input.editingFinished.connect(self._on_folder_change)
        self.music_browse.clicked.connect(self._browse_music)
        self.music_folder_input.editingFinished.connect(self._on_music_change)
        self.gpu_info_btn.clicked.connect(self._show_gpu_info)
        self.traffic_hint_info_btn.clicked.connect(self._show_traffic_hint_info)
        self.traffic_hint_check.toggled.connect(
            lambda v: save_state(traffic_hint=v)
        )
        self.run_btn.clicked.connect(self._start)
        self.stop_btn.clicked.connect(self._stop)
        self.sel_all_btn.clicked.connect(self._select_all)
        self.sel_none_btn.clicked.connect(self._select_none)
        self.file_list.itemSelectionChanged.connect(self._update_selection_info)

    def _restore_state(self):
        state = load_state()
        folder = state.get("input_folder", "")
        if folder:
            self.folder_input.setText(folder)
            self._on_folder_change()
        music = state.get("music_folder", "")
        if music:
            self.music_folder_input.setText(music)
            self._on_music_change()
        self.blur_group.restore()
        self.traffic_hint_check.setChecked(bool(state.get("traffic_hint", False)))
        pct = music_volume_percent_from_state()
        self.music_volume_slider.blockSignals(True)
        self.music_volume_slider.setValue(pct)
        self.music_volume_slider.blockSignals(False)
        self.music_volume_label.setText(f"{pct}%")

    def _select_all(self):
        self.file_list.selectAll()

    def _select_none(self):
        self.file_list.clearSelection()

    def _browse_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "Seleziona cartella clip")
        if folder:
            self.folder_input.setText(folder)
            self._on_folder_change()

    def _on_folder_change(self):
        folder = self.folder_input.text()
        files = get_video_files(folder)
        self.file_list.clear()
        if not files:
            self.folder_info.setText("Cartella vuota o non valida")
            return
        total_gb = sum(os.path.getsize(f) for f in files) / (1024**3)
        total_sec = 0.0
        for f in files:
            name = Path(f).name
            size_mb = os.path.getsize(f) / (1024*1024)
            dur = get_duration(f)
            total_sec += dur
            mins, secs = divmod(int(dur), 60)
            item = QListWidgetItem(f"{name}  ({size_mb:.0f}MB, {mins:02d}:{secs:02d})")
            item.setData(Qt.ItemDataRole.UserRole, f)
            item.setData(Qt.ItemDataRole.UserRole + 1, dur)
            self.file_list.addItem(item)
        total_min = total_sec / 60
        self._folder_total_gb = total_gb
        self._folder_total_min = total_min
        self.folder_info.setText(
            f"{len(files)} video, {total_gb:.1f} GB, {total_min:.1f} min totali"
            " — seleziona quelli da elaborare (Ctrl+click)"
        )
        save_state(input_folder=folder)

    def _update_selection_info(self):
        selected = [item.data(Qt.ItemDataRole.UserRole + 1)
                     for item in self.file_list.selectedItems()]
        if not selected:
            self.folder_info.setText(
                f"{self.file_list.count()} video, {self._folder_total_gb:.1f} GB, {self._folder_total_min:.1f} min totali"
                " — seleziona quelli da elaborare (Ctrl+click)"
            )
        else:
            n = len(selected)
            tot_sec = sum(selected)
            mins, secs = divmod(int(tot_sec), 60)
            self.folder_info.setText(
                f"{n} selezionati, durata {mins:02d}:{secs:02d}"
                " — Ctrl+click per selezionare altri"
            )

    def _browse_music(self):
        folder = QFileDialog.getExistingDirectory(self, "Seleziona cartella musica")
        if folder:
            self.music_folder_input.setText(folder)
            self._on_music_change()

    def _on_music_change(self):
        folder = self.music_folder_input.text()
        files = get_audio_files(folder)
        self.music_file.clear()
        if not files:
            self.music_status.setText("Nessun file audio trovato")
            return
        for f in files:
            self.music_file.addItem(Path(f).name, f)
        self.music_status.setText(f"{len(files)} file audio")
        save_state(music_folder=folder)

    def _show_gpu_info(self):
        QMessageBox.information(
            self, "Requisiti GPU NVENC",
            "Driver NVIDIA ≥ 610.00\n"
            "Scheda NVIDIA con NVENC (GTX 900+)\n"
            "Usa CPU se il driver non è aggiornabile"
        )

    def _show_traffic_hint_info(self):
        QMessageBox.information(
            self, "Pezzi con altre moto",
            "Bonus empirico, non un detector YOLO.\n\n"
            "Preferisce scene dove qualcosa si muove diverso dalla camera "
            "e ci sono colori non-paesaggio sulla strada (giubbotti, carene).\n\n"
            "Spento di default: lo scoring resta nitidezza/colore/movimento."
        )

    def _build_cmd(self) -> tuple[list[str], str]:
        folder = self.folder_input.text()
        if not folder or not os.path.isdir(folder):
            raise ValueError("Seleziona una cartella valida")

        selected = [item.data(Qt.ItemDataRole.UserRole)
                     for item in self.file_list.selectedItems()]

        if selected:
            input_args = []
            for f in selected:
                input_args.extend(["-i", f])
            label = f"{len(selected)} file selezionati"
        else:
            input_args = ["-i", folder]
            label = "tutti i file"

        name = self.output_name.text().strip()
        if not name:
            name = f"montage_{datetime.now().strftime('%Y%m%d_%H%M%S')}.mp4"
        output_path = str(OUTPUT_DIR / name)

        resolution = self.resolution.currentText()
        transition = "crossfade" if self.trans_xfade.isChecked() else "cut"
        sort_map = {"Nome file": "filename", "Data file": "filedate", "Punteggio": "score"}
        sort_order = sort_map[self.sort_order.currentText()]
        workers = self.workers.value()
        duration = self.duration_spin.value()

        cmd = [
            sys.executable, "-m", "autoclip", "make",
            *input_args,
            "-o", output_path,
            "-d", str(duration),
            "--resolution", resolution,
            "--transition", transition,
            "--sort-order", sort_order,
            "--workers", str(workers),
        ]
        if self.gpu_check.isChecked():
            cmd.append("--gpu")
        cmd.append("--traffic-hint" if self.traffic_hint_check.isChecked()
                   else "--no-traffic-hint")

        music_folder = self.music_folder_input.text()
        music_name = self.music_file.currentText()
        if music_folder and music_name:
            cmd += ["--music", str(Path(music_folder) / music_name)]
            cmd += ["--music-volume", f"{self.music_volume_slider.value() / 100:.2f}"]

        self.blur_group.validate_for_run()
        cmd += self.blur_group.cli_flags()

        return cmd, output_path, label

    def _start(self):
        try:
            cmd, output_path, label = self._build_cmd()
        except ValueError as e:
            self.log.append_line(f"ERRORE: {e}")
            return

        self.log.clear()
        self.log.append_line(f"Avvio ({label})...")
        self.log.append_line(f"Output: {output_path}")

        self.process = QProcess()
        self.process.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        self.process.readyReadStandardOutput.connect(self._on_stdout)
        self.process.finished.connect(self._on_finished)
        self.process.setProgram(cmd[0])
        self.process.setArguments(cmd[1:])

        env = QProcessEnvironment.systemEnvironment()
        env.insert("PYTHONUNBUFFERED", "1")
        self.process.setProcessEnvironment(env)

        self.process_start = time.time()
        self.was_killed = False
        self.output_path = output_path
        self.log_path = output_path + ".progress.log"
        self._last_cmd = cmd
        self.process.started.connect(self._on_started)
        self.process.start()

        self.run_btn.setEnabled(False)
        self.stop_btn.setEnabled(True)
        self.timer.start(1000)

    def _on_started(self):
        RunningState.save(self.process.processId(), self.output_path, self.process_start, self._last_cmd)

    def _stop(self):
        if self.process and self.process.state() != QProcess.ProcessState.NotRunning:
            pid = self.process.processId()
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(pid)],
                           capture_output=True, timeout=5)
            self.was_killed = True
            self.log.append_line("Processo fermato dall'utente")
            self._cleanup()

    def _on_stdout(self):
        data = self.process.readAllStandardOutput().data().decode("utf-8", errors="replace")
        for line in data.splitlines():
            self.log.append_line(line)
        try:
            if hasattr(self, 'log_path'):
                with open(self.log_path, "a", encoding="utf-8") as f:
                    f.write(data)
        except Exception:
            pass

    def _on_finished(self, exit_code, exit_status):
        self.timer.stop()
        elapsed = time.time() - self.process_start

        if self.was_killed:
            self.log.append_line(f"Fermato (⏱ {format_elapsed(elapsed)})")
            self._cleanup()
            return

        if exit_code != 0:
            full_log = self.log.toPlainText()
            error_path = self.output_path + ".error.log"
            try:
                with open(error_path, "w", encoding="utf-8") as f:
                    f.write(full_log)
            except Exception:
                pass
            self.log.append_line(f"ERRORE (exit code {exit_code}) - Log salvato: {error_path}")
        else:
            if os.path.exists(self.output_path):
                size_mb = os.path.getsize(self.output_path) / (1024*1024)
                self.log.append_line(
                    f"Fatto! ⏱ {format_elapsed(elapsed)} - "
                    f"{Path(self.output_path).name} ({size_mb:.0f} MB)"
                )
                self._show_video(self.output_path)
            else:
                self.log.append_line(f"File non trovato ({self.output_path})")

        self._cleanup()

    def _show_video(self, path):
        try:
            from PyQt6.QtMultimedia import QMediaPlayer
            from PyQt6.QtMultimediaWidgets import QVideoWidget
            player = QMediaPlayer()
            video_widget = QVideoWidget()
            video_widget.setMinimumHeight(300)
            player.setVideoOutput(video_widget)
            player.setSource(QUrl.fromLocalFile(path))
            player.play()

            self.main.video_player = player
            if hasattr(self.main, 'video_container'):
                layout = self.main.video_container.layout()
                while layout.count():
                    item = layout.takeAt(0)
                    if item.widget():
                        item.widget().deleteLater()
                layout.addWidget(video_widget)
        except Exception:
            pass

    def _update_timer(self):
        if self.process and self.process.state() != QProcess.ProcessState.NotRunning:
            elapsed = time.time() - self.process_start
            self.main.setWindowTitle(f"AutoClip — ⏱ {format_elapsed(elapsed)}")
        else:
            self.timer.stop()

    def _cleanup(self):
        self.process = None
        self.run_btn.setEnabled(True)
        self.stop_btn.setEnabled(False)
        RunningState.clear()
        self.main.setWindowTitle("AutoClip")

    def resume(self, state: dict):
        pid = state["pid"]
        if not RunningState.is_alive(pid):
            self.log.append_line("Il processo precedente non è più in esecuzione.")
            RunningState.clear()
            return
        self.process_start = state["start_time"]
        self.output_path = state["output_path"]
        self.log_path = state["log_path"]
        self.log.load_tail(state["log_path"])
        self.log.append_line(f"\n--- RIPRESO monitoraggio (PID {pid}) ---")

        self.process = QProcess()
        self.process.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        self.process.readyReadStandardOutput.connect(self._on_stdout_continue)
        self.process.finished.connect(self._on_finished_continue)
        self.process.setProgram("tasklist")
        self.process.setArguments(["/FI", f"PID eq {pid}", "/FO", "CSV"])
        self.poll_timer = QTimer()
        self.poll_timer.timeout.connect(lambda: self._poll_process(pid))
        self.poll_timer.start(2000)
        self.run_btn.setEnabled(False)
        self.stop_btn.setEnabled(True)

    def _on_stdout_continue(self):
        pass

    def _on_finished_continue(self):
        pass

    def _poll_process(self, pid: int):
        if not RunningState.is_alive(pid):
            self.poll_timer.stop()
            elapsed = time.time() - self.process_start
            if os.path.exists(self.output_path):
                size_mb = os.path.getsize(self.output_path) / (1024*1024)
                self.log.append_line(
                    f"Fatto! ⏱ {format_elapsed(elapsed)} - "
                    f"{Path(self.output_path).name} ({size_mb:.0f} MB)"
                )
                self._show_video(self.output_path)
            else:
                full_log = self.log.toPlainText()
                error_path = self.output_path + ".error.log"
                try:
                    with open(error_path, "w", encoding="utf-8") as f:
                        f.write(full_log)
                except Exception:
                    pass
                self.log.append_line(f"Processo terminato (exit code sconosciuto) - Log: {error_path}")
            RunningState.clear()
            self.run_btn.setEnabled(True)
            self.stop_btn.setEnabled(False)
            self.main.setWindowTitle("AutoClip")


class BatchTab(QWidget):
    def __init__(self, main_win):
        super().__init__()
        self.main = main_win
        self.process = None
        self.process_start = 0.0
        self.was_killed = False
        self.timer = QTimer()
        self.timer.timeout.connect(self._update_timer)
        self._setup_ui()
        self._connect_signals()
        self._restore_state()

    def _setup_ui(self):
        layout = QHBoxLayout(self)

        left = QWidget()
        left.setMinimumWidth(400)
        left_layout = QVBoxLayout(left)
        left_layout.setSpacing(8)

        grp_input = QGroupBox("Input")
        gi_w = QWidget()
        gi = QVBoxLayout(gi_w)
        gi.setContentsMargins(0, 0, 0, 0)
        row = QHBoxLayout()
        self.root_input = QLineEdit(placeholderText="es. C:\\ClipTest")
        self.browse_btn = QPushButton("Sfoglia")
        row.addWidget(self.root_input)
        row.addWidget(self.browse_btn)
        gi.addLayout(row)
        self.folder_list = QListWidget()
        self.folder_list.setAlternatingRowColors(True)
        self.folder_list.setVisible(False)
        self.folder_info = QLabel("Nessuna cartella selezionata")
        self.folder_info.setWordWrap(True)
        gi.addWidget(self.folder_info)
        gi.addWidget(self.folder_list)
        grp_input.setLayout(gi)
        left_layout.addWidget(grp_input)

        grp_settings = QGroupBox("Impostazioni")
        gs_w = QWidget()
        gs = QVBoxLayout(gs_w)
        gs.setContentsMargins(0, 0, 0, 0)

        dur_row = QHBoxLayout()
        dur_row.addWidget(QLabel("Durata:"))
        self.duration_spin = QSpinBox()
        self.duration_spin.setRange(10, 1800)
        self.duration_spin.setValue(180)
        self.duration_spin.setSuffix("s")
        self.duration_spin.setSingleStep(10)
        dur_row.addWidget(self.duration_spin)
        gs.addLayout(dur_row)

        self.strat_group = QButtonGroup(self)
        strat_row = QHBoxLayout()
        strat_row.addWidget(QLabel("Strategia:"))
        self.strat_per = QRadioButton("Una cartella = un montaggio")
        self.strat_group.addButton(self.strat_per)
        self.strat_split = QRadioButton("Divisione per durata sorgente")
        self.strat_group.addButton(self.strat_split)
        self.strat_split.setChecked(True)
        strat_row.addWidget(self.strat_per)
        strat_row.addWidget(self.strat_split)
        gs.addLayout(strat_row)

        min_row = QHBoxLayout()
        min_row.addWidget(QLabel("Min sorgente:"))
        self.min_source = QSpinBox()
        self.min_source.setRange(5, 240)
        self.min_source.setValue(30)
        self.min_source.setSuffix(" min")
        self.min_source.setSingleStep(5)
        min_row.addWidget(self.min_source)
        gs.addLayout(min_row)

        res_row = QHBoxLayout()
        res_row.addWidget(QLabel("Risoluzione:"))
        self.resolution = QComboBox()
        self.resolution.addItems(["1920x1080", "2560x1440", "3840x2160", "1280x720", "originale"])
        res_row.addWidget(self.resolution)
        gs.addLayout(res_row)

        self.trans_group = QButtonGroup(self)
        trans_row = QHBoxLayout()
        trans_row.addWidget(QLabel("Transizione:"))
        self.trans_cut = QRadioButton("Cut")
        self.trans_group.addButton(self.trans_cut)
        self.trans_cut.setChecked(True)
        self.trans_xfade = QRadioButton("Crossfade")
        self.trans_group.addButton(self.trans_xfade)
        trans_row.addWidget(self.trans_cut)
        trans_row.addWidget(self.trans_xfade)
        gs.addLayout(trans_row)

        sort_row = QHBoxLayout()
        sort_row.addWidget(QLabel("Ordine:"))
        self.sort_order = QComboBox()
        self.sort_order.addItems(["Nome file", "Data file", "Punteggio"])
        sort_row.addWidget(self.sort_order)
        gs.addLayout(sort_row)

        workers_row = QHBoxLayout()
        workers_row.addWidget(QLabel("Worker:"))
        self.workers = QSpinBox()
        self.workers.setRange(0, 8)
        self.workers.setValue(0)
        self.workers.setSpecialValueText("Auto")
        workers_row.addWidget(self.workers)
        gs.addLayout(workers_row)

        gpu_row = QHBoxLayout()
        self.gpu_check = QCheckBox("Accelerazione GPU (NVENC)")
        self.gpu_info_btn = QPushButton("ℹ️")
        self.gpu_info_btn.setObjectName("info")
        self.gpu_info_btn.setFixedSize(28, 28)
        gpu_row.addWidget(self.gpu_check)
        gpu_row.addWidget(self.gpu_info_btn)
        gpu_row.addStretch()
        gs.addLayout(gpu_row)

        traffic_row = QHBoxLayout()
        self.traffic_hint_check = QCheckBox("Favorisci pezzi con altre moto")
        self.traffic_hint_info_btn = QPushButton("ℹ️")
        self.traffic_hint_info_btn.setObjectName("info")
        self.traffic_hint_info_btn.setFixedSize(28, 28)
        traffic_row.addWidget(self.traffic_hint_check)
        traffic_row.addWidget(self.traffic_hint_info_btn)
        traffic_row.addStretch()
        gs.addLayout(traffic_row)

        self.recursive_check = QCheckBox("Ricorsivo (cerca sottocartelle)")
        gs.addWidget(self.recursive_check)
        grp_settings.setLayout(gs)
        left_layout.addWidget(grp_settings)

        grp_music = QGroupBox("Musica (opzionale)")
        gm_w = QWidget()
        gm = QVBoxLayout(gm_w)
        gm.setContentsMargins(0, 0, 0, 0)
        music_row = QHBoxLayout()
        self.music_folder_input = QLineEdit(placeholderText="es. C:\\musica")
        self.music_browse = QPushButton("Sfoglia")
        music_row.addWidget(self.music_folder_input)
        music_row.addWidget(self.music_browse)
        gm.addLayout(music_row)
        self.music_file = QComboBox()
        gm.addWidget(self.music_file)
        self.music_status = QLabel("Nessun file audio")
        gm.addWidget(self.music_status)
        self.music_volume_slider, self.music_volume_label = add_music_volume_row(gm)
        grp_music.setLayout(gm)
        left_layout.addWidget(grp_music)

        self.blur_group = BlurSettingsGroup()
        left_layout.addWidget(self.blur_group)

        btn_row = QHBoxLayout()
        self.dry_run_btn = QPushButton("Dry run")
        self.run_btn = QPushButton("Esegui batch")
        self.run_btn.setObjectName("primary")
        self.stop_btn = QPushButton("Ferma")
        self.stop_btn.setObjectName("stop")
        self.stop_btn.setEnabled(False)
        btn_row.addWidget(self.dry_run_btn)
        btn_row.addWidget(self.run_btn)
        btn_row.addWidget(self.stop_btn)
        left_layout.addLayout(btn_row)
        left_layout.addStretch()

        right = QWidget()
        right_layout = QVBoxLayout(right)
        self.log = LogWidget()
        right_layout.addWidget(QLabel("Log:"))
        right_layout.addWidget(self.log)

        layout.addWidget(_wrap_left_panel(left))
        layout.addWidget(right, 1)

    def _connect_signals(self):
        self.browse_btn.clicked.connect(self._browse_root)
        self.root_input.editingFinished.connect(self._on_root_change)
        self.music_browse.clicked.connect(self._browse_music)
        self.music_folder_input.editingFinished.connect(self._on_music_change)
        self.gpu_info_btn.clicked.connect(self._show_gpu_info)
        self.traffic_hint_info_btn.clicked.connect(self._show_traffic_hint_info)
        self.traffic_hint_check.toggled.connect(
            lambda v: save_state(traffic_hint=v)
        )
        self.dry_run_btn.clicked.connect(self._dry_run)
        self.run_btn.clicked.connect(self._start)
        self.stop_btn.clicked.connect(self._stop)

    def _restore_state(self):
        state = load_state()
        root = state.get("batch_root", "")
        if root:
            self.root_input.setText(root)
            self._on_root_change()
        music = state.get("music_folder", "")
        if music:
            self.music_folder_input.setText(music)
            self._on_music_change()
        self.blur_group.restore()
        self.traffic_hint_check.setChecked(bool(state.get("traffic_hint", False)))
        pct = music_volume_percent_from_state()
        self.music_volume_slider.blockSignals(True)
        self.music_volume_slider.setValue(pct)
        self.music_volume_slider.blockSignals(False)
        self.music_volume_label.setText(f"{pct}%")

    def _browse_root(self):
        folder = QFileDialog.getExistingDirectory(self, "Seleziona cartella radice")
        if folder:
            self.root_input.setText(folder)
            self._on_root_change()

    def _on_root_change(self):
        root = self.root_input.text()
        folders = get_subfolders(root)
        self.folder_list.clear()
        if not folders:
            self.folder_info.setText("Nessuna cartella con video trovata")
            return
        lines = []
        total = 0
        for f in folders:
            name = Path(f).name
            clips = get_video_files(f)
            size_gb = sum(os.path.getsize(v) for v in clips) / (1024**3)
            total += len(clips)
            lines.append(f"<b>{name}</b>: {len(clips)} clip, {size_gb:.1f} GB")
            item = QListWidgetItem(f"{name}  ({len(clips)} clip, {size_gb:.1f} GB)")
            item.setData(Qt.ItemDataRole.UserRole, f)
            item.setCheckState(Qt.CheckState.Unchecked)
            self.folder_list.addItem(item)
        self.folder_info.setText(f"<b>{len(folders)} cartelle</b> trovate ({total} clip totali)<br>"
                                 "Seleziona quelle da elaborare (vuoto = tutte)")
        self.folder_list.setVisible(True)
        save_state(batch_root=root)

    def _browse_music(self):
        folder = QFileDialog.getExistingDirectory(self, "Seleziona cartella musica")
        if folder:
            self.music_folder_input.setText(folder)
            self._on_music_change()

    def _on_music_change(self):
        folder = self.music_folder_input.text()
        files = get_audio_files(folder)
        self.music_file.clear()
        if not files:
            self.music_status.setText("Nessun file audio trovato")
            return
        for f in files:
            self.music_file.addItem(Path(f).name, f)
        self.music_status.setText(f"{len(files)} file audio")
        save_state(music_folder=folder)

    def _show_gpu_info(self):
        QMessageBox.information(
            self, "Requisiti GPU NVENC",
            "Driver NVIDIA ≥ 610.00\n"
            "Scheda NVIDIA con NVENC (GTX 900+)\n"
            "Usa CPU se il driver non è aggiornabile"
        )

    def _show_traffic_hint_info(self):
        QMessageBox.information(
            self, "Pezzi con altre moto",
            "Bonus empirico, non un detector YOLO.\n\n"
            "Preferisce scene dove qualcosa si muove diverso dalla camera "
            "e ci sono colori non-paesaggio sulla strada (giubbotti, carene).\n\n"
            "Spento di default: lo scoring resta nitidezza/colore/movimento."
        )

    def _build_cmd(self, dry_run: bool = False) -> tuple[list[str], str | None]:
        root = self.root_input.text()
        if not root or not os.path.isdir(root):
            raise ValueError("Seleziona una cartella valida")

        checked_folders = []
        for i in range(self.folder_list.count()):
            item = self.folder_list.item(i)
            if item.checkState() == Qt.CheckState.Checked:
                checked_folders.append(item.data(Qt.ItemDataRole.UserRole))
        selected = checked_folders if checked_folders else [root]

        duration = self.duration_spin.value()
        strategy = "duration_split" if self.strat_split.isChecked() else "per_folder"
        min_source = self.min_source.value()
        resolution = self.resolution.currentText()
        transition = "crossfade" if self.trans_xfade.isChecked() else "cut"
        sort_map = {"Nome file": "filename", "Data file": "filedate", "Punteggio": "score"}
        sort_order = sort_map[self.sort_order.currentText()]
        workers = self.workers.value()

        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        output = str(OUTPUT_DIR / f"batch_{ts}")

        cmd = [
            sys.executable, "-m", "autoclip", "batch",
        ]
        for sf in selected:
            cmd += ["-i", sf]
        cmd += [
            "-d", str(duration),
            "--strategy", strategy,
            "--min-source-minutes", str(min_source),
            "--resolution", resolution,
            "--transition", transition,
            "--sort-order", sort_order,
            "--workers", str(workers),
        ]
        if dry_run:
            cmd.append("--dry-run")
        else:
            cmd += ["-o", output]
        if self.gpu_check.isChecked():
            cmd.append("--gpu")
        cmd.append("--traffic-hint" if self.traffic_hint_check.isChecked()
                   else "--no-traffic-hint")
        if self.recursive_check.isChecked():
            cmd.append("--recursive")
        music_folder = self.music_folder_input.text()
        music_name = self.music_file.currentText()
        if music_folder and music_name:
            cmd += ["--music", str(Path(music_folder) / music_name)]
            cmd += ["--music-volume", f"{self.music_volume_slider.value() / 100:.2f}"]

        if not dry_run:
            self.blur_group.validate_for_run()
        cmd += self.blur_group.cli_flags()

        return cmd, output if not dry_run else None

    def _dry_run(self):
        try:
            cmd, _ = self._build_cmd(dry_run=True)
        except ValueError as e:
            self.log.append_line(f"ERRORE: {e}")
            return
        self.log.clear()
        self.log.append_line("Dry run in corso...")
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        for line in (result.stdout + result.stderr).splitlines():
            self.log.append_line(line)

    def _start(self):
        try:
            cmd, output_path = self._build_cmd(dry_run=False)
        except ValueError as e:
            self.log.append_line(f"ERRORE: {e}")
            return

        self.log.clear()
        self.log.append_line(f"Avvio batch...")
        self.log.append_line(f"Output: {output_path}")

        self.process = QProcess()
        self.process.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        self.process.readyReadStandardOutput.connect(self._on_stdout)
        self.process.finished.connect(self._on_finished)
        self.process.setProgram(cmd[0])
        self.process.setArguments(cmd[1:])

        env = QProcessEnvironment.systemEnvironment()
        env.insert("PYTHONUNBUFFERED", "1")
        self.process.setProcessEnvironment(env)

        self.process_start = time.time()
        self.was_killed = False
        self.output_path = output_path
        self.log_path = (output_path if os.path.isdir(output_path) else output_path) + ".progress.log"
        self._last_cmd = cmd
        self.process.started.connect(self._on_started)
        self.process.start()

        self.run_btn.setEnabled(False)
        self.dry_run_btn.setEnabled(False)
        self.stop_btn.setEnabled(True)
        self.timer.start(1000)

    def _on_started(self):
        RunningState.save(self.process.processId(), self.output_path, self.process_start, self._last_cmd)

    def _stop(self):
        if self.process and self.process.state() != QProcess.ProcessState.NotRunning:
            pid = self.process.processId()
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(pid)],
                           capture_output=True, timeout=5)
            self.was_killed = True
            self.log.append_line("Processo fermato dall'utente")
            self._cleanup()

    def _on_stdout(self):
        data = self.process.readAllStandardOutput().data().decode("utf-8", errors="replace")
        for line in data.splitlines():
            self.log.append_line(line)
        try:
            if hasattr(self, 'log_path'):
                with open(self.log_path, "a", encoding="utf-8") as f:
                    f.write(data)
        except Exception:
            pass

    def _on_finished(self, exit_code, exit_status):
        self.timer.stop()
        elapsed = time.time() - self.process_start

        if self.was_killed:
            self.log.append_line(f"Fermato (⏱ {format_elapsed(elapsed)})")
            self._cleanup()
            return

        if exit_code != 0:
            full_log = self.log.toPlainText()
            error_path = self.output_path + ".error.log"
            try:
                with open(error_path, "w", encoding="utf-8") as f:
                    f.write(full_log)
            except Exception:
                pass
            self.log.append_line(f"ERRORE (exit code {exit_code}) - Log salvato: {error_path}")
        else:
            if os.path.exists(self.output_path):
                self.log.append_line(f"Batch completato! ⏱ {format_elapsed(elapsed)}")
                self.log.append_line(f"Output: {self.output_path}")
            else:
                self.log.append_line(f"Batch completato (cartella non trovata: {self.output_path})")
        self._cleanup()

    def _update_timer(self):
        if self.process and self.process.state() != QProcess.ProcessState.NotRunning:
            elapsed = time.time() - self.process_start
            self.main.setWindowTitle(f"AutoClip — ⏱ {format_elapsed(elapsed)}")
        else:
            self.timer.stop()

    def _cleanup(self):
        self.process = None
        self.run_btn.setEnabled(True)
        self.dry_run_btn.setEnabled(True)
        self.stop_btn.setEnabled(False)
        RunningState.clear()
        self.main.setWindowTitle("AutoClip")

    def resume(self, state: dict):
        pid = state["pid"]
        if not RunningState.is_alive(pid):
            self.log.append_line("Il processo precedente non è più in esecuzione.")
            RunningState.clear()
            return
        self.process_start = state["start_time"]
        self.output_path = state["output_path"]
        self.log_path = state["log_path"]
        self.log.load_tail(state["log_path"])
        self.log.append_line(f"\n--- RIPRESO monitoraggio (PID {pid}) ---")
        self.run_btn.setEnabled(False)
        self.dry_run_btn.setEnabled(False)
        self.stop_btn.setEnabled(True)

        self.poll_timer = QTimer()
        self.poll_timer.timeout.connect(lambda: self._poll_process(pid))
        self.poll_timer.start(2000)

    def _poll_process(self, pid: int):
        if not RunningState.is_alive(pid):
            self.poll_timer.stop()
            elapsed = time.time() - self.process_start
            if os.path.exists(self.output_path):
                self.log.append_line(f"Batch completato! ⏱ {format_elapsed(elapsed)} - {self.output_path}")
            else:
                self.log.append_line(f"Processo terminato (⏱ {format_elapsed(elapsed)})")
            RunningState.clear()
            self.run_btn.setEnabled(True)
            self.dry_run_btn.setEnabled(True)
            self.stop_btn.setEnabled(False)
            self.main.setWindowTitle("AutoClip")


class ExportTab(QWidget):
    def __init__(self, main_win):
        super().__init__()
        self.main = main_win
        self.process = None
        self._setup_ui()
        self._connect_signals()
        self._restore_state()

    def _setup_ui(self):
        layout = QVBoxLayout(self)

        top = QHBoxLayout()
        self.folder_input = QLineEdit(placeholderText="es. C:\\ClipTest\\...")
        self.browse_btn = QPushButton("Sfoglia")
        top.addWidget(self.folder_input)
        top.addWidget(self.browse_btn)
        layout.addLayout(top)

        self.file_list = QListWidget()
        self.file_list.setMaximumHeight(120)
        self.file_list.setSelectionMode(QListWidget.SelectionMode.SingleSelection)
        layout.addWidget(self.file_list)

        from PyQt6.QtMultimedia import QMediaPlayer
        from PyQt6.QtMultimediaWidgets import QVideoWidget
        self.video_widget = QVideoWidget()
        self.video_widget.setMinimumHeight(280)
        self.video_widget.setStyleSheet("background: #11111b; border-radius: 4px;")
        self.player = QMediaPlayer()
        self.player.setVideoOutput(self.video_widget)
        layout.addWidget(self.video_widget)

        ctrl = QHBoxLayout()
        self.play_btn = QPushButton("Play/Pausa")
        self.stop_btn_player = QPushButton("Stop")
        self.player_status = QLabel("Nessun video selezionato")
        self.player_status.setStyleSheet("color: #6c7086;")
        ctrl.addWidget(self.play_btn)
        ctrl.addWidget(self.stop_btn_player)
        ctrl.addStretch()
        ctrl.addWidget(self.player_status)
        layout.addLayout(ctrl)

        opt_row = QHBoxLayout()
        opt_row.addWidget(QLabel("Formato:"))
        self.format_combo = QComboBox()
        self.format_combo.addItems([
            "Orizzontale 16:9 (nativo)",
            "Verticale 9:16 (Reels/Shorts)",
            "Quadrato 1:1 (feed)",
        ])
        opt_row.addWidget(self.format_combo)
        opt_row.addStretch()
        layout.addLayout(opt_row)

        export_row = QHBoxLayout()
        self.output_name = QLineEdit(placeholderText="export.mp4 (default: auto)")
        self.export_btn = QPushButton("Esporta social")
        self.export_btn.setObjectName("primary")
        export_row.addWidget(self.output_name)
        export_row.addWidget(self.export_btn)
        layout.addLayout(export_row)

        split_row = QHBoxLayout()
        split_row.addWidget(QLabel("Max per parte (MB):"))
        self.split_combo = QComboBox()
        self.split_combo.setEditable(True)
        self.split_combo.addItems(["", "180", "100", "64", "16", "2048"])
        self.split_combo.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        self.split_combo.setCurrentIndex(0)
        split_row.addWidget(self.split_combo)
        split_row.addWidget(QLabel("(vuoto = nessuno split)"))
        split_row.addStretch()
        layout.addLayout(split_row)

        self.log = LogWidget()
        layout.addWidget(QLabel("Log:"))
        layout.addWidget(self.log)

    def _connect_signals(self):
        self.browse_btn.clicked.connect(self._browse_folder)
        self.folder_input.editingFinished.connect(self._on_folder_change)
        self.file_list.itemClicked.connect(self._on_file_click)
        self.play_btn.clicked.connect(self._play_pause)
        self.stop_btn_player.clicked.connect(self._stop_player)
        self.export_btn.clicked.connect(self._export)

    def _restore_state(self):
        state = load_state()
        folder = state.get("export_folder", "")
        if folder:
            self.folder_input.setText(folder)
            self._on_folder_change()

    def _browse_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "Seleziona cartella clip")
        if folder:
            self.folder_input.setText(folder)
            self._on_folder_change()

    def _on_folder_change(self):
        folder = self.folder_input.text()
        files = get_video_files(folder)
        self.file_list.clear()
        if not files:
            return
        for f in files:
            name = Path(f).name
            dur = get_duration(f)
            mins, secs = divmod(int(dur), 60)
            size_mb = os.path.getsize(f) / (1024*1024)
            item = QListWidgetItem(f"{name}  ({size_mb:.0f}MB, {mins:02d}:{secs:02d})")
            item.setData(Qt.ItemDataRole.UserRole, f)
            self.file_list.addItem(item)
        save_state(export_folder=folder)

    def _on_file_click(self, item):
        path = item.data(Qt.ItemDataRole.UserRole)
        self.player.setSource(QUrl.fromLocalFile(path))
        self.player.play()
        self.player_status.setText(Path(path).name)

    def _play_pause(self):
        if self.player.playbackState() == self.player.PlaybackState.PlayingState:
            self.player.pause()
        else:
            self.player.play()

    def _stop_player(self):
        self.player.stop()
        self.player_status.setText("Fermo")

    def _export(self):
        selected = self.file_list.selectedItems()
        if not selected:
            self.log.append_line("ERRORE: seleziona un video dalla lista")
            return

        input_path = selected[0].data(Qt.ItemDataRole.UserRole)
        name = self.output_name.text().strip()
        if not name:
            name = f"{Path(input_path).stem}_social.mp4"
        elif not name.lower().endswith((".mp4", ".mov", ".avi", ".mkv")):
            name += ".mp4"
        output_path = str(EXPORTED_DIR / name)

        self.log.clear()
        self.log.append_line(f"Esportazione social: {Path(input_path).name}")
        fmt = self.format_combo.currentText()
        self.log.append_line(f"Formato: {fmt}, H.264, 30fps, audio AAC")
        self.log.append_line(f"Output: {output_path}")
        self.log.append_line("Conversione in corso...")
        self.export_btn.setEnabled(False)
        QApplication.processEvents()

        fmt_idx = self.format_combo.currentIndex()
        if fmt_idx == 1:
            vf_filter = "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920"
        elif fmt_idx == 2:
            vf_filter = "scale=1080:1080:force_original_aspect_ratio=increase,crop=1080:1080"
        else:
            vf_filter = "scale=1920:1080:force_original_aspect_ratio=decrease,pad=1920:1080:(ow-iw)/2:(oh-ih)/2"

        cmd = [
            FFMPEG, "-y",
            "-i", input_path,
            "-vf", vf_filter,
            "-c:v", "libx264", "-preset", "medium", "-crf", "28", "-g", "60",
            "-pix_fmt", "yuv420p", "-r", "30",
            "-c:a", "aac", "-b:a", "192k",
            "-movflags", "+faststart",
            output_path,
        ]
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=7200)
            if r.returncode == 0:
                size_mb = os.path.getsize(output_path) / (1024*1024)
                split_mb = self._parse_split_limit()
                if split_mb and size_mb > split_mb:
                    parts = self._split_by_size(output_path, split_mb)
                    self.log.append_line(
                        f"Fatto! {len(parts)} parti da <={split_mb} MB: "
                        + ", ".join(f"{p.name} ({os.path.getsize(p) / (1024*1024):.0f} MB)" for p in parts)
                    )
                else:
                    self.log.append_line(f"Fatto! {Path(output_path).name} ({size_mb:.0f} MB)")
            else:
                err = r.stderr[-500:]
                self.log.append_line(f"ERRORE: {err}")
        except subprocess.TimeoutExpired:
            self.log.append_line("ERRORE: timeout conversione (>2h)")
        except Exception as e:
            self.log.append_line(f"ERRORE: {e}")
        finally:
            self.export_btn.setEnabled(True)

    def _parse_split_limit(self) -> int:
        text = self.split_combo.currentText().strip()
        if not text:
            return 0
        try:
            return max(int(text), 0)
        except ValueError:
            self.log.append_line(f"AVVISO: limite split '{text}' non valido, nessuno split")
            return 0

    def _split_by_size(self, src: str, max_mb: int) -> list[Path]:
        """Split a video into stream-copy parts, each ~< max_mb.

        Parts are cut with `-c copy` at exact keyframe boundaries (found
        via ffprobe), so there is no re-encode, no gap and no broken
        start (a naive -ss/-t copy on B-frame content produces parts
        that start on non-keyframes or with negative timestamps)."""
        target = max_mb * 1024 * 1024
        total_size = os.path.getsize(src)
        if total_size <= target:
            return []

        probe = subprocess.run(
            [FFPROBE, "-v", "error", "-select_streams", "v",
             "-show_packets", "-show_entries", "packet=pts_time,size,flags",
             "-of", "csv", src],
            capture_output=True, text=True, timeout=300,
        )
        if probe.returncode != 0:
            raise RuntimeError(f"ffprobe keyframe: {probe.stderr[-300:]}")
        spans: list[tuple[str, int]] = []
        prev_pts: str | None = None
        span_bytes = 0
        for line in probe.stdout.splitlines():
            parts = line.split(",")
            if len(parts) < 4 or parts[0] != "packet":
                continue
            pts_s, size_s, flags = parts[1], parts[2], parts[3]
            try:
                psize = int(size_s)
                float(pts_s)
            except ValueError:
                continue
            span_bytes += psize
            if "K" in flags:
                if prev_pts is not None:
                    spans.append((prev_pts, span_bytes))
                prev_pts = pts_s
                span_bytes = 0
        if prev_pts is not None and span_bytes > 0:
            spans.append((prev_pts, span_bytes))
        if len(spans) < 2:
            raise RuntimeError("split: nessun keyframe rilevato")

        video_total = sum(b for _, b in spans)
        budget = target * video_total / max(total_size, 1) * 0.9
        total_dur = get_duration(src)
        start_pts = spans[0][0]
        acc = spans[0][1]
        bounds: list[tuple[str, str]] = []
        for pts, b in spans[1:]:
            if acc + b > budget:
                bounds.append((start_pts, pts))
                start_pts = pts
                acc = b
            else:
                acc += b
        bounds.append((start_pts, f"{total_dur:.6f}"))

        stem = Path(src).stem
        parts: list[Path] = []
        for i, (start, end) in enumerate(bounds):
            out = EXPORTED_DIR / f"{stem}_part{i+1}.mp4"
            try:
                dur = float(end) - float(start)
            except ValueError:
                dur = 0.0
            self.log.append_line(f"Split parte {i+1}/{len(bounds)} ({dur:.0f}s)...")
            QApplication.processEvents()
            cmd = [
                FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
                "-ss", start,
                "-i", src, "-to", end,
                "-c", "copy", "-copyts", "-movflags", "+faststart",
                str(out),
            ]
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=3600)
            if r.returncode != 0:
                raise RuntimeError(f"split parte {i+1}: {r.stderr[-300:]}")
            parts.append(out)
        return parts


class MtpWorker(QThread):
    """Serialized worker for all WPD/MTP operations.

    WPD/COM objects are thread-affine, so every operation (device scan,
    THM first-frame download, preview video download, import) must run
    on a single thread and never overlap with a GUI-thread COM call.
    Each job opens a fresh connection to the camera inside this thread
    and releases it when done (gopro_mtp.close resets the manager), which
    avoids both UI freezes and the native crash caused by re-entrant or
    cross-thread COM use.

    Signals:
        progress(op_id, value)  — op progress (count, percent, or (kind, name))
        finished(op_id, result) — op completed
        failed(op_id, error)    — op raised
    """

    progress = pyqtSignal(str, object)
    finished = pyqtSignal(str, object)
    failed = pyqtSignal(str, str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._mutex = QMutex()
        self._cond = QWaitCondition()
        self._queue = []
        self._cancelled = set()
        self._stop = False

    def submit(self, op_id: str, fn) -> None:
        """Queue fn; fn receives a check_cancel() callable."""
        with QMutexLocker(self._mutex):
            self._queue.append((op_id, fn))
            self._cond.wakeOne()

    def cancel(self, op_id: str) -> None:
        with QMutexLocker(self._mutex):
            self._cancelled.add(op_id)

    def is_cancelled(self, op_id: str) -> bool:
        with QMutexLocker(self._mutex):
            return op_id in self._cancelled

    def stop(self) -> None:
        with QMutexLocker(self._mutex):
            self._stop = True
            self._cond.wakeOne()

    def run(self) -> None:
        while True:
            with QMutexLocker(self._mutex):
                while not self._queue and not self._stop:
                    self._cond.wait(self._mutex)
                if self._stop and not self._queue:
                    return
                op_id, fn = self._queue.pop(0)
            try:
                result = fn(lambda: self.is_cancelled(op_id))
                if not self.is_cancelled(op_id):
                    self.finished.emit(op_id, result)
            except Exception as e:
                if not self.is_cancelled(op_id):
                    self.failed.emit(op_id, str(e))


class GoProImportWindow(QWidget):
    def __init__(self, main_win, mode="usb"):
        super().__init__()
        self.main = main_win
        self.mode = mode
        self.setWindowTitle("Importa da GoPro — Wi-Fi" if mode == "wifi" else "Importa da GoPro — USB")
        self.resize(900, 620)
        self.setStyleSheet("background: #1e1e2e;")
        self._cancel = False
        self._gopro = None
        self._worker = None
        self._import_op_id = None
        self._import_total_bytes = 0
        self._import_start = 0.0
        self._import_target_name = ""
        self._import_dest_root = ""
        self._mtp_pending = set()
        self._mtp_retries = {}
        self._mtp_retry_jobs = {}
        self._cur_mtp = None
        self._mtp_session = {"dev": None, "children": {}}
        self._setup_ui()
        self._connect_signals()
        self._restore_state()
        if mode == "usb":
            self._worker = MtpWorker(self)
            self._worker.progress.connect(self._on_mtp_progress)
            self._worker.finished.connect(self._on_mtp_finished)
            self._worker.failed.connect(self._on_mtp_failed)
            self._worker.start()

    def _setup_ui(self):
        layout = QVBoxLayout(self)

        dest_row = QHBoxLayout()
        dest_row.addWidget(QLabel("Destinazione:"))
        self.dest_input = QLineEdit(placeholderText="es. C:\\ClipTest")
        self.dest_browse = QPushButton("Sfoglia")
        dest_row.addWidget(self.dest_input)
        dest_row.addWidget(self.dest_browse)
        layout.addLayout(dest_row)

        scan_row = QHBoxLayout()
        self.scan_btn = QPushButton("Cerca GoPro (Wi-Fi)" if self.mode == "wifi" else "Cerca GoPro (USB)")
        self.scan_btn.setObjectName("primary")
        self.drive_label = QLabel("")
        self.drive_label.setStyleSheet("color: #6c7086;")
        scan_row.addWidget(self.scan_btn)
        scan_row.addWidget(self.drive_label)
        scan_row.addStretch()
        layout.addLayout(scan_row)

        list_row = QHBoxLayout()
        self.file_list = QListWidget()
        self.file_list.setSelectionMode(QListWidget.SelectionMode.ExtendedSelection)
        list_row.addWidget(self.file_list, 3)

        preview_box = QVBoxLayout()
        from PyQt6.QtMultimedia import QMediaPlayer
        from PyQt6.QtMultimediaWidgets import QVideoWidget
        self.video_widget = QVideoWidget()
        self.video_widget.setMinimumHeight(200)
        self.video_widget.setStyleSheet("background: #11111b; border-radius: 4px;")
        self.thumb_label = QLabel("")
        self.thumb_label.setMinimumHeight(200)
        self.thumb_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.thumb_label.setStyleSheet(
            "background: #11111b; border-radius: 4px; color: #6c7086;"
        )
        self.thumb_label.hide()
        self.player = QMediaPlayer()
        self.player.setVideoOutput(self.video_widget)
        preview_box.addWidget(self.video_widget)
        preview_box.addWidget(self.thumb_label)
        prev_ctrl = QHBoxLayout()
        self.play_btn = QPushButton("Play/Pausa")
        self.stop_btn_player = QPushButton("Stop")
        self.player_status = QLabel("Nessuna selezione")
        self.player_status.setStyleSheet("color: #6c7086;")
        prev_ctrl.addWidget(self.play_btn)
        prev_ctrl.addWidget(self.stop_btn_player)
        prev_ctrl.addWidget(self.player_status, 1)
        preview_box.addLayout(prev_ctrl)
        list_row.addLayout(preview_box, 2)
        layout.addLayout(list_row)

        opt_row = QHBoxLayout()
        self.overwrite_check = QCheckBox("Sovrascrivi file esistenti")
        self.group_check = QCheckBox("Raggruppa per giorno (sottocartelle)")
        self.group_check.setToolTip(
            "Scarica i clip in sottocartelle per giorno di registrazione "
            "(utile per i clip GoPro: la data è quella della fotocamera)."
        )
        opt_row.addWidget(self.overwrite_check)
        opt_row.addWidget(self.group_check)
        opt_row.addStretch()
        layout.addLayout(opt_row)

        progress_row = QHBoxLayout()
        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        self.progress_status = QLabel("")
        self.progress_status.setStyleSheet("color: #6c7086;")
        progress_row.addWidget(self.progress, 1)
        progress_row.addWidget(self.progress_status)
        layout.addLayout(progress_row)

        btn_row = QHBoxLayout()
        self.import_btn = QPushButton("Avvia import")
        self.import_btn.setObjectName("primary")
        self.cancel_btn = QPushButton("Annulla")
        self.cancel_btn.setObjectName("stop")
        self.cancel_btn.setEnabled(False)
        self.open_single_btn = QPushButton("Apri in Montaggio singolo")
        self.open_single_btn.setEnabled(False)
        btn_row.addWidget(self.import_btn)
        btn_row.addWidget(self.cancel_btn)
        btn_row.addStretch()
        btn_row.addWidget(self.open_single_btn)
        layout.addLayout(btn_row)

        self._last_import_dir = ""
        self._last_import_grouped = False

    def _connect_signals(self):
        self.dest_browse.clicked.connect(self._browse_dest)
        self.scan_btn.clicked.connect(self._scan_drives)
        self.file_list.itemClicked.connect(self._on_file_click)
        self.play_btn.clicked.connect(self._play_pause)
        self.stop_btn_player.clicked.connect(self._stop_player)
        self.import_btn.clicked.connect(self._start_import)
        self.cancel_btn.clicked.connect(self._cancel_import)
        self.open_single_btn.clicked.connect(self._open_single)

    def _restore_state(self):
        state = load_state()
        dest = state.get("gopro_import_dir", "")
        if dest:
            self.dest_input.setText(dest)

    def _browse_dest(self):
        folder = QFileDialog.getExistingDirectory(self, "Cartella di destinazione")
        if folder:
            self.dest_input.setText(folder)

    def _scan_drives(self):
        if self.mode == "wifi":
            self._scan_wifi()
        else:
            self._scan_usb()

    def _scan_usb(self):
        self.drive_label.setText("Ricerca in corso...")
        QApplication.processEvents()
        found = []
        for d in "CDEFGHIJKLMNOPQRSTUVWXYZ":
            root = f"{d}:\\DCIM"
            if os.path.isdir(root):
                found.append((d, Path(root)))
        if not found:
            self._scan_usb_mtp()
            return
        files = []
        for letter, dcim in found:
            for f in sorted(dcim.rglob("*")):
                if f.is_file() and f.suffix.lower() in VIDEO_EXTENSIONS:
                    files.append(f)
        self.file_list.clear()
        for f in files:
            size_mb = f.stat().st_size / (1024 * 1024)
            dur = get_duration(str(f))
            mins, secs = divmod(int(dur), 60)
            item = QListWidgetItem(f"{f.name}  ({size_mb:.0f}MB, {mins:02d}:{secs:02d})")
            item.setData(Qt.ItemDataRole.UserRole, str(f))
            self.file_list.addItem(item)
        letters = ", ".join(f"({l}:)" for l, _ in found)
        total_gb = sum(f.stat().st_size for f in files) / (1024 ** 3)
        self.drive_label.setText(
            f"Trovata GoPro {letters} — {len(files)} clip ({total_gb:.1f} GB). Seleziona quelli da importare."
        )

    def _scan_usb_mtp(self):
        if self._worker is None:
            self.drive_label.setText(
                "MTP non disponibile (libreria comtypes mancante). "
                "Installa: pip install comtypes"
            )
            return
        self.scan_btn.setEnabled(False)
        self.drive_label.setText("Ricerca GoPro come dispositivo MTP...")

        def _run(check_cancel):
            from autoclip.ingest import gopro_mtp

            def work(dev, children):
                def on_progress(_folder, n):
                    self._worker.progress.emit("scan", n)

                children_map = {}
                vids = gopro_mtp.list_videos(dev, on_progress, children_map)
                self._mtp_session["children"] = children_map
                return vids

            return self._mtp_op_run(work)

        self._worker.submit("scan", _run)

    def _populate_mtp_list(self, vids):
        self.file_list.clear()
        group_by_day = self.group_check.isChecked()
        vids_sorted = sorted(vids, key=lambda x: x["name"])
        if group_by_day:
            from collections import OrderedDict

            by_day = OrderedDict()
            for v in vids_sorted:
                by_day.setdefault(v.get("date") or "", []).append(v)
            for day, day_vids in by_day.items():
                day_gb = sum(v["size"] for v in day_vids) / (1024 ** 3)
                hdr = QListWidgetItem(f"  {day or 'data ignota'}  —  {len(day_vids)} clip ({day_gb:.1f} GB)")
                hdr.setFlags(Qt.ItemFlag.NoItemFlags)
                font = QFont()
                font.setBold(True)
                hdr.setFont(font)
                hdr.setForeground(QColor("#89b4fa"))
                self.file_list.addItem(hdr)
                for v in day_vids:
                    size_mb = v["size"] / (1024 * 1024)
                    item = QListWidgetItem(f"{v['name']}  ({size_mb:.0f}MB)")
                    item.setData(Qt.ItemDataRole.UserRole, json.dumps({"mtp": True, **v}))
                    self.file_list.addItem(item)
        else:
            for v in vids_sorted:
                size_mb = v["size"] / (1024 * 1024)
                item = QListWidgetItem(f"{v['name']}  ({size_mb:.0f}MB)")
                item.setData(Qt.ItemDataRole.UserRole, json.dumps({"mtp": True, **v}))
                self.file_list.addItem(item)
        total_gb = sum(v["size"] for v in vids) / (1024 ** 3)
        self.drive_label.setText(
            f"GoPro trovata via MTP — {len(vids)} clip ({total_gb:.1f} GB). "
            "Seleziona quelli da importare."
        )

    def _mtp_get_dev(self):
        """Return the shared MTP device, opening it if needed.

        The whole MTP session (scan, thumbnails, downloads, import) runs
        on the worker thread and reuses ONE connection, so the children
        map from the scan stays valid and get_clip is instant. Only call
        from worker-thread closures.
        """
        from autoclip.ingest import gopro_mtp

        dev = self._mtp_session.get("dev")
        if dev is None:
            dev = gopro_mtp.find_gopro()
            self._mtp_session["dev"] = dev
            self._mtp_session["children"] = {}
        return dev

    def _mtp_reset_session(self):
        """Drop the shared connection (worker thread, or GUI at close)."""
        from autoclip.ingest import gopro_mtp

        dev = self._mtp_session.get("dev")
        self._mtp_session["dev"] = None
        self._mtp_session["children"] = {}
        if dev is not None:
            gopro_mtp.close(dev)

    def _mtp_op_run(self, fn):
        """Run fn(dev, children) with the shared connection, retrying once
        with a fresh connection (and rebuild of the children map by the
        caller) when the MTP connection went stale."""
        for attempt in (1, 2):
            dev = self._mtp_get_dev()
            if dev is None:
                raise RuntimeError(
                    "Nessuna GoPro trovata come dispositivo MTP. "
                    "Collega la fotocamera via USB, oppure usa Wi-Fi o un lettore di schede SD."
                )
            try:
                return fn(dev, self._mtp_session["children"])
            except Exception as e:
                if attempt == 2 or "annullato" in str(e):
                    raise
                self._mtp_reset_session()
        raise RuntimeError("MTP: tentativi esauriti")

    def _on_mtp_progress(self, op_id, value):
        if op_id == "scan":
            self.drive_label.setText(f"Enumerazione clip sulla GoPro... {value} trovati")
        elif op_id.startswith("video:"):
            name = op_id[len("video:"):]
            self.player_status.setText(f"Scarico {name} per l'anteprima... ({value}%)")
        elif op_id.startswith("import:"):
            if isinstance(value, tuple):
                self.progress_status.setText(f"Copio {value[1]} ...")
            else:
                self.progress.setValue(int(value))
                self.progress_status.setText(f"Import in corso... {value}%")

    def _on_mtp_finished(self, op_id, result):
        self._mtp_pending.discard(op_id)
        if op_id == "scan":
            self.scan_btn.setEnabled(True)
            if not result:
                self.drive_label.setText("GoPro trovata via MTP — nessun clip nella scheda")
                return
            self._populate_mtp_list(result)
        elif op_id.startswith("thumb:"):
            name = op_id[len("thumb:"):]
            if result and self._cur_mtp and self._cur_mtp.get("name") == name:
                if self._show_thumb_preview(result):
                    self.player_status.setText(f"{name} — primo frame (THM)")
        elif op_id.startswith("video:"):
            name = op_id[len("video:"):]
            if result and self._cur_mtp and self._cur_mtp.get("name") == name:
                self._show_video_preview()
                self.player.setSource(QUrl.fromLocalFile(result))
                self.player.play()
                self.player_status.setText(f"{name} (anteprima MTP)")
        elif op_id.startswith("import:"):
            self.import_btn.setEnabled(True)
            self.cancel_btn.setEnabled(False)
            self._cancel = False
            cancelled, copied, skipped = result
            elapsed = time.time() - self._import_start
            if cancelled:
                self.progress_status.setText("Import annullato")
            else:
                self._finish_import_summary(
                    copied, skipped, self._import_total_bytes, elapsed,
                    self._import_target_name, self._import_dest_root,
                )

    def _on_mtp_failed(self, op_id, error):
        self._mtp_pending.discard(op_id)
        if op_id == "scan":
            self.scan_btn.setEnabled(True)
            self.drive_label.setText(f"Errore MTP: {error}")
        elif op_id.startswith("thumb:"):
            name = op_id[len("thumb:"):]
            thumb_path = Path(tempfile.gettempdir()) / "autoclip_preview" / f"{name}.THM"
            try:
                thumb_path.unlink(missing_ok=True)
            except OSError:
                pass
            info = self._mtp_retry_jobs.pop(op_id, None)
            if (
                info is not None
                and self._mtp_retries.get(op_id, 0) < 1
                and self._is_mtp_device_gone(error)
            ):
                self._mtp_retries[op_id] = self._mtp_retries.get(op_id, 0) + 1
                self.player_status.setText(f"{name} — connessione persa, riprovo...")
                QTimer.singleShot(1500, lambda i=info: self._preview_mtp_first_frame(i))
                return
            self.player_status.setText(f"Primo frame non disponibile: {self._mtp_friendly_error(error)}")
        elif op_id.startswith("video:"):
            self.player_status.setText(f"Anteprima fallita: {self._mtp_friendly_error(error)}")
        elif op_id.startswith("import:"):
            self.import_btn.setEnabled(True)
            self.cancel_btn.setEnabled(False)
            self.progress_status.setText(f"ERRORE: {self._mtp_friendly_error(error)}")

    @staticmethod
    def _is_mtp_device_gone(error: str) -> bool:
        """True when the MTP session was lost (0x800704C9 'Dispositivo non
        raggiungibile'): the camera may still recover without a power cycle."""
        return "-2147024575" in error or "800704C9" in error.upper() or "raggiungibile" in error.lower()

    @staticmethod
    def _mtp_friendly_error(error: str) -> str:
        if GoProImportWindow._is_mtp_device_gone(error):
            return (
                "la GoPro non risponde (sessione MTP interrotta). "
                "Spegni e riaccendi la fotocamera, oppure scollega e ricollega il cavo USB, "
                "poi riprova."
            )
        return error

    def _scan_wifi(self):
        self.drive_label.setText("Connessione alla GoPro (Wi-Fi)...")
        QApplication.processEvents()
        try:
            from goprocam.GoProCamera import GoPro
        except ImportError:
            QMessageBox.warning(
                self, "Libreria mancante",
                "Per l'import Wi-Fi serve goprocam:\n\npip install goprocam",
            )
            self.drive_label.setText("Errore: goprocam non installato")
            return
        try:
            self._gopro = GoPro(api_type="smarty")
            media = self._gopro.listMedia(False, True)
        except Exception as e:
            self._gopro = None
            self.drive_label.setText(
                f"Errore connessione: {e}\n"
                "Verifica che la GoPro sia accesa in modalità Wi-Fi "
                "e che il PC sia connesso alla sua rete (GPxxxx)."
            )
            return
        files = [m for m in media if m[1].lower().endswith((".mp4", ".mov"))]
        self.file_list.clear()
        for folder, name, size, _mod in files:
            item = QListWidgetItem(f"{name}  ({size / 1e6:.0f}MB)")
            item.setData(Qt.ItemDataRole.UserRole, json.dumps([folder, name]))
            self.file_list.addItem(item)
        total_gb = sum(m[2] for m in files) / 1e9
        self.drive_label.setText(
            f"GoPro Wi-Fi connessa — {len(files)} clip ({total_gb:.1f} GB). Seleziona quelli da importare."
        )

    def _on_file_click(self, item):
        if self.mode == "wifi":
            self.player_status.setText("Anteprima disponibile solo per import USB")
            return
        path = item.data(Qt.ItemDataRole.UserRole)
        if not isinstance(path, str) or not path:
            return  # header di gruppo (nessun dato): ignora il click
        if path.startswith("{"):
            info = json.loads(path)
            self._cur_mtp = info
            self._preview_mtp_first_frame(info)
            return
        self._cur_mtp = None
        self._show_video_preview()
        self.player.setSource(QUrl.fromLocalFile(path))
        self.player.play()
        self.player_status.setText(Path(path).name)

    def _show_video_preview(self):
        self.thumb_label.hide()
        self.video_widget.show()

    def _show_thumb_preview(self, thumb_path):
        from PyQt6.QtGui import QPixmap

        thumb_path = Path(thumb_path)
        try:
            if thumb_path.stat().st_size > 2 * 1024 * 1024:
                return False
        except OSError:
            return False
        pix = QPixmap(str(thumb_path))
        if pix.isNull():
            return False
        scaled = pix.scaled(
            self.thumb_label.size(),
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        self.thumb_label.setPixmap(scaled)
        self.video_widget.hide()
        self.thumb_label.show()
        return True

    def _preview_mtp_first_frame(self, info):
        """Selection: load ONLY the THM first frame (a few KB, fast).

        The full clip is downloaded only when Play/Pausa is pressed.
        """
        if self._worker is None:
            self.player_status.setText("Anteprima MTP non disponibile")
            return
        name = info["name"]
        thumb_dir = Path(tempfile.gettempdir()) / "autoclip_preview"
        thumb_dir.mkdir(parents=True, exist_ok=True)
        thumb_path = thumb_dir / f"{name}.THM"
        thm_rel = info.get("thm") or ""
        if not thm_rel:
            self.player_status.setText(f"{name} — primo frame non disponibile")
            return
        if thumb_path.exists() and thumb_path.stat().st_size > 0:
            if self._show_thumb_preview(thumb_path):
                self.player_status.setText(f"{name} — primo frame (THM)")
            return
        op_id = f"thumb:{name}"
        if op_id in self._mtp_pending:
            return
        self._mtp_pending.add(op_id)
        self._mtp_retry_jobs[op_id] = info
        self.player_status.setText(f"Anteprima: primo frame di {name}...")

        def _run(check_cancel):
            def work(dev, children):
                from autoclip.ingest import gopro_mtp

                clip = gopro_mtp.get_clip(dev, thm_rel, children)
                gopro_mtp.download_stream(
                    clip, thumb_path, lambda r, t: None, check_cancel
                )
                return str(thumb_path)

            return self._mtp_op_run(work)

        self._worker.submit(op_id, _run)

    def _play_mtp_video(self, info):
        """Play: download the full clip on demand in the worker, then play."""
        if self._worker is None:
            self.player_status.setText("Anteprima MTP non disponibile")
            return
        name = info["name"]
        thumb_dir = Path(tempfile.gettempdir()) / "autoclip_preview"
        thumb_dir.mkdir(parents=True, exist_ok=True)
        dest = thumb_dir / name
        if dest.exists() and dest.stat().st_size == info["size"]:
            self._show_video_preview()
            self.player.setSource(QUrl.fromLocalFile(str(dest)))
            self.player.play()
            self.player_status.setText(f"{name} (cache anteprima)")
            return
        if info["size"] > 500 * 1024 * 1024:
            reply = QMessageBox.question(
                self, "Anteprima clip grande",
                f"{name} pesa {info['size'] / 1e6:.0f} MB.\n"
                "L'anteprima video richiede di scaricarla prima in una cartella temporanea.\n\n"
                "Scaricarla per l'anteprima?",
            )
            if reply != QMessageBox.StandardButton.Yes:
                self.player_status.setText("Anteprima annullata")
                return
        op_id = f"video:{name}"
        if op_id in self._mtp_pending:
            self.player_status.setText(f"Download di {name} già in corso...")
            return
        self._mtp_pending.add(op_id)
        self.player_status.setText(f"Scarico {name} per l'anteprima... (0%)")

        def _run(check_cancel):
            def work(dev, children):
                from autoclip.ingest import gopro_mtp

                clip = gopro_mtp.get_clip(dev, info["relpath"], children)
                total = int(info["size"]) or 0

                def on_progress(received, _t):
                    pct = int(received * 100 / total) if total > 0 else 0
                    self._worker.progress.emit(op_id, pct)

                gopro_mtp.download_stream(clip, dest, on_progress, check_cancel)
                return str(dest)

            return self._mtp_op_run(work)

        self._worker.submit(op_id, _run)

    def _play_pause(self):
        if self.player.playbackState() == self.player.PlaybackState.PlayingState:
            self.player.pause()
            return
        if self._cur_mtp is not None:
            self._play_mtp_video(self._cur_mtp)
            return
        self.player.play()

    def _stop_player(self):
        self.player.stop()
        self.player_status.setText("Fermo")

    def _start_import(self):
        selected = self.file_list.selectedItems()
        if not selected:
            self.player_status.setText("Seleziona almeno un clip")
            return
        dest_root = self.dest_input.text().strip()
        if not dest_root or not os.path.isdir(dest_root):
            QMessageBox.warning(self, "Destinazione", "Scegli una cartella di destinazione valida.")
            return
        now = datetime.now()
        target = Path(dest_root) / f"GOPRO_{now.strftime('%Y%m%d_%H%M')}"
        target.mkdir(parents=True, exist_ok=True)
        self._last_import_dir = str(target)
        self._last_import_grouped = self.group_check.isChecked()
        overwrite = self.overwrite_check.isChecked()

        self.import_btn.setEnabled(False)
        self.cancel_btn.setEnabled(True)
        self._cancel = False
        self.progress.setValue(0)
        self._import_start = time.time()
        self._import_target_name = target.name
        self._import_dest_root = dest_root
        self._import_total_bytes = 0
        for sel in selected:
            data = sel.data(Qt.ItemDataRole.UserRole)
            if self.mode == "wifi":
                _folder, name = json.loads(data)
                self._import_total_bytes += sum(m[2] for m in self._media if m[1] == name)
            elif isinstance(data, str) and data.startswith("{"):
                self._import_total_bytes += json.loads(data)["size"]
            else:
                self._import_total_bytes += Path(data).stat().st_size

        if self.mode == "wifi":
            try:
                copied, skipped = self._import_wifi(selected, target, overwrite)
            except Exception as e:
                self.progress_status.setText(f"ERRORE: {e}")
            self.import_btn.setEnabled(True)
            self.cancel_btn.setEnabled(False)
            self._cancel = False
            elapsed = time.time() - self._import_start
            if copied + skipped > 0:
                self._finish_import_summary(
                    copied, skipped, self._import_total_bytes, elapsed,
                    self._import_target_name, self._import_dest_root,
                )
        else:
            self._import_usb_async(selected, target, overwrite)

    def _finish_import_summary(self, copied, skipped, total_bytes, elapsed, target_name, dest_root):
        gb = total_bytes / (1024 ** 3)
        rate = gb / elapsed * 3600 if elapsed > 0 else 0
        self.progress_status.setText(
            f"Fatto: {copied} copiati, {skipped} saltati — {gb:.2f} GB in "
            f"{elapsed:.0f}s ({rate:.1f} GB/h) → {target_name}"
        )
        self.open_single_btn.setEnabled(True)
        self.open_single_btn.setText(
            "Apri in Batch (montaggio per giorno)"
            if self._last_import_grouped
            else "Apri in Montaggio singolo"
        )
        save_state(gopro_import_dir=dest_root)

    def _import_usb_async(self, selected, target: Path, overwrite: bool):
        if self._worker is None:
            self.progress_status.setText("ERRORE: MTP non disponibile (comtypes mancante)")
            self.import_btn.setEnabled(True)
            self.cancel_btn.setEnabled(False)
            return
        op_id = f"import:{datetime.now().strftime('%H%M%S%f')}"
        self._import_op_id = op_id
        mtp_items = []
        local_files = []
        for it in selected:
            data = it.data(Qt.ItemDataRole.UserRole)
            if isinstance(data, str) and data.startswith("{"):
                mtp_items.append(json.loads(data))
            else:
                local_files.append(Path(data))
        total_bytes = self._import_total_bytes

        def _run(check_cancel):
            def work(dev, children):
                from autoclip.ingest import gopro_mtp

                copied = 0
                skipped = 0
                done = 0
                for f in local_files:
                    if check_cancel():
                        return ("cancelled", copied, skipped)
                    dest = target / f.name
                    if dest.exists() and not overwrite:
                        skipped += 1
                        continue
                    self._worker.progress.emit(op_id, ("copy", f.name))
                    with open(f, "rb") as fsrc, open(dest, "wb") as fdst:
                        while True:
                            chunk = fsrc.read(1024 * 1024)
                            if not chunk:
                                break
                            fdst.write(chunk)
                            done += len(chunk)
                            if total_bytes > 0:
                                self._worker.progress.emit(op_id, int(done * 100 / total_bytes))
                            if check_cancel():
                                fdst.close()
                                dest.unlink(missing_ok=True)
                                return ("cancelled", copied, skipped)
                    copied += 1

                for v in mtp_items:
                    if check_cancel():
                        return ("cancelled", copied, skipped)
                    if self.group_check.isChecked() and v.get("date"):
                        dest = target / v["date"] / v["name"]
                        dest.parent.mkdir(parents=True, exist_ok=True)
                    else:
                        dest = target / v["name"]
                    if dest.exists() and not overwrite:
                        skipped += 1
                        continue
                    self._worker.progress.emit(op_id, ("copy", v["name"]))
                    clip = gopro_mtp.get_clip(dev, v["relpath"], children)
                    start = done

                    def on_progress(received, _t):
                        if total_bytes > 0:
                            self._worker.progress.emit(
                                op_id, int((start + received) * 100 / total_bytes)
                            )

                    try:
                        gopro_mtp.download_stream(clip, dest, on_progress, check_cancel)
                    except RuntimeError as e:
                        dest.unlink(missing_ok=True)
                        if "annullato" in str(e):
                            return ("cancelled", copied, skipped)
                        raise RuntimeError(f"{v['name']}: {e}")
                    done += v["size"]
                    copied += 1
                return ("ok", copied, skipped)

            return self._mtp_op_run(work)

        self._worker.submit(op_id, _run)

    def _import_wifi(self, selected, target: Path, overwrite: bool):
        if self._gopro is None:
            raise RuntimeError("GoPro Wi-Fi non connessa: fai prima la ricerca")
        items = [json.loads(it.data(Qt.ItemDataRole.UserRole)) for it in selected]
        copied = 0
        skipped = 0
        total = len(items)
        for i, (folder, name) in enumerate(items, 1):
            if self._cancel:
                break
            dest = target / name
            if dest.exists() and not overwrite:
                skipped += 1
                continue
            self.progress_status.setText(f"[{i}/{total}] Download {name} ...")
            self.progress.setValue(int(i * 100 / total))
            QApplication.processEvents()
            self._gopro.downloadMedia(folder, name, str(dest))
            copied += 1
        return copied, skipped

    def _cancel_import(self):
        self._cancel = True
        if self._worker is not None and self._import_op_id:
            self._worker.cancel(self._import_op_id)

    def closeEvent(self, event):
        if self._worker is not None:
            if self._import_op_id:
                self._worker.cancel(self._import_op_id)
            self._worker.stop()
            # Wait long enough for the in-flight COM call (fast since the
            # children-map lookup: <1 s; downloads abort via cancel) —
            # deleting the thread while it is inside a COM call crashes
            # the process.
            if not self._worker.wait(15000):
                self._worker.terminate()
                self._worker.wait(3000)
            self._mtp_reset_session()
        super().closeEvent(event)

    def _open_single(self):
        if not self._last_import_dir:
            return
        if self._last_import_grouped:
            self.main.batch_tab.folder_input.setText(self._last_import_dir)
            self.main.batch_tab._on_folder_change()
            self.main.tabs.setCurrentWidget(self.main.batch_tab)
        else:
            self.main.single_tab.folder_input.setText(self._last_import_dir)
            self.main.single_tab._on_folder_change()
            self.main.tabs.setCurrentWidget(self.main.single_tab)
        self.close()


class HelpWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Guida utente — AutoClip")
        self.resize(860, 700)
        self.setStyleSheet("background: #1e1e2e;")

        layout = QVBoxLayout(self)
        self.text = QTextBrowser()
        self.text.setOpenExternalLinks(True)
        guide = Path(__file__).resolve().parent.parent / "docs" / "guida_utente.md"
        if guide.exists():
            self.text.setHtml(markdown_to_html(guide.read_text(encoding="utf-8")))
        else:
            self.text.setHtml("<p>Guida non trovata: <code>docs/guida_utente.md</code></p>")
        self.text.setStyleSheet("background: #1e1e2e; color: #cdd6f4; border: none;")
        layout.addWidget(self.text)

        close_btn = QPushButton("Chiudi")
        close_btn.setObjectName("primary")
        close_btn.clicked.connect(self.close)
        layout.addWidget(close_btn, alignment=Qt.AlignmentFlag.AlignRight)


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("AutoClip")
        self.resize(1100, 750)
        self.setStyleSheet(
            STYLE
            + f'QComboBox::down-arrow {{ image: url("{_arrow_png_path().replace(os.sep, "/")}"); width: 14px; height: 14px; }}'
        )
        self.video_player = None
        self.help_window = None
        self.gopro_usb_window = None
        self.gopro_wifi_window = None

        toolbar = QToolBar()
        toolbar.setMovable(False)
        help_action = QAction("Aiuto (?)", self)
        help_action.setToolTip("Apri la guida utente (F1)")
        help_action.setShortcut(QKeySequence("F1"))
        help_action.triggered.connect(self._open_help)
        toolbar.addAction(help_action)

        import_btn = QToolButton()
        import_btn.setText("Importa")
        import_btn.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        import_menu = QMenu(import_btn)
        usb_action = import_menu.addAction("Da GoPro — USB")
        usb_action.triggered.connect(lambda: self._open_gopro_import("usb"))
        wifi_action = import_menu.addAction("Da GoPro — Wi-Fi")
        wifi_action.triggered.connect(lambda: self._open_gopro_import("wifi"))
        import_btn.setMenu(import_menu)
        toolbar.addWidget(import_btn)
        self.addToolBar(toolbar)

        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setContentsMargins(12, 12, 12, 12)

        title = QLabel("AutoClip — Generatore montaggi automatici")
        title.setStyleSheet("font-size: 18px; font-weight: bold; color: #89b4fa; padding: 4px 0;")
        layout.addWidget(title)

        self.tabs = QTabWidget()
        self.single_tab = SingleTab(self)
        self.batch_tab = BatchTab(self)
        self.export_tab = ExportTab(self)
        self.tabs.addTab(self.single_tab, "Montaggio singolo")
        self.tabs.addTab(self.batch_tab, "Batch (multi-cartella)")
        self.tabs.addTab(self.export_tab, "Esporta social")
        layout.addWidget(self.tabs)
        self.tabs.currentChanged.connect(self._sync_blur_settings)

        self.video_container = QWidget()
        self.video_container.setMinimumHeight(0)
        layout.addWidget(self.video_container)

        QTimer.singleShot(500, self._check_resume)

    def _sync_blur_settings(self, index: int):
        w = self.tabs.widget(index)
        if hasattr(w, "blur_group"):
            w.blur_group.restore()
        if hasattr(w, "traffic_hint_check"):
            w.traffic_hint_check.setChecked(
                bool(load_state().get("traffic_hint", False))
            )
        if hasattr(w, "music_volume_slider"):
            pct = music_volume_percent_from_state()
            w.music_volume_slider.blockSignals(True)
            w.music_volume_slider.setValue(pct)
            w.music_volume_slider.blockSignals(False)
            w.music_volume_label.setText(f"{pct}%")

    def _open_help(self):
        if self.help_window is None:
            self.help_window = HelpWindow()
        self.help_window.show()
        self.help_window.raise_()
        self.help_window.activateWindow()

    def _open_gopro_import(self, mode="usb"):
        key = ("wifi" if mode == "wifi" else "usb")
        window = getattr(self, f"gopro_{key}_window", None)
        if window is None:
            window = GoProImportWindow(self, mode)
            setattr(self, f"gopro_{key}_window", window)
        window.show()
        window.raise_()
        window.activateWindow()

    def _check_resume(self):
        state = RunningState.load()
        if not state:
            return
        if not RunningState.is_alive(state["pid"]):
            RunningState.clear()
            return
        reply = QMessageBox.question(
            self, "Processo in esecuzione",
            f"Trovato un processo ancora attivo (PID {state['pid']}, "
            f"avviato {format_elapsed(time.time() - state['start_time'])} fa).\n\n"
            f"Output: {Path(state['output_path']).name}\n\n"
            "Riprendere il monitoraggio?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if reply == QMessageBox.StandardButton.Yes:
            current_tab = self.single_tab if "montage" in state["output_path"] else self.batch_tab
            self.tabs.setCurrentWidget(current_tab)
            current_tab.resume(state)


def main():
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    window = MainWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
