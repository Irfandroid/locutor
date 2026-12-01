import ctypes
import sys
from pathlib import Path

from PySide6.QtCore import QProcess, Qt, QTimer
from PySide6.QtGui import QFont, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QAbstractItemView, QApplication, QCheckBox, QComboBox, QDialog,
    QDialogButtonBox, QFileDialog, QFormLayout, QHBoxLayout, QHeaderView,
    QLabel, QLineEdit, QMainWindow, QMessageBox, QPlainTextEdit, QPushButton,
    QSpinBox, QSplitter, QStackedWidget, QStatusBar, QTableWidget,
    QTableWidgetItem, QToolBar, QVBoxLayout, QWidget,
)

from .. import __version__, config, db, export, hardware, media
from ..transcribe import is_cached, model_cache_percent
from ..worker import run_job  # noqa: F401  (kept for headless imports)
from . import theme

ROOT = Path(__file__).resolve().parents[2]
AUDIO_FILTER = (
    "Audio/Video (*.mp3 *.m4a *.wav *.flac *.ogg *.opus *.mp4 *.mkv *.mov *.webm);;"
    "All files (*)"
)
AUDIO_SUFFIXES = {".mp3", ".m4a", ".wav", ".flac", ".ogg", ".opus",
                  ".mp4", ".mkv", ".mov", ".webm"}
ES_CONTINUOUS = 0x80000000
ES_SYSTEM_REQUIRED = 0x00000001

STATUS_LABEL = {
    "queued": "menunggu",
    "preparing": "menyiapkan",
    "transcribing": "mentranskrip",
    "finalizing": "merapikan",
    "done": "selesai",
    "failed": "gagal",
}
MODEL_CHOICES = [
    ("auto", "Otomatis (ikut hardware)"),
    ("small", "Cepat — small"),
    ("medium", "Seimbang — medium"),
    ("large-v3-turbo", "Akurat — large-v3-turbo"),
]


def _keep_awake(on: bool) -> None:
    try:
        flags = ES_CONTINUOUS | (ES_SYSTEM_REQUIRED if on else 0)
        ctypes.windll.kernel32.SetThreadExecutionState(flags)
    except Exception:
        pass


