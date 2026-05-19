"""Waveform and tier review widget."""

from __future__ import annotations

import sys
import wave
from array import array
from pathlib import Path

from PySide6.QtCore import QRectF, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QWidget

from alignment.models import AlignmentResult, PhoneInterval, WordInterval


class WaveformWidget(QWidget):
    """Compact waveform/ruler with draggable word and phone boundaries."""

    result_changed = Signal()

    def __init__(self) -> None:
        super().__init__()
        self.result: AlignmentResult | None = None
        self.peaks: list[float] = []
        self.drag_target: tuple[str, int, int | None, str] | None = None
        self.setMinimumHeight(230)
        self.setMouseTracking(True)

    def set_result(self, result: AlignmentResult | None) -> None:
        self.result = result
        self.peaks = _load_wav_peaks(result.audio_path) if result else []
        self.drag_target = None
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802 - Qt API name
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        painter.fillRect(self.rect(), QColor("#f8fafc"))

        width = max(1, self.width())
        height = max(1, self.height())
        wave_rect = QRectF(0, 0, width, height * 0.48)
        word_rect = QRectF(0, height * 0.50, width, height * 0.23)
        phone_rect = QRectF(0, height * 0.75, width, height * 0.22)

        self._draw_waveform(painter, wave_rect)
        if self.result:
            self._draw_tier(painter, word_rect, self.result.words, QColor("#dbeafe"), QColor("#1d4ed8"))
            self._draw_phone_tier(painter, phone_rect)
            self._draw_boundary_lines(painter, word_rect, phone_rect)
        painter.end()

    def mousePressEvent(self, event) -> None:  # noqa: N802 - Qt API name
        if not self.result or event.button() != Qt.LeftButton:
            return
        self.drag_target = self._find_nearest_boundary(event.position().x(), event.position().y())

    def mouseMoveEvent(self, event) -> None:  # noqa: N802 - Qt API name
        if not self.result or not self.drag_target:
            return
        new_ms = self._x_to_ms(event.position().x())
        self._apply_drag(new_ms)
        self.result_changed.emit()
        self.update()

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802 - Qt API name
        if self.drag_target:
            self.drag_target = None
            self.result_changed.emit()

    def _draw_waveform(self, painter: QPainter, rect: QRectF) -> None:
        painter.fillRect(rect, QColor("#eef2f7"))
        mid_y = rect.center().y()
        painter.setPen(QPen(QColor("#94a3b8"), 1))
        painter.drawLine(rect.left(), mid_y, rect.right(), mid_y)
        if not self.peaks:
            self._draw_ruler_ticks(painter, rect)
            return

        pen = QPen(QColor("#0f766e"), 1)
        painter.setPen(pen)
        available = max(1, int(rect.width()))
        step = max(1, len(self.peaks) // available)
        samples = self.peaks[::step][:available]
        for x, peak in enumerate(samples):
            amount = min(1.0, abs(peak))
            y = amount * (rect.height() * 0.45)
            painter.drawLine(rect.left() + x, mid_y - y, rect.left() + x, mid_y + y)
        self._draw_ruler_ticks(painter, rect)

    def _draw_ruler_ticks(self, painter: QPainter, rect: QRectF) -> None:
        if not self.result or self.result.duration_ms <= 0:
            return
        painter.setPen(QPen(QColor("#64748b"), 1))
        duration_s = max(1, int(round(self.result.duration_ms / 1000)))
        tick_count = min(12, duration_s + 1)
        for index in range(tick_count + 1):
            x = rect.left() + (rect.width() * index / max(1, tick_count))
            painter.drawLine(x, rect.bottom() - 8, x, rect.bottom())
            seconds = (self.result.duration_ms / 1000) * index / max(1, tick_count)
            painter.drawText(QRectF(x + 3, rect.bottom() - 22, 70, 18), Qt.AlignLeft | Qt.AlignVCenter, f"{seconds:.1f}s")

    def _draw_tier(self, painter: QPainter, rect: QRectF, words: list[WordInterval], fill: QColor, stroke: QColor) -> None:
        painter.fillRect(rect, QColor("#ffffff"))
        painter.setPen(QPen(QColor("#cbd5e1"), 1))
        painter.drawRect(rect)
        for word in words:
            segment = self._segment_rect(rect, word.start_ms, word.end_ms)
            painter.fillRect(segment, fill)
            painter.setPen(QPen(stroke, 1))
            painter.drawRect(segment)
            label = painter.fontMetrics().elidedText(word.text, Qt.ElideRight, max(4, int(segment.width()) - 8))
            painter.drawText(segment.adjusted(4, 0, -4, 0), Qt.AlignVCenter | Qt.AlignLeft, label)

    def _draw_phone_tier(self, painter: QPainter, rect: QRectF) -> None:
        if not self.result:
            return
        painter.fillRect(rect, QColor("#ffffff"))
        painter.setPen(QPen(QColor("#cbd5e1"), 1))
        painter.drawRect(rect)
        palette = [QColor("#dcfce7"), QColor("#fef3c7"), QColor("#fae8ff"), QColor("#e0f2fe")]
        for word_index, word in enumerate(self.result.words):
            for phone_index, phone in enumerate(word.phones):
                segment = self._segment_rect(rect, phone.start_ms, phone.end_ms)
                painter.fillRect(segment, palette[(word_index + phone_index) % len(palette)])
                painter.setPen(QPen(QColor("#475569"), 1))
                painter.drawRect(segment)
                if segment.width() > 18:
                    label = painter.fontMetrics().elidedText(phone.symbol, Qt.ElideRight, max(4, int(segment.width()) - 6))
                    painter.drawText(segment.adjusted(3, 0, -3, 0), Qt.AlignVCenter | Qt.AlignLeft, label)

    def _draw_boundary_lines(self, painter: QPainter, word_rect: QRectF, phone_rect: QRectF) -> None:
        if not self.result:
            return
        painter.setPen(QPen(QColor("#334155"), 1, Qt.DashLine))
        for word in self.result.words:
            for value in (word.start_ms, word.end_ms):
                x = self._ms_to_x(value)
                painter.drawLine(x, word_rect.top(), x, phone_rect.bottom())

    def _segment_rect(self, tier_rect: QRectF, start_ms: int, end_ms: int) -> QRectF:
        x1 = self._ms_to_x(start_ms)
        x2 = self._ms_to_x(end_ms)
        return QRectF(x1, tier_rect.top() + 4, max(1, x2 - x1), max(1, tier_rect.height() - 8))

    def _ms_to_x(self, ms: int) -> float:
        if not self.result or self.result.duration_ms <= 0:
            return 0.0
        return max(0.0, min(float(self.width()), (ms / self.result.duration_ms) * self.width()))

    def _x_to_ms(self, x: float) -> int:
        if not self.result or self.width() <= 0:
            return 0
        return int(round(max(0.0, min(float(self.width()), x)) / self.width() * self.result.duration_ms))

    def _find_nearest_boundary(self, x: float, y: float) -> tuple[str, int, int | None, str] | None:
        if not self.result:
            return None
        best: tuple[float, tuple[str, int, int | None, str]] | None = None
        for word_index, word in enumerate(self.result.words):
            for boundary in ("start", "end"):
                bx = self._ms_to_x(word.start_ms if boundary == "start" else word.end_ms)
                distance = abs(x - bx)
                if distance <= 8 and (best is None or distance < best[0]):
                    best = (distance, ("word", word_index, None, boundary))
            for phone_index, phone in enumerate(word.phones):
                for boundary in ("start", "end"):
                    bx = self._ms_to_x(phone.start_ms if boundary == "start" else phone.end_ms)
                    distance = abs(x - bx)
                    if distance <= 6 and y > self.height() * 0.70 and (best is None or distance < best[0]):
                        best = (distance, ("phone", word_index, phone_index, boundary))
        return best[1] if best else None

    def _apply_drag(self, new_ms: int) -> None:
        if not self.result or not self.drag_target:
            return
        kind, word_index, phone_index, boundary = self.drag_target
        if kind == "word":
            word = self.result.words[word_index]
            if boundary == "start":
                lower = self.result.words[word_index - 1].start_ms if word_index > 0 else 0
                upper = word.end_ms - 1
                word.start_ms = max(lower, min(upper, new_ms))
                if word_index > 0:
                    self.result.words[word_index - 1].end_ms = word.start_ms
            else:
                lower = word.start_ms + 1
                upper = self.result.words[word_index + 1].end_ms if word_index + 1 < len(self.result.words) else self.result.duration_ms
                word.end_ms = max(lower, min(upper, new_ms))
                if word_index + 1 < len(self.result.words):
                    self.result.words[word_index + 1].start_ms = word.end_ms
            _clamp_phones_to_word(word)
            return

        if phone_index is None:
            return
        word = self.result.words[word_index]
        phone = word.phones[phone_index]
        if boundary == "start":
            lower = word.phones[phone_index - 1].start_ms if phone_index > 0 else word.start_ms
            upper = phone.end_ms - 1
            phone.start_ms = max(lower, min(upper, new_ms))
            if phone_index > 0:
                word.phones[phone_index - 1].end_ms = phone.start_ms
        else:
            lower = phone.start_ms + 1
            upper = word.phones[phone_index + 1].end_ms if phone_index + 1 < len(word.phones) else word.end_ms
            phone.end_ms = max(lower, min(upper, new_ms))
            if phone_index + 1 < len(word.phones):
                word.phones[phone_index + 1].start_ms = phone.end_ms


def _clamp_phones_to_word(word: WordInterval) -> None:
    if not word.phones:
        return
    cursor = word.start_ms
    for index, phone in enumerate(word.phones):
        phone.start_ms = max(word.start_ms, min(word.end_ms, phone.start_ms))
        phone.end_ms = max(phone.start_ms + 1, min(word.end_ms, phone.end_ms))
        if phone.start_ms < cursor:
            phone.start_ms = cursor
        if index == len(word.phones) - 1:
            phone.end_ms = word.end_ms
        cursor = phone.end_ms


def _load_wav_peaks(path: Path) -> list[float]:
    if path.suffix.lower() != ".wav":
        return []
    try:
        with wave.open(str(path), "rb") as handle:
            channels = max(1, handle.getnchannels())
            sample_width = handle.getsampwidth()
            frame_count = handle.getnframes()
            raw = handle.readframes(frame_count)
    except Exception:
        return []

    if sample_width == 1:
        values = [((byte - 128) / 128.0) for byte in raw[::channels]]
    elif sample_width == 2:
        values_array = array("h")
        values_array.frombytes(raw)
        if sys.byteorder != "little":
            values_array.byteswap()
        values = [sample / 32768.0 for sample in values_array[::channels]]
    elif sample_width == 4:
        values_array = array("i")
        values_array.frombytes(raw)
        if sys.byteorder != "little":
            values_array.byteswap()
        values = [sample / 2147483648.0 for sample in values_array[::channels]]
    else:
        return []

    if not values:
        return []
    target = 1800
    step = max(1, len(values) // target)
    peaks: list[float] = []
    for index in range(0, len(values), step):
        chunk = values[index : index + step]
        if chunk:
            peaks.append(max(chunk, key=abs))
    return peaks

