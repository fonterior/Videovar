# MenuTitle: VideoVar — Variable Font Animation
# Version: 0.1.0-preview
# SPDX-License-Identifier: MIT
"""VideoVar for FontLab 9 — first integration prototype.

This preview deliberately does not modify the source font. It reads the axes of
FontLab's current font, lets the user set axis values and save timed keyframes,
interpolates those values, and can run a small test export through
imageio-ffmpeg when that optional backend is installed.

The actual font compositor, multi-layer renderer and final animation export are
not implemented in this preview yet. Those will be connected after checking the
FontLab drawing/rendering path on both Windows and macOS.
"""

from __future__ import annotations

import json
import math
import os
import platform
import subprocess
import sys
import traceback
from typing import Any


APP_TITLE = "VideoVar"
APP_VERSION = "0.2.0-preview"
STATE_KEY = "_fonterior_videovar_window"
PROJECT_SCHEMA = "fonterior.videovar.project"
PROJECT_VERSION = 1


def _read(obj: Any, name: str, default: Any = None) -> Any:
    """Read a PythonQt/FontLab property, accepting either property or method."""
    try:
        value = getattr(obj, name)
    except Exception:
        return default
    try:
        return value() if callable(value) else value
    except Exception:
        return default


def _as_float(value: Any, default: float = 0.0) -> float:
    try:
        result = float(value)
        return result if math.isfinite(result) else default
    except (TypeError, ValueError, OverflowError):
        return default


def _font_axes(font: Any) -> list[dict[str, Any]]:
    """Return a plain-Python snapshot of the current font's design axes."""
    result: list[dict[str, Any]] = []
    for axis in list(_read(font, "axes", []) or []):
        tag = str(_read(axis, "tag", "") or "").strip()
        if not tag:
            continue
        name = str(_read(axis, "name", tag) or tag)
        minimum = _as_float(_read(axis, "minimal", 0.0))
        default = _as_float(_read(axis, "default", minimum), minimum)
        maximum = _as_float(_read(axis, "maximum", default), default)
        if maximum < minimum:
            minimum, maximum = maximum, minimum
        default = min(max(default, minimum), maximum)
        short_name = str(_read(axis, "shortName", tag) or tag).strip()
        result.append(
            {
                "tag": tag,
                "short": short_name,
                "name": name,
                "min": minimum,
                "default": default,
                "max": maximum,
            }
        )
    return result


def interpolate_keyframes(
    keyframes: list[dict[str, Any]],
    time_seconds: float,
    defaults: dict[str, float],
) -> dict[str, float]:
    """Linearly interpolate axis values between sorted keyframes."""
    if not keyframes:
        return dict(defaults)

    frames = sorted(keyframes, key=lambda item: _as_float(item.get("time", 0.0)))
    t = _as_float(time_seconds)

    if t <= _as_float(frames[0].get("time", 0.0)):
        values = dict(defaults)
        values.update(frames[0].get("axes", {}))
        return {tag: _as_float(values.get(tag), default) for tag, default in defaults.items()}

    if t >= _as_float(frames[-1].get("time", 0.0)):
        values = dict(defaults)
        values.update(frames[-1].get("axes", {}))
        return {tag: _as_float(values.get(tag), default) for tag, default in defaults.items()}

    left = frames[0]
    right = frames[-1]
    for index in range(len(frames) - 1):
        if _as_float(frames[index].get("time", 0.0)) <= t <= _as_float(
            frames[index + 1].get("time", 0.0)
        ):
            left, right = frames[index], frames[index + 1]
            break

    t0 = _as_float(left.get("time", 0.0))
    t1 = _as_float(right.get("time", 0.0))
    factor = 0.0 if abs(t1 - t0) < 1e-9 else (t - t0) / (t1 - t0)
    left_values = dict(defaults)
    left_values.update(left.get("axes", {}))
    right_values = dict(defaults)
    right_values.update(right.get("axes", {}))

    output: dict[str, float] = {}
    for tag, default in defaults.items():
        a = _as_float(left_values.get(tag), default)
        b = _as_float(right_values.get(tag), default)
        output[tag] = a + (b - a) * factor
    return output


def _node_is_on_curve(node: Any) -> bool:
    """Use FontLab's explicit node predicate; fall back to its node type label."""
    predicate = _read(node, "isOn", None)
    if predicate is not None:
        return bool(predicate)
    node_type = str(_read(node, "type", "")).strip().lower()
    return node_type in ("on", "curve", "1", "flnode::nodetype::on")


def _node_xy(node: Any) -> tuple[float, float]:
    return (_as_float(_read(node, "x", 0.0)), _as_float(_read(node, "y", 0.0)))