class SettingsDialog(QDialog):
    def __init__(self, con):
        super().__init__()
        self.con = con
        self.setWindowTitle("Pengaturan")
        form = QFormLayout(self)

        self.model = QComboBox()
        for value, label in MODEL_CHOICES:
            self.model.addItem(label, value)
        index = self.model.findData(db.get_setting(con, "model"))
        self.model.setCurrentIndex(max(0, index))
        form.addRow("Model", self.model)

        self.threads = QSpinBox()
        self.threads.setRange(1, 32)
        self.threads.setValue(int(db.get_setting(con, "threads") or 3))
        form.addRow("CPU thread", self.threads)

        self.language = QComboBox()
        self.language.addItems(["auto", "id", "en"])
        self.language.setCurrentText(db.get_setting(con, "language"))
        form.addRow("Bahasa", self.language)

        out_row = QHBoxLayout()
        self.output = QLineEdit(db.get_setting(con, "output_dir"))
        browse = QPushButton("...")
        browse.clicked.connect(self._pick_dir)
        out_row.addWidget(self.output)
        out_row.addWidget(browse)
        form.addRow("Folder output", out_row)

        self.delete_audio = QCheckBox("Hapus file audio setelah selesai")
        self.delete_audio.setChecked(db.get_setting(con, "delete_audio") == "1")
        form.addRow(self.delete_audio)

        self.glossary = QPlainTextEdit("\n".join(db.glossary_terms(con)))
        self.glossary.setPlaceholderText("Satu istilah per baris, mis. Kubernetes, deploy, sprint")
        self.glossary.setFixedHeight(120)
        form.addRow("Glossary", self.glossary)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self._save)
        buttons.rejected.connect(self.reject)
        form.addRow(buttons)

    def _pick_dir(self):
        chosen = QFileDialog.getExistingDirectory(self, "Folder output", self.output.text())
        if chosen:
            self.output.setText(chosen)

    def _save(self):
        db.set_setting(self.con, "model", self.model.currentData())
        db.set_setting(self.con, "threads", str(self.threads.value()))
        db.set_setting(self.con, "language", self.language.currentText())
        db.set_setting(self.con, "output_dir", self.output.text().strip())
        db.set_setting(self.con, "delete_audio", "1" if self.delete_audio.isChecked() else "0")
        db.set_glossary(self.con, self.glossary.toPlainText().splitlines())
        self.accept()


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.con = db.connect()
        db.init(self.con)
        self.proc: QProcess | None = None
        self.running_job: int | None = None
        self.selected_job: int | None = None

        self.setWindowTitle(f"locutor {__version__} — transcript lokal")
        self.resize(1100, 760)
        self.setAcceptDrops(True)

        toolbar = QToolBar()
        self.addToolBar(toolbar)
        actions = [
            ("+ Tambah file", self.add_files, "Ctrl+O"),
            ("Mulai", self.start_next, "Ctrl+Return"),
            ("Batal", self.cancel_job, None),
            ("Retry", self.retry_job, None),
            ("Export ulang", self.export_selected, None),
            ("Pengaturan", self.open_settings, "Ctrl+,"),
            ("Deteksi hardware", self.refresh_hardware, None),
        ]
        for label, slot, shortcut in actions:
            action = toolbar.addAction(label)
            action.triggered.connect(slot)
            if shortcut:
                action.setShortcut(QKeySequence(shortcut))

        self.context = QLineEdit()
        self.context.setPlaceholderText("Konteks job (judul/agenda/nama) — dipakai untuk akurasi jargon")
        toolbar.addWidget(self.context)

        self.banner = QLabel()
        self.banner.setObjectName("banner")
        self.banner.setWordWrap(True)
        self.banner.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.banner.hide()

        splitter = QSplitter(Qt.Orientation.Vertical)
        self.jobs = QTableWidget(0, 6)
        self.jobs.setHorizontalHeaderLabels(["File", "Durasi", "Model", "Status", "Progress", "RTF"])
        self.jobs.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.jobs.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.jobs.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.jobs.setAlternatingRowColors(True)
        self.jobs.itemSelectionChanged.connect(self.load_segments)

        self.empty = QLabel(
            "Seret rekaman ke sini\n"
            "atau tekan Ctrl+O untuk memilih file\n\n"
            "mp3 · m4a · wav · mp4 · mkv — diproses lokal, tanpa upload"
        )
        self.empty.setObjectName("emptyState")
        self.empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.empty.setWordWrap(True)
        self.empty.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)

        self.jobs_stack = QStackedWidget()
        self.jobs_stack.addWidget(self.empty)
        self.jobs_stack.addWidget(self.jobs)
        splitter.addWidget(self.jobs_stack)

        transcript = QWidget()
        layout = QVBoxLayout(transcript)
        layout.setContentsMargins(0, 0, 0, 0)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Cari di transcript…")
        self.search.textChanged.connect(self.filter_segments)
        layout.addWidget(self.search)
        self.segments = QTableWidget(0, 3)
        self.segments.setHorizontalHeaderLabels(["Waktu", "Teks", "Lang"])
        self.segments.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.segments.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.segments.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.segments.setAlternatingRowColors(True)
        self.segments.itemChanged.connect(self.save_segment_edit)
        layout.addWidget(self.segments)
        splitter.addWidget(transcript)
        splitter.setSizes([260, 460])

        central = QWidget()
        central_layout = QVBoxLayout(central)
        central_layout.setContentsMargins(6, 6, 6, 0)
        central_layout.addWidget(self.banner)
        central_layout.addWidget(splitter)
        self.setCentralWidget(central)

        self.setStatusBar(QStatusBar())
        version = QLabel(f"v{__version__} · lokal")
        self.statusBar().addPermanentWidget(version)
        self.profile = None
        self.refresh_hardware()

        QShortcut(QKeySequence("Ctrl+F"), self, activated=self.search.setFocus)

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(800)

    # --- hardware -------------------------------------------------------
    def refresh_hardware(self):
        self.profile = hardware.probe()
        preset = hardware.choose_preset(self.profile)
        self.statusBar().showMessage(
            f"{hardware.describe(self.profile)}  |  preset: {preset['tier']} "
            f"({preset['model']}, {preset['device']}/{preset['compute_type']})"
        )

    def preset(self):
        return hardware.choose_preset(self.profile or hardware.probe())

    # --- drag & drop ----------------------------------------------------
    def dragEnterEvent(self, event):
        urls = event.mimeData().urls()
        if urls and any(Path(u.toLocalFile()).suffix.lower() in AUDIO_SUFFIXES for u in urls):
            event.acceptProposedAction()

    def dropEvent(self, event):
        names = [u.toLocalFile() for u in event.mimeData().urls() if u.isLocalFile()]
        if names:
            self.queue_files(names)
            event.acceptProposedAction()

    # --- job list -------------------------------------------------------
    def add_files(self):
        names, _ = QFileDialog.getOpenFileNames(self, "Pilih audio/video", "", AUDIO_FILTER)
        if names:
            self.queue_files(names)

    def queue_files(self, names):
        preset = self.preset()
        model = db.get_setting(self.con, "model") or "auto"
        if model == "auto":
            model = preset["model"]
        lang = db.get_setting(self.con, "language") or "auto"
        if not is_cached(model) and not hardware.disk_ok(self.profile, model):
            self.statusBar().showMessage(
                f"Disk tidak cukup untuk mengunduh model {model} "
                f"({hardware.REQUIRED_BYTES.get(model, 2000)} MB)", 10000)
            return
        added = 0
        for name in names:
            path = Path(name)
            try:
                info = media.probe(path)
            except Exception as exc:  # noqa: BLE001 - show the user, skip file
                self.statusBar().showMessage(f"{path.name}: {exc}", 8000)
                continue
            db.add_job(
                self.con, path, info["duration_ms"], model, preset["device"],
                preset["compute_type"], preset["preset"], preset["beam"],
                preset["batch"], lang, self.context.text().strip(),
            )
            added += 1
        self.context.clear()
        self.refresh_jobs()
        self.statusBar().showMessage(f"{added} file masuk antrean", 5000)

    def refresh_jobs(self):
        selected = self.selected_job
        jobs = db.list_jobs(self.con)
        self.jobs.blockSignals(True)
        self.jobs.setRowCount(len(jobs))
        for row, job in enumerate(jobs):
            done, total = db.chunk_counts(self.con, job["id"])
            values = [
                Path(job["path"]).name,
                f"{job['duration_ms'] / 1000:.0f}s" if job["duration_ms"] else "-",
                job["model"],
                STATUS_LABEL.get(job["status"], job["status"])
                + (" (CPU)" if job["downgraded"] else ""),
                self._progress_text(job, done, total),
                f"{job['rtf']:.2f}x" if job["rtf"] else "-",
            ]
            for col, value in enumerate(values):
                item = QTableWidgetItem(value)
                item.setData(Qt.ItemDataRole.UserRole, job["id"])
                if job["stage"]:
                    item.setToolTip(job["stage"])
                self.jobs.setItem(row, col, item)
            if job["id"] == selected:
                self.jobs.selectRow(row)
        self.jobs.blockSignals(False)
        self.jobs_stack.setCurrentIndex(0 if not jobs else 1)
        self._update_banner()

    def _progress_text(self, job, done: int, total: int) -> str:
        if job["status"] in ("preparing", "transcribing", "finalizing") \
                and not is_cached(job["model"]):
            return f"unduh model ±{model_cache_percent(job['model'])}%"
        if job["status"] == "queued":
            return "menunggu"
        if job["status"] == "done":
            return f"{done}/{total}" if total else "-"
        if not total:
            return job["stage"] or "-"
        text = f"{done}/{total}"
        if job["status"] in ("preparing", "transcribing"):
            text += self._eta(job, db.remaining_ms(self.con, job["id"]))
        return text

    def _update_banner(self):
        preset = self.preset()
        model = db.get_setting(self.con, "model") or "auto"
        if model == "auto":
            model = preset["model"]
        if is_cached(model):
            self.banner.hide()
            return
        size = hardware.REQUIRED_BYTES.get(model, 2000)
        self.banner.setText(
            f"Model {model} belum ada di disk (±{size} MB). Unduhan terjadi otomatis "
            "saat job pertama; butuh internet sekali, audio tetap lokal."
        )
        self.banner.show()

    def _eta(self, job, remaining_ms: int) -> str:
        """ETA from measured RTF for this device+model, not a hardcoded guess."""
        rtf = job["rtf"] or db.median_rtf(self.con, job["device"], job["model"],
                                          job["compute_type"])
        if not rtf or remaining_ms <= 0:
            return ""
        seconds = remaining_ms / 1000 * rtf
        minutes = int(seconds // 60)
        if minutes < 60:
            return f" · ~{max(1, minutes)}m"
        return f" · ~{minutes // 60}h{minutes % 60:02d}m"

    def load_segments(self):
        rows = self.jobs.selectionModel().selectedRows()
        if not rows:
            return
        job_id = self.jobs.item(rows[0].row(), 0).data(Qt.ItemDataRole.UserRole)
        if job_id == self.selected_job:
            return
        self.selected_job = job_id
        mono = QFont("Consolas", 9)
        self.segments.blockSignals(True)
        segs = db.segments(self.con, job_id)
        self.segments.setRowCount(len(segs))
        for row, seg in enumerate(segs):
            time_item = QTableWidgetItem(
                f"{export.clock_ts(seg['start_ms'])}–{export.clock_ts(seg['end_ms'])}"
            )
            time_item.setFont(mono)
            time_item.setFlags(time_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            time_item.setData(Qt.ItemDataRole.UserRole, seg["idx"])
            text_item = QTableWidgetItem(seg["text"])
            lang_item = QTableWidgetItem(seg["lang"] or "")
            lang_item.setFlags(lang_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            if seg["flagged"]:
                text_item.setToolTip("Keyakinan model rendah — periksa bagian ini")
            self.segments.setItem(row, 0, time_item)
            self.segments.setItem(row, 1, text_item)
            self.segments.setItem(row, 2, lang_item)
        self.segments.blockSignals(False)
        self.filter_segments(self.search.text())

    def filter_segments(self, needle: str):
        needle = needle.lower().strip()
        for row in range(self.segments.rowCount()):
            text_item = self.segments.item(row, 1)
            match = not needle or (text_item and needle in text_item.text().lower())
            self.segments.setRowHidden(row, not match)

    def save_segment_edit(self, item: QTableWidgetItem):
        if item.column() != 1 or self.selected_job is None:
            return
        idx = self.segments.item(item.row(), 0).data(Qt.ItemDataRole.UserRole)
        db.update_segment_text(self.con, self.selected_job, idx, item.text())

    # --- worker ---------------------------------------------------------
    def start_next(self, quiet=False):
        if self.proc and self.proc.state() != QProcess.ProcessState.NotRunning:
            return
        job = db.next_queued(self.con)
        if job is None:
            if not quiet:
                self.statusBar().showMessage("Tidak ada job di antrean", 5000)
            return
        self.proc = QProcess(self)
        if getattr(sys, "frozen", False):
            program, args = sys.executable, ["--worker", "--job-id", str(job["id"])]
        else:
            program, args = sys.executable, ["-m", "app.worker", "--job-id", str(job["id"])]
        self.proc.setProgram(program)
        self.proc.setArguments(args)
        self.proc.setWorkingDirectory(str(ROOT))
        self.proc.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        self.proc.readyReadStandardOutput.connect(self._worker_output)
        self.proc.finished.connect(self._worker_finished)
        self.running_job = job["id"]
        _keep_awake(True)
        self.proc.start()
        self.statusBar().showMessage(f"Job #{job['id']} mulai", 5000)

    def _worker_output(self):
        if self.proc:
            text = bytes(self.proc.readAllStandardOutput()).decode(errors="replace").strip()
            if text:
                print(text, flush=True)

    def _worker_finished(self, code=0, _status=None):
        _keep_awake(False)
        job_id, self.running_job = self.running_job, None
        self.proc = None
        if job_id is not None:
            job = db.get_job(self.con, job_id)
            if code != 0 and job and job["status"] in (
                "queued", "preparing", "transcribing", "finalizing",
            ):
                # Worker died before it could record its own failure (import
                # error, hard kill): stop the tick loop from respawning it.
                db.update_job(self.con, job_id, status="failed",
                              error=f"worker exited with code {code}")
                job = db.get_job(self.con, job_id)
            if job and job["status"] == "failed" and job["error"] != "canceled":
                box = QMessageBox(self)
                box.setIcon(QMessageBox.Icon.Critical)
                box.setWindowTitle("Job gagal")
                box.setText(f"Job #{job_id} gagal. Audio tidak dihapus; perbaiki lalu Retry.")
                box.setDetailedText(job["error"] or "tanpa pesan")
                box.exec()
        self.tick()
        self.statusBar().showMessage("Worker selesai", 4000)

    def cancel_job(self):
        if not self.proc:
            job_id = self._selected_id()
            if job_id is not None and db.get_job(self.con, job_id)["status"] == "queued":
                db.update_job(self.con, job_id, status="failed", error="canceled")
                self.refresh_jobs()
                self.statusBar().showMessage(f"Job #{job_id} dibatalkan", 4000)
            else:
                self.statusBar().showMessage("Tidak ada job berjalan", 4000)
            return
        job_id = self._selected_id()
        running = self.proc
        self.proc = None
        running.kill()
        _keep_awake(False)
        if job_id is not None:
            db.update_job(self.con, job_id, status="failed", error="canceled")
        self.refresh_jobs()

    def _selected_id(self):
        rows = self.jobs.selectionModel().selectedRows()
        if rows:
            return self.jobs.item(rows[0].row(), 0).data(Qt.ItemDataRole.UserRole)
        return None

    def retry_job(self):
        job_id = self._selected_id()
        if job_id is None:
            return
        db.update_job(self.con, job_id, status="queued", error=None, stage="")
        self.refresh_jobs()
        self.statusBar().showMessage(f"Job #{job_id} masuk antrean ulang", 4000)

    def tick(self):
        self.refresh_jobs()
        if self.proc is None:
            self.start_next(quiet=True)

    # --- actions --------------------------------------------------------
    def export_selected(self):
        if self.selected_job is None:
            return
        job = db.get_job(self.con, self.selected_job)
        segs = db.segments(self.con, self.selected_job)
        if not segs:
            self.statusBar().showMessage("Transcript masih kosong", 4000)
            return
        out = db.get_setting(self.con, "output_dir") or str(config.DEFAULT_OUTPUT_DIR)
        written = export.write_exports(job, segs, out)
        self.statusBar().showMessage(f"{len(written)} file ditulis ke {out}", 8000)

    def open_settings(self):
        if SettingsDialog(self.con).exec():
            self.refresh_jobs()


def main() -> int:
    config.ensure_dirs()
    app = QApplication(sys.argv)
    app.setApplicationName("locutor")
    theme.apply(app)
    con = db.connect()
    db.init(con)
    db.fail_orphans(con)
    con.close()
    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
