"""Single entry point for source runs and the frozen exe.

Frozen worker mode matters: a one-folder PyInstaller build cannot run
`python -m app.worker`, so the UI spawns locutor.exe --worker --job-id N.
"""
import os
import sys
import traceback


def _run_worker() -> int:
    from app.worker import main

    return main()


def _run_selftest() -> int:
    marker = os.environ.get("LOCUTOR_SMOKE_MARK")
    try:
        from PySide6.QtCore import QTimer
        from PySide6.QtWidgets import QApplication

        from app.ui.main import MainWindow

        app = QApplication([])
        window = MainWindow()
        window.show()
        QTimer.singleShot(1500, app.quit)
        app.exec()
        if marker:
            with open(marker, "w", encoding="utf-8") as fh:
                fh.write("ui ok")
        return 0
    except Exception:
        if marker:
            with open(marker, "w", encoding="utf-8") as fh:
                fh.write("ui failed\n" + traceback.format_exc())
        return 1


def main() -> int:
    if "--worker" in sys.argv:
        sys.argv.remove("--worker")
        return _run_worker()
    if "--selftest" in sys.argv:
        return _run_selftest()
    from app.ui.main import main as ui_main

    return ui_main()


if __name__ == "__main__":
    sys.exit(main())
