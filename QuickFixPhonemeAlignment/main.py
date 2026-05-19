"""Application entry point for QuickFixPhonemeAlignment."""

from __future__ import annotations

import sys

from PySide6.QtWidgets import QApplication

from ui.alignment_window import AlignmentWindow


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("QuickFixPhonemeAlignment")
    window = AlignmentWindow()
    window.resize(1320, 820)
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())