def _contour_to_qpath(gui: Any, contour: Any) -> Any:
    """Convert FontLab on/off-curve nodes to a Qt path."""
    path = gui.QPainterPath()
    nodes = list(_read(contour, "nodes", []) or [])
    if len(nodes) < 2:
        return path

    on_indices = [index for index, node in enumerate(nodes) if _node_is_on_curve(node)]
    if not on_indices:
        return path

    closed = bool(_read(contour, "closed", False))
    first_xy = _node_xy(nodes[on_indices[0]])
    path.moveTo(first_xy[0], first_xy[1])

    segment_count = len(on_indices) if closed else max(0, len(on_indices) - 1)
    for segment_index in range(segment_count):
        start_index = on_indices[segment_index]
        end_index = on_indices[(segment_index + 1) % len(on_indices)]
        handles = []
        cursor = (start_index + 1) % len(nodes)
        while cursor != end_index:
            if not _node_is_on_curve(nodes[cursor]):
                handles.append(_node_xy(nodes[cursor]))
            cursor = (cursor + 1) % len(nodes)
            if not closed and cursor == 0:
                break

        end_xy = _node_xy(nodes[end_index])
        if not handles:
            path.lineTo(end_xy[0], end_xy[1])
        elif len(handles) == 1:
            control = handles[0]
            path.quadTo(control[0], control[1], end_xy[0], end_xy[1])
        elif len(handles) == 2:
            c1, c2 = handles
            path.cubicTo(c1[0], c1[1], c2[0], c2[1], end_xy[0], end_xy[1])
        else:
            # Consecutive TrueType off-curves imply on-curve midpoints.
            for handle_index in range(len(handles) - 1):
                control = handles[handle_index]
                following = handles[handle_index + 1]
                implied = ((control[0] + following[0]) / 2.0,
                           (control[1] + following[1]) / 2.0)
                path.quadTo(control[0], control[1], implied[0], implied[1])
            last_control = handles[-1]
            path.quadTo(last_control[0], last_control[1], end_xy[0], end_xy[1])

    if closed:
        path.closeSubpath()
    return path


def _layer_outline_path(gui: Any, layer: Any) -> Any:
    """Combine layer contours with non-zero winding fill, preserving counters."""
    combined = gui.QPainterPath()
    winding = getattr(gui.QPainterPath, "WindingFill", None)
    if winding is not None:
        combined.setFillRule(winding)
    contours = _read(layer, "getContours", [])
    for contour in list(contours or []):
        combined.addPath(_contour_to_qpath(gui, contour))
    return combined


def _safe_file_dialog_path(result: Any) -> str:
    """Normalize Qt/PythonQt file-dialog return values."""
    if isinstance(result, (tuple, list)):
        result = result[0] if result else ""
    return str(result or "").strip()


def _make_test_frame(width: int, height: int, frame_index: int, frame_count: int) -> bytes:
    """Create an RGB test frame without Pillow or NumPy."""
    data = bytearray(width * height * 3)
    phase = int(255 * frame_index / max(1, frame_count - 1))
    offset = 0
    for y in range(height):
        green = (y * 255) // max(1, height - 1)
        for x in range(width):
            red = (x * 255 // max(1, width - 1) + phase) & 255
            blue = (phase * 2 + x // 2 + y // 2) & 255
            data[offset] = red
            data[offset + 1] = green
            data[offset + 2] = blue
            offset += 3
    return bytes(data)


def _probe_video_backend() -> dict[str, Any]:
    """Find imageio-ffmpeg and ask its FFmpeg binary which encoders it has."""
    try:
        import imageio_ffmpeg
    except Exception as error:
        return {"available": False, "reason": "imageio-ffmpeg is not installed", "error": str(error)}

    try:
        executable = imageio_ffmpeg.get_ffmpeg_exe()
        version = imageio_ffmpeg.get_ffmpeg_version()
        process = subprocess.run(
            [executable, "-hide_banner", "-encoders"],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            universal_newlines=True,
            timeout=15,
            check=False,
        )
        output = process.stdout or ""
        encoders = set()
        for line in output.splitlines():
            parts = line.strip().split()
            if len(parts) >= 2 and parts[0].startswith("V"):
                encoders.add(parts[1])
        return {
            "available": process.returncode == 0,
            "executable": executable,
            "version": version,
            "encoders": encoders,
            "error": "" if process.returncode == 0 else output[-2000:],
        }
    except Exception as error:
        return {"available": False, "reason": "FFmpeg probe failed", "error": str(error)}


class VideoVarWindow:
    """Modeless PythonQt window. FontLab owns the QApplication and event loop."""

    def __init__(self, font: Any, qt_core: Any, qt_gui: Any) -> None:
        self.core = qt_core
        self.gui = qt_gui
        self.font = font
        try:
            import fontlab as fl
            self.package = fl.flPackage(font)
        except Exception:
            self.package = font
        self.font_name = str(_read(font, "fontName", "Current Font") or "Current Font")
        self.axes = _font_axes(self.package)
        self.defaults = {axis["tag"]: axis["default"] for axis in self.axes}
        self.keyframes: list[dict[str, Any]] = []
        self.axis_boxes: dict[str, Any] = {}
        self._updating_controls = False
        self._backend_info: dict[str, Any] = {}

        self.window = qt_gui.QDialog(None, qt_core.Qt.Window)
        self.window.setWindowTitle(f"{APP_TITLE} — FontLab 9")
        self.window.setAttribute(qt_core.Qt.WA_DeleteOnClose, True)
        self.window.setAttribute(qt_core.Qt.WA_QuitOnClose, False)
        self.window.resize(720, 720)

        root = qt_gui.QVBoxLayout(self.window)

        heading = qt_gui.QLabel(f"<b>{APP_TITLE}</b> <span style='color:#888'>v{APP_VERSION}</span>")
        root.addWidget(heading)
        self.font_label = qt_gui.QLabel(f"Font: {self.font_name}")
        self.font_label.setWordWrap(True)
        root.addWidget(self.font_label)

        self.notice_label = qt_gui.QLabel(
            "Preview stage: axis animation and project data. The source font is not modified."
        )
        self.notice_label.setWordWrap(True)
        root.addWidget(self.notice_label)

        text_group = qt_gui.QGroupBox("Text")
        text_layout = qt_gui.QVBoxLayout(text_group)
        self.text_edit = qt_gui.QPlainTextEdit()
        self.text_edit.setPlainText("VideoVar")
        self.text_edit.setMaximumHeight(72)
        text_layout.addWidget(self.text_edit)
        root.addWidget(text_group)

        axis_group = qt_gui.QGroupBox("Variable font axes")
        axis_group_layout = qt_gui.QVBoxLayout(axis_group)
        self.axis_scroll = qt_gui.QScrollArea()
        self.axis_scroll.setWidgetResizable(True)
        axis_content = qt_gui.QWidget()
        self.axis_layout = qt_gui.QGridLayout(axis_content)
        self.axis_layout.setColumnStretch(1, 1)
        self.axis_scroll.setWidget(axis_content)
        axis_group_layout.addWidget(self.axis_scroll)
        root.addWidget(axis_group, 2)
        self._build_axis_controls()

        settings_group = qt_gui.QGroupBox("Animation settings")
        settings_layout = qt_gui.QGridLayout(settings_group)
        self.duration_spin = self._double_spin(0.1, 600.0, 5.0, 2)
        self.fps_spin = self._int_spin(1, 120, 30)
        self.width_spin = self._int_spin(64, 8192, 800)
        self.height_spin = self._int_spin(64, 8192, 600)
        self.font_size_spin = self._int_spin(12, 1000, 160)
        self.time_spin = self._double_spin(0.0, 600.0, 0.0, 3)
        settings_layout.addWidget(qt_gui.QLabel("Duration (s)"), 0, 0)
        settings_layout.addWidget(self.duration_spin, 0, 1)
        settings_layout.addWidget(qt_gui.QLabel("FPS"), 0, 2)
        settings_layout.addWidget(self.fps_spin, 0, 3)
        settings_layout.addWidget(qt_gui.QLabel("Width"), 1, 0)
        settings_layout.addWidget(self.width_spin, 1, 1)
        settings_layout.addWidget(qt_gui.QLabel("Height"), 1, 2)
        settings_layout.addWidget(self.height_spin, 1, 3)
        settings_layout.addWidget(qt_gui.QLabel("Time (s)"), 2, 0)
        settings_layout.addWidget(self.time_spin, 2, 1)
        settings_layout.addWidget(qt_gui.QLabel("Text size"), 2, 2)
        settings_layout.addWidget(self.font_size_spin, 2, 3)
        root.addWidget(settings_group)

        key_group = qt_gui.QGroupBox("Keyframes")
        key_layout = qt_gui.QVBoxLayout(key_group)
        self.key_list = qt_gui.QListWidget()
        self.key_list.setMaximumHeight(130)
        key_layout.addWidget(self.key_list)
        key_buttons = qt_gui.QHBoxLayout()
        self.add_key_button = qt_gui.QPushButton("Add / Update keyframe")
        self.add_key_button.setEnabled(bool(self.axes))
        self.delete_key_button = qt_gui.QPushButton("Delete selected")
        key_buttons.addWidget(self.add_key_button)
        key_buttons.addWidget(self.delete_key_button)
        key_layout.addLayout(key_buttons)
        root.addWidget(key_group)

        preview_group = qt_gui.QGroupBox("Live variable-font preview")
        preview_layout = qt_gui.QVBoxLayout(preview_group)
        self.preview_canvas = qt_gui.QLabel("Preparing font preview…")
        self.preview_canvas.setMinimumSize(640, 280)
        self.preview_canvas.setAlignment(qt_core.Qt.AlignCenter)
        self.preview_canvas.setWordWrap(True)
        preview_layout.addWidget(self.preview_canvas)
        self.preview_label = qt_gui.QLabel("")
        self.preview_label.setWordWrap(True)
        preview_layout.addWidget(self.preview_label)
        root.addWidget(preview_group)

        project_buttons = qt_gui.QHBoxLayout()
        self.save_project_button = qt_gui.QPushButton("Save project…")
        self.load_project_button = qt_gui.QPushButton("Open project…")
        self.refresh_font_button = qt_gui.QPushButton("Refresh font axes")
        project_buttons.addWidget(self.save_project_button)
        project_buttons.addWidget(self.load_project_button)
        project_buttons.addWidget(self.refresh_font_button)
        root.addLayout(project_buttons)

        backend_group = qt_gui.QGroupBox("Video export backend test")
        backend_layout = qt_gui.QVBoxLayout(backend_group)
        self.backend_label = qt_gui.QLabel("Checking imageio-ffmpeg…")
        self.backend_label.setWordWrap(True)
        backend_layout.addWidget(self.backend_label)
        backend_controls = qt_gui.QHBoxLayout()
        self.format_combo = qt_gui.QComboBox()
        self.format_combo.addItem("WebM / VP9", "webm")
        self.format_combo.addItem("MP4 / H.264", "mp4")
        self.test_export_button = qt_gui.QPushButton("Create test video…")
        backend_controls.addWidget(self.format_combo)
        backend_controls.addWidget(self.test_export_button)
        backend_layout.addLayout(backend_controls)
        root.addWidget(backend_group)

        self.status_label = qt_gui.QLabel("Ready")
        self.status_label.setWordWrap(True)
        root.addWidget(self.status_label)

        close_button = qt_gui.QPushButton("Close")
        close_row = qt_gui.QHBoxLayout()
        close_row.addStretch(1)
        close_row.addWidget(close_button)
        root.addLayout(close_row)

        self.duration_spin.valueChanged.connect(self._duration_changed)
        self.time_spin.valueChanged.connect(self._time_changed)
        self.font_size_spin.valueChanged.connect(lambda *args: self._update_interpolated_preview())
        self.text_edit.textChanged.connect(lambda *args: self._update_interpolated_preview())
        self.add_key_button.clicked.connect(lambda *args: self.add_keyframe())
        self.delete_key_button.clicked.connect(lambda *args: self.delete_selected_keyframe())
        self.key_list.itemDoubleClicked.connect(lambda item: self._select_keyframe(item))
        self.save_project_button.clicked.connect(lambda *args: self.save_project())
        self.load_project_button.clicked.connect(lambda *args: self.load_project())
        self.refresh_font_button.clicked.connect(lambda *args: self.refresh_font())
        self.test_export_button.clicked.connect(lambda *args: self.test_video_export())
        close_button.clicked.connect(lambda *args: self.window.close())

        if self.axes:
            self.keyframes.append({"time": 0.0, "axes": dict(self.defaults)})
        self._render_keyframes()
        self._update_interpolated_preview()
        self._refresh_backend_status()

    def _double_spin(self, minimum: float, maximum: float, value: float, decimals: int) -> Any:
        spin = self.gui.QDoubleSpinBox()
        spin.setRange(minimum, maximum)
        spin.setDecimals(decimals)
        spin.setValue(value)
        spin.setKeyboardTracking(False)
        return spin

    def _int_spin(self, minimum: int, maximum: int, value: int) -> Any:
        spin = self.gui.QSpinBox()
        spin.setRange(minimum, maximum)
        spin.setValue(value)
        return spin

    def _build_axis_controls(self) -> None:
        if not self.axes:
            label = self.gui.QLabel(
                "The current font has no design axes. Open a variable font and click Refresh font axes."
            )
            label.setWordWrap(True)
            self.axis_layout.addWidget(label, 0, 0, 1, 3)
            return

        for row, axis in enumerate(self.axes):
            tag = axis["tag"]
            title = self.gui.QLabel(f"{axis['name']}  [{tag}]")
            value = self._double_spin(axis["min"], axis["max"], axis["default"], 3)
            range_label = self.gui.QLabel(
                f"{axis['min']:g}  —  {axis['default']:g}  —  {axis['max']:g}"
            )
            value.valueChanged.connect(
                lambda new_value, axis_tag=tag: self._axis_changed(axis_tag, new_value)
            )
            self.axis_layout.addWidget(title, row, 0)
            self.axis_layout.addWidget(value, row, 1)
            self.axis_layout.addWidget(range_label, row, 2)
            self.axis_boxes[tag] = value

    def _current_axis_values(self) -> dict[str, float]:
        return {tag: _as_float(_read(box, "value", 0.0)) for tag, box in self.axis_boxes.items()}

    def _axis_changed(self, tag: str, value: float) -> None:
        if self._updating_controls:
            return
        self._update_interpolated_preview()

    def _duration_changed(self, value: float) -> None:
        self.time_spin.setMaximum(max(0.0, float(value)))
        self._render_keyframes()
        self._update_interpolated_preview()

    def _time_changed(self, value: float) -> None:
        if self._updating_controls:
            return
        values = interpolate_keyframes(self.keyframes, float(value), self.defaults)
        self._updating_controls = True
        try:
            for tag, box in self.axis_boxes.items():
                if tag in values:
                    box.setValue(values[tag])
        finally:
            self._updating_controls = False
        self._update_interpolated_preview(values)

    def _update_interpolated_preview(self, values: dict[str, float] | None = None) -> None:
        if values is None:
            values = self._current_axis_values()
        time_value = _as_float(_read(self.time_spin, "value", 0.0))
        if self.keyframes:
            values = interpolate_keyframes(self.keyframes, time_value, self.defaults)
        parts = [f"t = {time_value:.3f} s"]
        parts.extend(f"{tag} = {value:.3f}" for tag, value in values.items())
        self.preview_label.setText("\n".join(parts) if parts else "No variable axes detected.")
        try:
            message = self._render_text_preview(values)
            if message:
                self.status_label.setText(message)
        except Exception as error:
            self.preview_canvas.setPixmap(self.gui.QPixmap())
            self.preview_canvas.setText("Text preview unavailable:\n" + str(error))
            self.status_label.setText("Text preview unavailable: " + str(error))

    def _glyph_for_codepoint(self, codepoint: int) -> Any:
        finder = getattr(self.package, "findUnicode", None)
        if not callable(finder):
            raise RuntimeError("The current FontLab font does not expose findUnicode().")
        glyph = finder(codepoint)
        if glyph is None and codepoint != 0:
            glyph = finder(0)
        return glyph

    def _interpolated_glyph_layer(self, glyph: Any, location: Any) -> Any:
        interpolate = getattr(glyph, "interpolateInstance", None)
        if callable(interpolate):
            return interpolate(location, False)
        active_layer = _read(glyph, "activeLayer", None)
        if active_layer is not None:
            return active_layer
        layers = list(_read(glyph, "layers", []) or [])
        return layers[0] if layers else None

    def _render_text_preview(self, axis_values: dict[str, float]) -> str:
        """Render a simple Unicode text run from FontLab-interpolated outlines.

        Character-to-glyph mapping is supported here. Full OpenType shaping,
        ligatures, mark positioning and script-specific layout are later stages.
        """
        import fontlab as fl

        location_values = {}
        for axis in self.axes:
            short_name = axis.get("short") or axis["tag"]
            location_values[short_name] = _as_float(
                axis_values.get(axis["tag"], axis["default"]), axis["default"]
            )
        location = fl.flLocation(location_values)

        width, height = 640, 280
        image = self.gui.QImage(width, height, self.gui.QImage.Format_ARGB32)
        image.fill(self.gui.QColor("#FFFFFF"))

        painter = self.gui.QPainter(image)
        missing_count = 0
        try:
            painter.setRenderHint(self.gui.QPainter.Antialiasing, True)
            painter.setPen(self.core.Qt.NoPen)
            painter.setBrush(self.gui.QColor("#151515"))

            upm = max(1.0, _as_float(_read(self.package, "upm", 1000), 1000.0))
            source_text = str(self.text_edit.toPlainText() or "")
            lines = source_text.split("\n") or [""]
            glyph_cache = {}
            rendered_lines = []

            for line in lines:
                items = []
                cursor_x = 0.0
                for character in line:
                    if character == "\t":
                        cursor_x += upm * 2.0
                        continue
                    codepoint = ord(character)
                    if codepoint not in glyph_cache:
                        glyph = self._glyph_for_codepoint(codepoint)
                        if glyph is None:
                            glyph_cache[codepoint] = (None, upm * 0.5)
                            missing_count += 1
                        else:
                            layer = self._interpolated_glyph_layer(glyph, location)
                            if layer is None:
                                glyph_cache[codepoint] = (None, upm * 0.5)
                                missing_count += 1
                            else:
                                outline = _layer_outline_path(self.gui, layer)
                                advance = _as_float(
                                    _read(layer, "advanceWidth", _read(glyph, "advanceWidth", upm * 0.5)),
                                    upm * 0.5,
                                )
                                glyph_cache[codepoint] = (outline, advance)
                    outline, advance = glyph_cache[codepoint]
                    items.append((outline, cursor_x))
                    cursor_x += advance
                rendered_lines.append((items, cursor_x))

            max_line_width = max([item[1] for item in rendered_lines] or [upm])
            line_height = upm * 1.2
            block_height = upm + max(0, len(rendered_lines) - 1) * line_height
            requested_size = _as_float(_read(self.font_size_spin, "value", 160), 160.0)
            scale = min(
                requested_size / upm,
                (width - 56.0) / max(max_line_width, 1.0),
                (height - 40.0) / max(block_height, 1.0),
            )
            scale = max(0.001, scale)
            top = (height - block_height * scale) / 2.0

            for row, (items, line_width) in enumerate(rendered_lines):
                baseline_y = top + upm * scale + row * line_height * scale
                start_x = (width - line_width * scale) / 2.0
                for outline, glyph_x in items:
                    if outline is None:
                        continue
                    painter.save()
                    painter.translate(start_x + glyph_x * scale, baseline_y)
                    painter.scale(scale, -scale)
                    painter.drawPath(outline)
                    painter.restore()
        finally:
            painter.end()

        self.preview_canvas.setPixmap(self.gui.QPixmap.fromImage(image))
        if missing_count:
            return f"Preview rendered; {missing_count} missing glyph(s) were replaced by spacing."
        return "Live preview uses FontLab-interpolated outlines. Basic character layout; OpenType shaping is not included yet."

    def add_keyframe(self) -> None:
        if not self.axes:
            return
        time_value = min(_as_float(_read(self.time_spin, "value", 0.0)), _as_float(_read(self.duration_spin, "value", 5.0)))
        values = self._current_axis_values()
        replaced = False
        for frame in self.keyframes:
            if abs(_as_float(frame.get("time")) - time_value) <= 0.0005:
                frame["time"] = time_value
                frame["axes"] = values
                replaced = True
                break
        if not replaced:
            self.keyframes.append({"time": time_value, "axes": values})
        self.keyframes.sort(key=lambda item: _as_float(item.get("time")))
        self._render_keyframes()
        self._update_interpolated_preview(values)
        self.status_label.setText("Keyframe updated." if replaced else "Keyframe added.")

    def delete_selected_keyframe(self) -> None:
        item = self.key_list.currentItem()
        if item is None:
            self.status_label.setText("Select a keyframe first.")
            return
        selected_time = _as_float(item.data(self.core.Qt.UserRole), -1.0)
        self.keyframes = [
            frame
            for frame in self.keyframes
            if abs(_as_float(frame.get("time")) - selected_time) > 0.0005
        ]
        self._render_keyframes()
        self._update_interpolated_preview()
        self.status_label.setText("Keyframe deleted.")

    def _select_keyframe(self, item: Any) -> None:
        self.time_spin.setValue(_as_float(item.data(self.core.Qt.UserRole), 0.0))

    def _render_keyframes(self) -> None:
        self.key_list.clear()
        for frame in sorted(self.keyframes, key=lambda item: _as_float(item.get("time"))):
            time_value = _as_float(frame.get("time"))
            values = frame.get("axes", {})
            summary = ", ".join(
                f"{tag}: {_as_float(values.get(tag)):.2f}" for tag in self.defaults
            )
            item = self.gui.QListWidgetItem(f"{time_value:.3f} s    {summary}")
            item.setData(self.core.Qt.UserRole, time_value)
            self.key_list.addItem(item)

    def _project_data(self) -> dict[str, Any]:
        return {
            "schema": PROJECT_SCHEMA,
            "version": PROJECT_VERSION,
            "font_name": self.font_name,
            "text": self.text_edit.toPlainText(),
            "duration": _as_float(_read(self.duration_spin, "value", 5.0)), 
            "fps": int(_as_float(_read(self.fps_spin, "value", 30))),
            "width": int(_as_float(_read(self.width_spin, "value", 800))),
            "height": int(_as_float(_read(self.height_spin, "value", 600))),
            "font_size": int(_as_float(_read(self.font_size_spin, "value", 160))),
            "axes": self.axes,
            "keyframes": self.keyframes,
        }

    def save_project(self) -> None:
        path = _safe_file_dialog_path(
            self.gui.QFileDialog.getSaveFileName(
                self.window,
                "Save VideoVar project",
                "VideoVar_Project.vvproj",
                "VideoVar project (*.vvproj);;JSON (*.json)",
            )
        )
        if not path:
            return
        if not os.path.splitext(path)[1]:
            path += ".vvproj"
        try:
            with open(path, "w", encoding="utf-8") as stream:
                json.dump(self._project_data(), stream, ensure_ascii=False, indent=2)
            self.status_label.setText(f"Project saved: {path}")
        except Exception as error:
            self._show_error("Could not save project", error)

    def load_project(self) -> None:
        path = _safe_file_dialog_path(
            self.gui.QFileDialog.getOpenFileName(
                self.window,
                "Open VideoVar project",
                "",
                "VideoVar project (*.vvproj *.json);;All files (*)",
            )
        )
        if not path:
            return
        try:
            with open(path, "r", encoding="utf-8") as stream:
                data = json.load(stream)
            if data.get("schema") != PROJECT_SCHEMA:
                raise ValueError("This file is not a VideoVar project.")
            if int(data.get("version", 0)) > PROJECT_VERSION:
                raise ValueError("This project was created by a newer VideoVar version.")

            saved_axes = {item.get("tag") for item in data.get("axes", [])}
            current_axes = set(self.defaults)
            common_axes = saved_axes & current_axes
            if saved_axes and not common_axes:
                raise ValueError("The project has no axes in common with the current font.")

            self._updating_controls = True
            try:
                self.text_edit.setPlainText(str(data.get("text", "VideoVar")))
                self.duration_spin.setValue(max(0.1, _as_float(data.get("duration"), 5.0)))
                self.fps_spin.setValue(max(1, min(120, int(data.get("fps", 30)))))
                self.width_spin.setValue(max(64, min(8192, int(data.get("width", 800)))))
                self.height_spin.setValue(max(64, min(8192, int(data.get("height", 600)))))
                self.font_size_spin.setValue(max(12, min(1000, int(data.get("font_size", 160)))))
                for tag, box in self.axis_boxes.items():
                    if tag in self.defaults:
                        box.setValue(self.defaults[tag])
                loaded = []
                for frame in data.get("keyframes", []):
                    time_value = max(0.0, min(_as_float(_read(self.duration_spin, "value", 5.0)), _as_float(frame.get("time"))))
                    values = {
                        tag: _as_float(frame.get("axes", {}).get(tag), self.defaults[tag])
                        for tag in self.defaults
                    }
                    for axis in self.axes:
                        values[axis["tag"]] = min(
                            axis["max"], max(axis["min"], values[axis["tag"]])
                        )
                    loaded.append({"time": time_value, "axes": values})
                self.keyframes = sorted(loaded, key=lambda item: item["time"])
                self.time_spin.setValue(0.0)
            finally:
                self._updating_controls = False
            self._render_keyframes()
            self._time_changed(_as_float(_read(self.time_spin, "value", 0.0)))
            if saved_axes != current_axes:
                self.status_label.setText(
                    "Project loaded. Some saved axes do not exist in the current font and were ignored."
                )
            else:
                self.status_label.setText(f"Project loaded: {path}")
        except Exception as error:
            self._show_error("Could not open project", error)

    def refresh_font(self) -> None:
        try:
            import fontlab as fl

            font = fl.CurrentFont()
            if font is None:
                raise RuntimeError("No font is currently open in FontLab.")
            new_axes = _font_axes(font)
            if not new_axes:
                raise RuntimeError("The current font has no variable axes.")
            self.font = font
            try:
                self.package = fl.flPackage(font)
            except Exception:
                self.package = font
            new_axes = _font_axes(self.package)
            self.font_name = str(_read(font, "fontName", "Current Font") or "Current Font")
            self.axes = new_axes
            self.defaults = {axis["tag"]: axis["default"] for axis in new_axes}
            self.axis_boxes.clear()
            while self.axis_layout.count():
                item = self.axis_layout.takeAt(0)
                widget = item.widget()
                if widget is not None:
                    widget.deleteLater()
            self._build_axis_controls()
            self.keyframes = [{"time": 0.0, "axes": dict(self.defaults)}]
            self.time_spin.setValue(0.0)
            self.font_label.setText(f"Font: {self.font_name}")
            self._render_keyframes()
            self._update_interpolated_preview()
            self.status_label.setText("Font axes refreshed. Existing keyframes were reset.")
        except Exception as error:
            self._show_error("Could not refresh font axes", error)

    def _refresh_backend_status(self) -> None:
        self._backend_info = _probe_video_backend()
        if not self._backend_info.get("available"):
            detail = self._backend_info.get("reason", "Unavailable")
            self.backend_label.setText(
                "Video backend unavailable: " + detail + ".\n"
                "Install imageio-ffmpeg 0.8.2 into FontLab's embedded Python 3.11 environment."
            )
            self.test_export_button.setEnabled(False)
            return

        encoders = self._backend_info.get("encoders", set())
        webm_ok = "libvpx-vp9" in encoders
        mp4_ok = "libx264" in encoders
        if webm_ok and not mp4_ok:
            self.format_combo.setCurrentIndex(0)
        elif mp4_ok and not webm_ok:
            self.format_combo.setCurrentIndex(1)
        self.backend_label.setText(
            f"FFmpeg found: {self._backend_info.get('version', 'unknown')}\n"
            f"System: {platform.system()} / {platform.machine()}\n"
            f"VP9: {'available' if webm_ok else 'not found'}; "
            f"H.264: {'available' if mp4_ok else 'not found'}"
        )
        self.test_export_button.setEnabled(webm_ok or mp4_ok)

    def test_video_export(self) -> None:
        if not self._backend_info.get("available"):
            self._refresh_backend_status()
            return

        format_id = "webm" if int(_as_float(_read(self.format_combo, "currentIndex", 0))) == 0 else "mp4"
        if format_id == "webm":
            extension = ".webm"
            codec = "libvpx-vp9"
            output_params = ["-crf", "32", "-b:v", "0"]
            selected_filter = "WebM video (*.webm)"
        else:
            extension = ".mp4"
            codec = "libx264"
            output_params = ["-crf", "22", "-preset", "medium"]
            selected_filter = "MP4 video (*.mp4)"

        if codec not in self._backend_info.get("encoders", set()):
            self._show_error("Encoder unavailable", RuntimeError(f"FFmpeg does not provide {codec}."))
            return

        path = _safe_file_dialog_path(
            self.gui.QFileDialog.getSaveFileName(
                self.window,
                "Create a short encoder test video",
                "VideoVar_Encoder_Test" + extension,
                selected_filter,
            )
        )
        if not path:
            return
        if not path.lower().endswith(extension):
            path += extension

        writer = None
        self.test_export_button.setEnabled(False)
        self.status_label.setText("Encoding 24 test frames…")
        self.gui.QApplication.processEvents()
        try:
            import imageio_ffmpeg

            width, height = 320, 192
            frame_count = 24
            writer = imageio_ffmpeg.write_frames(
                path,
                (width, height),
                fps=24,
                codec=codec,
                pix_fmt_in="rgb24",
                pix_fmt_out="yuv420p",
                quality=None,
                macro_block_size=1,
                ffmpeg_log_level="error",
                output_params=output_params,
            )
            writer.send(None)
            for frame_index in range(frame_count):
                writer.send(_make_test_frame(width, height, frame_index, frame_count))
                if frame_index % 4 == 0:
                    self.status_label.setText(f"Encoding test video: {frame_index + 1}/{frame_count}")
                    self.gui.QApplication.processEvents()
            writer.close()
            writer = None
            if not os.path.exists(path) or os.path.getsize(path) <= 0:
                raise RuntimeError("FFmpeg finished without creating a non-empty video file.")
            self.status_label.setText(f"Test video successfully created: {path}")
            self.gui.QMessageBox.information(
                self.window,
                APP_TITLE,
                "The video backend successfully encoded a test video.\n\n" + path,
            )
        except Exception as error:
            self._show_error("Video export test failed", error)
        finally:
            if writer is not None:
                try:
                    writer.close()
                except Exception:
                    pass
            self.test_export_button.setEnabled(True)

    def _show_error(self, title: str, error: Exception) -> None:
        message = str(error)
        self.status_label.setText(f"{title}: {message}")
        self.gui.QMessageBox.warning(self.window, title, message)


def main() -> Any:
    """Entry point called by FontLab's Scripts menu."""
    try:
        import fontlab as fl
        from PythonQt import QtCore, QtGui

        font = fl.CurrentFont()
        if font is None:
            QtGui.QMessageBox.information(
                None,
                APP_TITLE,
                "Open a variable font in FontLab 9, then run VideoVar again.",
            )
            return None

        previous = sys.__dict__.get(STATE_KEY)
        if isinstance(previous, dict):
            old_controller = previous.get("controller")
            old_window = getattr(old_controller, "window", None)
            if old_window is not None:
                try:
                    old_window.close()
                    old_window.deleteLater()
                except Exception:
                    pass

        controller = VideoVarWindow(font, QtCore, QtGui)
        sys.__dict__[STATE_KEY] = {"controller": controller, "window": controller.window}
        controller.window.show()
        controller.window.raise_()
        controller.window.activateWindow()
        return controller.window
    except Exception as error:
        message = f"{APP_TITLE} could not start: {error}\n\n{traceback.format_exc()}"
        try:
            from PythonQt import QtGui

            QtGui.QMessageBox.critical(None, APP_TITLE, message)
        except Exception:
            print(message)
        return None


if __name__ == "__main__":
    main()
