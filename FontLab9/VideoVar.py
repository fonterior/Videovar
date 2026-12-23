# MenuTitle: VideoVar — Variable Font Animation
# Version: 0.3.9-fontlab9-ui
# SPDX-License-Identifier: MIT
"""VideoVar for FontLab 9.

A FontLab-native port of the VideoVar web UI.  The preview is a VideoVar-owned
Qt widget.  It reads font data and creates interpolated glyph layers without
changing the active FontLab canvas, current font location, glyph outlines, or
master data.

Text shaping note: the first FontLab port draws Unicode glyphs in sequence and
uses FontLab's interpolated outline data. Advanced shaping (OpenType GSUB,
GPOS, contextual substitutions and kerning) is not yet equivalent to the web
fontkit engine and is deliberately not claimed to be.
"""
from __future__ import annotations

import json
import math
import os
import struct
import sys
import traceback
from typing import Any, Callable

APP_TITLE = "VideoVar"
APP_VERSION = "0.3.9-fontlab9-ui"
STATE_KEY = "_fonterior_videovar_window"
PROJECT_SCHEMA = "fonterior.videovar.project"
PROJECT_VERSION = 2

LIGHT = {
    "window": "#f2f3f5", "panel": "#ffffff", "panel2": "#f7f8fa",
    "text": "#202124", "muted": "#6b7280", "border": "#d8dce2",
    "accent": "#64748b", "accent_text": "#ffffff", "grid": "#e6e8ec",
    "canvas": "#ffffff", "curve": "#64748b", "point": "#ffffff",
    "point_border": "#475569", "selection": "#e8edf3", "input": "#ffffff",
}
DARK = {
    "window": "#202226", "panel": "#292c31", "panel2": "#24272c",
    "text": "#e7e9ed", "muted": "#a0a6b0", "border": "#41464f",
    "accent": "#9aa7b8", "accent_text": "#17191d", "grid": "#3a3f47",
    "canvas": "#f8f8f8", "curve": "#68798e", "point": "#ffffff",
    "point_border": "#475569", "selection": "#39414c", "input": "#202328",
}


def _read(obj: Any, name: str, default: Any = None) -> Any:
    try:
        value = getattr(obj, name)
        return value() if callable(value) else value
    except Exception:
        return default


def _num(value: Any, default: float = 0.0) -> float:
    try:
        result = float(value)
        return result if math.isfinite(result) else default
    except Exception:
        return default


def _clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def _interp(points: list[dict[str, Any]], t: float, default: float) -> float:
    if not points:
        return default
    pts = sorted(points, key=lambda p: _num(p.get("t")))
    if t <= _num(pts[0].get("t")):
        return _num(pts[0].get("v"), default)
    if t >= _num(pts[-1].get("t")):
        return _num(pts[-1].get("v"), default)
    for a, b in zip(pts, pts[1:]):
        ta, tb = _num(a.get("t")), _num(b.get("t"))
        if ta <= t <= tb:
            f = 0.0 if abs(tb - ta) < 1e-9 else (t - ta) / (tb - ta)
            return _num(a.get("v"), default) + (_num(b.get("v"), default) - _num(a.get("v"), default)) * f
    return default


def _interp_color(points: list[dict[str, Any]], t: float, default: str = "#000000") -> str:
    if not points:
        return default
    pts = sorted(points, key=lambda p: _num(p.get("t")))
    if t <= _num(pts[0].get("t")):
        return str(pts[0].get("color", default))
    if t >= _num(pts[-1].get("t")):
        return str(pts[-1].get("color", default))
    for a, b in zip(pts, pts[1:]):
        ta, tb = _num(a.get("t")), _num(b.get("t"))
        if ta <= t <= tb:
            f = 0.0 if abs(tb - ta) < 1e-9 else (t - ta) / (tb - ta)
            try:
                ca, cb = [int(str(a.get("color", default))[i:i + 2], 16) for i in (1, 3, 5)], [int(str(b.get("color", default))[i:i + 2], 16) for i in (1, 3, 5)]
                vals = [round(x + (y - x) * f) for x, y in zip(ca, cb)]
                return "#%02x%02x%02x" % tuple(vals)
            except Exception:
                return default
    return default


def _font_axes(font: Any) -> list[dict[str, Any]]:
    axes = []
    axis_source = list(_read(font, "axes", []) or [])
    try:
        import fontlab as fl
        package = fl.flPackage(font)
    except Exception:
        package = None

    for axis in axis_source:
        tag = str(_read(axis, "tag", "") or "").strip()
        if not tag:
            continue
        short = str(_read(axis, "shortName", _read(axis, "short_name", "")) or "").strip()
        # Resolve the canonical FontLab axis object through flPackage. Its
        # shortName is the key used by flLocation (e.g. wt, not wght).
        if package is not None:
            try:
                canonical = package.findAxisShort(short) if short else None
                if canonical is None:
                    canonical = package.findAxis(tag)
                if canonical is not None:
                    tag = str(_read(canonical, "tag", tag) or tag)
                    short = str(_read(canonical, "shortName", short) or short)
                    axis = canonical
            except Exception:
                pass
        minimum = _num(_read(axis, "minimal", _read(axis, "minValue", _read(axis, "designMin", 0.0))))
        default = _num(_read(axis, "default", _read(axis, "defaultValue", _read(axis, "designDef", minimum))), minimum)
        maximum = _num(_read(axis, "maximum", _read(axis, "maxValue", _read(axis, "designMax", default))), default)
        if maximum < minimum:
            minimum, maximum = maximum, minimum
        default = _clamp(default, minimum, maximum)
        if not short:
            short = tag
        axes.append({"tag": tag, "short": short, "name": str(_read(axis, "name", tag) or tag),
                     "min": minimum, "default": default, "max": maximum})
    return axes

def _font_label(font: Any) -> str:
    name = str(_read(font, "fontName", "Font") or "Font")
    path = str(_read(font, "path", "") or "")
    return name + (" — " + os.path.basename(path) if path else "")


def _font_path(font: Any) -> str:
    return str(_read(font, "path", "") or "")



def _font_units_per_em(font: Any) -> float:
    """Read unitsPerEm from the sfnt head table without changing FontLab state."""
    path = _font_path(font)
    if not path or not os.path.isfile(path):
        return 1000.0
    try:
        with open(path, "rb") as stream:
            data = stream.read()
        base = 0
        if data[:4] == b"ttcf":
            if len(data) < 16:
                return 1000.0
            base = struct.unpack_from(">I", data, 12)[0]
        if len(data) < base + 12:
            return 1000.0
        count = struct.unpack_from(">H", data, base + 4)[0]
        for i in range(count):
            off = base + 12 + i * 16
            if off + 16 > len(data):
                break
            tag = data[off:off + 4]
            table_offset = struct.unpack_from(">I", data, off + 8)[0]
            if tag == b"head" and table_offset + 20 <= len(data):
                upm = struct.unpack_from(">H", data, table_offset + 18)[0]
                return float(upm) if upm else 1000.0
    except Exception:
        pass
    return 1000.0


def _kerning_object_name(value: Any) -> str:
    """Extract a glyph/group name from FontLab's kerning wrapper objects."""
    if isinstance(value, str):
        return value
    for key in ("name", "id"):
        candidate = _read(value, key, None)
        if isinstance(candidate, str) and candidate:
            return candidate
    data = _read(value, "asDict", None)
    if isinstance(data, dict):
        for key in ("name", "id", "glyph", "group", "key"):
            candidate = data.get(key)
            if isinstance(candidate, str) and candidate:
                return candidate
    return ""


def _kerning_pair_names(pair: Any) -> tuple[str, str] | None:
    """Read a pair key from tuple or fgKerningObjectPair."""
    if isinstance(pair, (tuple, list)) and len(pair) == 2:
        left = _kerning_object_name(pair[0])
        right = _kerning_object_name(pair[1])
        if left and right:
            return left, right
    left_obj = _read(pair, "left", None)
    right_obj = _read(pair, "right", None)
    if left_obj is not None and right_obj is not None:
        left = _kerning_object_name(left_obj)
        right = _kerning_object_name(right_obj)
        if left and right:
            return left, right
    data = _read(pair, "asDict", None)
    if isinstance(data, dict):
        left = _kerning_object_name(data.get("left", data.get("first")))
        right = _kerning_object_name(data.get("right", data.get("second")))
        if left and right:
            return left, right
    return None


def _plain_kerning_map(kerning: Any) -> dict[tuple[str, str], float]:
    """Flatten FontLab plain kerning pairs when the API exposes them."""
    result: dict[tuple[str, str], float] = {}
    if kerning is None:
        return result
    sources = []
    for method_name in ("getPlainPairsDict", "asDict", "items"):
        try:
            source = _read(kerning, method_name, None)
            if source is not None:
                sources.append(source)
        except Exception:
            pass
    for source in sources:
        try:
            items = source.items() if isinstance(source, dict) else list(source)
        except Exception:
            continue
        for entry in items:
            try:
                if len(entry) != 2:
                    continue
                key, value = entry
                if isinstance(key, str) and isinstance(value, dict):
                    for right_name, kern_value in value.items():
                        result[(key, str(right_name))] = _num(kern_value)
                    continue
                names = _kerning_pair_names(key)
                if names:
                    result[names] = _num(value)
            except Exception:
                continue
    return result

def _new_layer(font: Any, index: int) -> dict[str, Any]:
    axes = _font_axes(font) if font is not None else []
    curves = {}
    for axis in axes:
        v = axis["default"]
        curves[axis["tag"]] = [{"t": 0.0, "v": v}, {"t": 1.0, "v": v}]
    return {
        "name": "Слой %d" % (index + 1), "font": font, "font_path": _font_path(font),
        "text": "Наберите свой текст.", "align": "left", "visible": True,
        "position": {"x": 400.0, "y": 300.0},
        "alpha": [{"t": 0.0, "v": 1.0}, {"t": 1.0, "v": 1.0}],
        "size": [{"t": 0.0, "v": 50.0}, {"t": 1.0, "v": 50.0}],
        "color": [{"t": 0.0, "color": "#000000"}, {"t": 1.0, "color": "#000000"}],
        "x_offset": [{"t": 0.0, "v": 0.0}, {"t": 1.0, "v": 0.0}],
        "y_offset": [{"t": 0.0, "v": 0.0}, {"t": 1.0, "v": 0.0}],
        "axes": axes, "axis_curves": curves,
    }


class CurveEditor:
    """Small interactive curve canvas. The caller owns the point list."""
    def __init__(self, owner: Any, points: list[dict[str, Any]], kind: str,
                 minimum: float, maximum: float, default: float,
                 width: int = 348, height: int = 120) -> None:
        self.owner, self.points, self.kind = owner, points, kind
        self.minimum, self.maximum, self.default = minimum, maximum, default
        self.width, self.height = width, height
        class CurveWidget(owner.gui.QWidget):
            def __init__(self, editor: Any) -> None:
                owner.gui.QWidget.__init__(self)
                self.editor = editor
                self.setFixedSize(editor.width, editor.height)
                self.setMouseTracking(True)
            def paintEvent(self, event: Any) -> None:
                self.editor._paint_event()
            def mousePressEvent(self, event: Any) -> None:
                self.editor._press_event(event)
            def mouseMoveEvent(self, event: Any) -> None:
                self.editor._move_event(event)
            def mouseReleaseEvent(self, event: Any) -> None:
                self.editor._release_event(event)
            def mouseDoubleClickEvent(self, event: Any) -> None:
                self.editor._double_click_event(event)
        self.widget = CurveWidget(self)
        self.selected: int | None = None
        self.dragging = False

    def _coords(self, point: dict[str, Any]) -> tuple[float, float]:
        x = 8 + _num(point.get("t")) * (self.width - 16)
        v = _num(point.get("v"), self.default)
        norm = (v - self.minimum) / ((self.maximum - self.minimum) or 1.0)
        y = 8 + (1.0 - norm) * (self.height - 16)
        return x, y

    def _value(self, x: float, y: float) -> dict[str, float]:
        t = _clamp((x - 8) / (self.width - 16), 0.0, 1.0)
        norm = _clamp(1.0 - (y - 8) / (self.height - 16), 0.0, 1.0)
        return {"t": t, "v": self.minimum + norm * (self.maximum - self.minimum)}

    def _press_event(self, ev: Any) -> None:
        x, y = _num(_read(ev, "x")), _num(_read(ev, "y"))
        hit = None
        for i, point in enumerate(self.points):
            px, py = self._coords(point)
            if (px - x) ** 2 + (py - y) ** 2 <= 9 ** 2:
                hit = i
                break
        if self.owner.delete_mode:
            if hit is not None and hit not in (0, len(self.points) - 1):
                self.points.pop(hit)
                self._changed()
            return
        if hit is not None:
            self.selected, self.dragging = hit, True
        else:
            value = self._value(x, y)
            if any((self._coords(point)[0] - x) ** 2 + (self._coords(point)[1] - y) ** 2 < 18 ** 2 for point in self.points):
                return
            self.points.append(value)
            self.points.sort(key=lambda point: _num(point.get("t")))
            self.selected = min(range(len(self.points)), key=lambda i: abs(_num(self.points[i].get("t")) - value["t"]))
            self.dragging = True
            self._changed()

    def _move_event(self, ev: Any) -> None:
        if not self.dragging or self.selected is None or self.owner.delete_mode:
            return
        value = self._value(_num(_read(ev, "x")), _num(_read(ev, "y")))
        if self.selected == 0:
            value["t"] = 0.0
        elif self.selected == len(self.points) - 1:
            value["t"] = 1.0
        self.points[self.selected].update(value)
        self.points.sort(key=lambda point: _num(point.get("t")))
        self.selected = min(range(len(self.points)), key=lambda i: abs(_num(self.points[i].get("t")) - value["t"]))
        self._changed()

    def _release_event(self, ev: Any) -> None:
        self.dragging = False
        self.owner.save_active_layer()

    def _double_click_event(self, ev: Any) -> None:
        if not self.points:
            return
        x, y = _num(_read(ev, "x")), _num(_read(ev, "y"))
        index = min(range(len(self.points)), key=lambda i: (self._coords(self.points[i])[0] - x) ** 2 + (self._coords(self.points[i])[1] - y) ** 2)
        current = _num(self.points[index].get("v"), self.default)
        result = self.owner.gui.QInputDialog.getDouble(
            self.owner.window, "Значение точки", "Значение:",
            current, self.minimum, self.maximum, 3
        )
        if isinstance(result, (tuple, list)):
            value, ok = result[0], bool(result[1]) if len(result) > 1 else False
        else:
            value, ok = result, True
        if ok:
            self.points[index]["v"] = _clamp(_num(value, current), self.minimum, self.maximum)
            self.selected = index
            self._changed()

    def _changed(self) -> None:
        self.paint()
        self.owner.update_preview()
        self.owner.save_active_layer()

    def paint(self) -> None:
        self.widget.update()

    def _paint_event(self) -> None:
        p = self.owner.gui.QPainter(self.widget)
        c = self.owner.colors
        p.fillRect(0, 0, self.width, self.height, self.owner.gui.QColor(c["panel2"]))
        pen = self.owner.gui.QPen(self.owner.gui.QColor(c["grid"]))
        pen.setWidth(1)
        p.setPen(pen)
        for i in range(5):
            x = 8 + i * (self.width - 16) / 4
            y = 8 + i * (self.height - 16) / 4
            p.drawLine(int(x), 8, int(x), self.height - 8)
            p.drawLine(8, int(y), self.width - 8, int(y))
        p.setPen(self.owner.gui.QPen(self.owner.gui.QColor(c["curve"]), 2))
        pts = sorted(self.points, key=lambda q: _num(q.get("t")))
        for a, b in zip(pts, pts[1:]):
            ax, ay = self._coords(a); bx, by = self._coords(b)
            p.drawLine(int(ax), int(ay), int(bx), int(by))
        for i, point in enumerate(pts):
            x, y = self._coords(point)
            p.setBrush(self.owner.gui.QBrush(self.owner.gui.QColor(c["point"])))
            p.setPen(self.owner.gui.QPen(self.owner.gui.QColor(c["point_border"]), 2 if i == self.selected else 1))
            p.drawEllipse(self.owner.core.QPointF(x, y), 5.0, 5.0)
            p.setPen(self.owner.gui.QPen(self.owner.gui.QColor(c["muted"])))
            label = ("%.0f%%" % (_num(point.get("v")) * 100.0)) if self.kind == "alpha" else ("%.0f" % _num(point.get("v")))
            p.drawText(int(x - 18), int(y - 8), 36, 12, self.owner.core.Qt.AlignHCenter, label)
        p.end()

    def replace_points(self, points: list[dict[str, Any]]) -> None:
        self.points = points
        self.selected = None
        self.paint()


class ColorCurveEditor:
    def __init__(self, owner: Any, points: list[dict[str, Any]]) -> None:
        self.owner, self.points = owner, points
        class ColorWidget(owner.gui.QWidget):
            def __init__(self, editor: Any) -> None:
                owner.gui.QWidget.__init__(self)
                self.editor = editor
                self.setFixedSize(348, 48)
                self.setMouseTracking(True)
            def paintEvent(self, event: Any) -> None:
                self.editor._paint_event()
            def mousePressEvent(self, event: Any) -> None:
                self.editor._press(event)
            def mouseDoubleClickEvent(self, event: Any) -> None:
                self.editor._double(event)
        self.widget = ColorWidget(self)
        self.selected = 0

    def paint(self) -> None:
        self.widget.update()

    def _paint_event(self) -> None:
        p = self.owner.gui.QPainter(self.widget)
        p.fillRect(0, 0, 348, 48, self.owner.gui.QColor(self.owner.colors["panel2"]))
        pts = sorted(self.points, key=lambda q: _num(q.get("t")))
        grad = self.owner.gui.QLinearGradient(8, 0, 340, 0)
        if pts:
            for q in pts:
                grad.setColorAt(_clamp(_num(q.get("t")), 0, 1), self.owner.gui.QColor(str(q.get("color", "#000000"))))
        else:
            grad.setColorAt(0, self.owner.gui.QColor("#202020")); grad.setColorAt(1, self.owner.gui.QColor("#202020"))
        p.setPen(self.owner.gui.QPen(self.owner.gui.QColor(self.owner.colors["border"])))
        p.setBrush(self.owner.gui.QBrush(grad))
        p.drawRoundedRect(8, 13, 332, 14, 3, 3)
        for i, q in enumerate(pts):
            x = 8 + _num(q.get("t")) * 332
            p.setBrush(self.owner.gui.QBrush(self.owner.gui.QColor(str(q.get("color", "#000000")))))
            p.setPen(self.owner.gui.QPen(self.owner.gui.QColor(self.owner.colors["text"] if i == self.selected else self.owner.colors["border"]), 2 if i == self.selected else 1))
            p.drawEllipse(self.owner.core.QPointF(x, 20), 6, 6)
        p.end()

    def _press(self, ev: Any) -> None:
        x = _num(_read(ev, "x"))
        idx = None
        for i, q in enumerate(self.points):
            px = 8 + _num(q.get("t")) * 332
            if abs(px - x) <= 10:
                idx = i; break
        if self.owner.delete_mode:
            if idx is not None and idx not in (0, len(self.points) - 1):
                self.points.pop(idx); self.selected = 0
                self.paint(); self.owner.update_preview(); self.owner.save_active_layer()
            return
        if idx is None:
            t = _clamp((x - 8) / 332, 0, 1)
            color = _interp_color(self.points, t)
            self.points.append({"t": t, "color": color})
            self.points.sort(key=lambda q: _num(q.get("t")))
            idx = min(range(len(self.points)), key=lambda i: abs(_num(self.points[i].get("t")) - t))
        self.selected = idx
        self.paint()
        self.owner._select_curve_color(str(self.points[idx].get("color", "#000000")))
        self.owner.update_preview(); self.owner.save_active_layer()

    def _double(self, ev: Any) -> None:
        if not self.points: return
        x = _num(_read(ev, "x"))
        self.selected = min(range(len(self.points)), key=lambda i: abs(8 + _num(self.points[i].get("t")) * 332 - x))
        color = self.owner.gui.QColorDialog.getColor(self.owner.gui.QColor(str(self.points[self.selected].get("color", "#000000"))), self.owner.window, "Цвет точки")
        if color.isValid():
            self.points[self.selected]["color"] = color.name()
            self.paint(); self.owner._select_curve_color(color.name()); self.owner.update_preview(); self.owner.save_active_layer()


class PreviewWidget:
    def __init__(self, owner: Any) -> None:
        self.owner = owner
        class PreviewArea(owner.gui.QWidget):
            def __init__(self, preview: Any) -> None:
                owner.gui.QWidget.__init__(self)
                self.preview = preview
                self.setMinimumSize(480, 320)
                self.setMouseTracking(True)
            def paintEvent(self, event: Any) -> None:
                self.preview._paint_event()
            def mousePressEvent(self, event: Any) -> None:
                self.preview._press(event)
            def mouseMoveEvent(self, event: Any) -> None:
                self.preview._move(event)
            def mouseReleaseEvent(self, event: Any) -> None:
                self.preview._release(event)
        self.widget = PreviewArea(self)
        self.dragging = False
        self.drag_offset = (0.0, 0.0)

    def _screen_to_canvas(self, x: float, y: float) -> tuple[float, float]:
        width, height = self.owner.recording_width, self.owner.recording_height
        widget_w = _num(_read(self.widget, "width", 1), 1)
        widget_h = _num(_read(self.widget, "height", 1), 1)
        pad = 20
        fit = min(max(1, widget_w - pad * 2 - 20) / max(1, width),
                  max(1, widget_h - pad * 2 - 20) / max(1, height), 1.0)
        left = (widget_w - width * fit) / 2.0 + 20
        top = (widget_h - height * fit) / 2.0 + 20
        return ((x - left) / fit, (y - top) / fit)

    def _press(self, ev: Any) -> None:
        layer = self.owner.active_layer()
        if layer is None: return
        x, y = self._screen_to_canvas(_num(_read(ev, "x")), _num(_read(ev, "y")))
        self.dragging = True
        self.drag_offset = (x - _num(layer["position"].get("x")), y - _num(layer["position"].get("y")))

    def _move(self, ev: Any) -> None:
        if not self.dragging: return
        layer = self.owner.active_layer()
        if layer is None: return
        x, y = self._screen_to_canvas(_num(_read(ev, "x")), _num(_read(ev, "y")))
        layer["position"]["x"] = x - self.drag_offset[0]
        layer["position"]["y"] = y - self.drag_offset[1]
        self.owner.update_preview()

    def _release(self, ev: Any) -> None:
        self.dragging = False
        self.owner.save_active_layer()

    def _preview_layer_path(self, glyph_layer: Any, package: Any,
                             location: Any, stack: tuple[Any, ...] = (),
                             depth: int = 0) -> Any:
        """Build one glyph-space path while keeping component references live.

        The layer is already interpolated at the requested variation location.
        For each component, resolve its source glyph and read the component's
        own transform matrix from the interpolated flShape/GlyphComponent.
        This preserves per-master XY movement: no offsets are inferred from
        sidebearings and no component is decomposed or modified.
        """
        path = self.owner.gui.QPainterPath()
        if glyph_layer is None or depth > 20:
            return path

        try:
            shapes = list(_read(glyph_layer, "shapes", []) or [])
        except Exception:
            shapes = []

        for shape in shapes:
            sub_path = self._preview_shape_path(
                shape, package, location, stack, depth
            )
            if sub_path is not None and not sub_path.isEmpty():
                path.addPath(sub_path)

        return path

    def _preview_shape_path(self, shape: Any, package: Any, location: Any,
                            stack: tuple[Any, ...], depth: int) -> Any:
        """Resolve one simple shape, group, or component without editing it."""
        if shape is None or depth > 20:
            return None

        shape_data = _read(shape, "shapeData", None)
        component = _read(shape, "component", None)

        component_name = str(
            _read(shape_data, "componentGlyph", "") or ""
        ).strip()
        is_component = (
            bool(_read(shape, "isComponent", False))
            or bool(_read(shape_data, "isComponent", False))
            or bool(component_name)
            or component is not None
        )

        if is_component:
            # Resolve the source glyph through FontLab's package relationship.
            # This avoids guessing glyph names/IDs and follows the exact source
            # referenced by this component instance.
            source_glyph = None
            find_root = getattr(package, "findShapeRoot", None)
            if callable(find_root) and shape_data is not None:
                try:
                    source_glyph = find_root(shape_data)
                except Exception:
                    source_glyph = None

            if source_glyph is None:
                return None

            source_id = _read(
                source_glyph, "fgGlyphId",
                _read(source_glyph, "glyphName", _read(source_glyph, "name", ""))
            )
            try:
                source_key = int(source_id)
            except Exception:
                source_key = str(source_id or "")
            if source_key in stack:
                return None

            # A non-empty componentLayer explicitly pins the source layer.
            # Otherwise interpolate the source glyph at the same live location
            # as the host glyph, so source outlines also follow the axes.
            source_layer_name = str(
                _read(shape_data, "componentLayer", "") or ""
            ).strip()
            source_layer = None
            if source_layer_name:
                try:
                    source_layer = source_glyph.findLayer(source_layer_name)
                except Exception:
                    source_layer = None

            if source_layer is None:
                try:
                    source_layer = source_glyph.interpolateInstance(
                        location, False
                    )
                except Exception:
                    source_layer = None

            if source_layer is None:
                return None

            source_path = self._preview_layer_path(
                source_layer, package, location,
                stack + (source_key,), depth + 1
            )
            if source_path is None or source_path.isEmpty():
                return None

            # The component occurrence owns the XY offset. Prefer the explicit
            # GlyphComponent.transform used by FontLab's Component controls;
            # older builds expose the same occurrence matrix as flShape.transform.
            component_transform = _read(component, "transform", None)
            if component_transform is None:
                component_transform = _read(shape, "transform", None)
            if component_transform is not None:
                try:
                    source_path = source_path.transformed(component_transform)
                except Exception:
                    return None
            return source_path

        is_composite = (
            bool(_read(shape, "isComposite", False))
            or bool(_read(shape_data, "isComposite", False))
        )
        if is_composite:
            result = self.owner.gui.QPainterPath()
            children = _read(shape, "includesList", None)
            if children is None:
                children = _read(shape_data, "includesList", [])
            for child in list(children or []):
                child_path = self._preview_shape_path(
                    child, package, location, stack, depth + 1
                )
                if child_path is not None and not child_path.isEmpty():
                    result.addPath(child_path)

            group_transform = _read(shape, "transform", None)
            if group_transform is not None and not result.isEmpty():
                try:
                    result = result.transformed(group_transform)
                except Exception:
                    return None
            return result

        # Plain contours belong to this shape. Apply its element transform,
        # which is separate from the contour's stored local coordinates.
        result = self.owner.gui.QPainterPath()
        contours = _read(shape, "getContours", None)
        if contours is None:
            contours = _read(shape, "contours", [])
        for contour in list(contours or []):
            try:
                result.addPath(contour.path())
            except Exception:
                continue

        element_transform = _read(shape, "transform", None)
        if element_transform is not None and not result.isEmpty():
            try:
                result = result.transformed(element_transform)
            except Exception:
                return None
        return result

    def _preview_plain_contours(self, glyph_layer: Any) -> list[Any]:
        """Return the layer's ordinary contours as a non-destructive fallback."""
        try:
            return list(glyph_layer.getContours())
        except Exception:
            return []

    def _preview_glyph_path(self, glyph: Any, glyph_layer: Any,
                            package: Any, location: Any) -> Any:
        """Return the current-location outline with live component XY offsets."""
        if glyph is None or glyph_layer is None:
            return None
        glyph_id = _read(
            glyph, "fgGlyphId", _read(glyph, "glyphName", _read(glyph, "name", ""))
        )
        try:
            root_key = int(glyph_id)
        except Exception:
            root_key = str(glyph_id or "")
        try:
            path = self._preview_layer_path(
                glyph_layer, package, location, (root_key,), 0
            )
            return None if path is None or path.isEmpty() else path
        except Exception:
            return None

    def _kerning_data(self, font: Any, package: Any) -> tuple[Any, dict[tuple[str, str], float]]:
        cache = getattr(self, "_kerning_cache", None)
        if cache is None:
            cache = {}
            self._kerning_cache = cache
        key = (id(font), _font_path(font))
        if key in cache:
            return cache[key]
        kerning = None
        for source in (package, font):
            try:
                candidate = source.kerning()
            except Exception:
                candidate = _read(source, "kerning", None)
            if candidate is not None:
                kerning = candidate
                break
        lookup = _plain_kerning_map(kerning)
        result = (kerning, lookup)
        cache[key] = result
        return result

    def _kerning_value(self, kerning: Any, lookup: dict[tuple[str, str], float],
                       left_name: str, right_name: str) -> float:
        if not left_name or not right_name:
            return 0.0
        pair = (left_name, right_name)
        if pair in lookup:
            return lookup[pair]
        if kerning is not None:
            try:
                return _num(kerning.get(pair), 0.0)
            except Exception:
                pass
        return 0.0

    def _draw_glyph_line(self, painter: Any, layer: dict[str, Any], text: str,
                         baseline_x: float, baseline_y: float, size: float,
                         color: str, axis_values: dict[str, float]) -> None:
        font = layer.get("font")
        if font is None:
            return
        try:
            import fontlab as fl
            package = fl.flPackage(font)
        except Exception:
            return

        short_location = {}
        tag_location = {}
        for axis in layer.get("axes", []):
            tag = str(axis.get("tag", "") or "").strip()
            if not tag:
                continue
            value = _num(axis_values.get(tag), _num(axis.get("default")))
            short = str(axis.get("short", "") or "").strip()
            axis_object = None
            try:
                axis_object = package.findAxisShort(short) if short else None
                if axis_object is None:
                    axis_object = package.findAxis(tag)
            except Exception:
                pass
            canonical_short = str(_read(axis_object, "shortName", short) or short).strip()
            canonical_tag = str(_read(axis_object, "tag", tag) or tag).strip()
            short_location[canonical_short or canonical_tag] = value
            tag_location[canonical_tag or tag] = value

        location = None
        if short_location:
            try:
                location = fl.flLocation(short_location)
            except Exception:
                try:
                    location = fl.flLocation(tag_location)
                except Exception:
                    location = None
        if location is None:
            try:
                location = package.location()
            except Exception:
                location = fl.flLocation()

        glyph_records = []
        for char in text:
            try:
                glyph = package.findUnicode(ord(char))
            except Exception:
                glyph = None
            if glyph is None:
                glyph_records.append((None, None, char, ""))
                continue
            try:
                # Keep fractional coordinates so small axis changes are visible.
                glyph_layer = glyph.interpolateInstance(location, False)
            except Exception:
                glyph_layer = _read(glyph, "activeLayer", _read(glyph, "bodyLayer", None))
            glyph_records.append((glyph, glyph_layer, char,
                                  str(_read(glyph, "name", "") or "")))

        kerning, kerning_lookup = self._kerning_data(font, package)
        upm = _font_units_per_em(font)
        scale = size / max(upm, 1.0)

        # Apply native FontLab pair kerning before placing the next glyph.
        widths = []
        cursor_units = 0.0
        previous_name = ""
        for glyph, glyph_layer, char, glyph_name in glyph_records:
            if glyph is None:
                advance = upm * (0.32 if char.isspace() else 0.55)
            else:
                advance = _num(
                    _read(glyph_layer, "advanceWidth",
                          _read(glyph, "advanceWidth", upm * 0.5)),
                    upm * 0.5
                )
            if previous_name and glyph_name and not char.isspace():
                cursor_units += self._kerning_value(
                    kerning, kerning_lookup, previous_name, glyph_name
                )
            widths.append((glyph, glyph_layer, char, cursor_units, advance))
            cursor_units += advance
            previous_name = glyph_name if glyph_name and not char.isspace() else ""

        total = cursor_units * scale
        align = layer.get("align", "left")
        line_x = baseline_x - (total / 2.0 if align == "center" else total if align == "right" else 0.0)

        brush = self.owner.gui.QBrush(self.owner.gui.QColor(color))
        for glyph, glyph_layer, char, advance_pos, advance in widths:
            if glyph_layer is None:
                continue
            # Prefer FontLab's occurrence-aware outline tree. Unlike a
            # decomposed layer snapshot, it resolves component placement at
            # this exact variation location for every preview refresh.
            combined_path = self._preview_glyph_path(glyph, glyph_layer, package, location)
            if combined_path is None:
                # Safe non-destructive fallback for ordinary, non-composite
                # outlines on FontLab builds lacking the info-tree query.
                contours = self._preview_plain_contours(glyph_layer)
                if not contours:
                    continue
                combined_path = self.owner.gui.QPainterPath()
                try:
                    combined_path.setFillRule(self.owner.core.Qt.WindingFill)
                except Exception:
                    pass
                for contour in contours:
                    try:
                        combined_path.addPath(contour.path())
                    except Exception:
                        continue
            if combined_path.isEmpty():
                continue
            glyph_saved = False
            try:
                # Fill a combined path once so counters remain holes; a pen-only
                # drawPath produced the pale outline-only appearance.
                painter.save()
                glyph_saved = True
                painter.translate(line_x + advance_pos * scale, baseline_y)
                painter.scale(scale, -scale)
                painter.fillPath(combined_path, brush)
                painter.restore()
                glyph_saved = False
            except Exception:
                if glyph_saved:
                    try:
                        painter.restore()
                    except Exception:
                        pass
                continue

    def paint(self) -> None:
        self.widget.update()

    def _paint_event(self) -> None:
        owner = self.owner
        p = owner.gui.QPainter(self.widget)
        p.setRenderHint(owner.gui.QPainter.Antialiasing, True)
        p.fillRect(self.widget.rect, owner.gui.QColor(owner.colors["panel2"]))
        pad = 20
        width = owner.recording_width
        height = owner.recording_height
        available_w = max(1, _num(_read(self.widget, "width", 1)) - pad * 2 - 20)
        available_h = max(1, _num(_read(self.widget, "height", 1)) - pad * 2 - 20)
        fit = min(available_w / max(1, width), available_h / max(1, height), 1.0)
        view_w, view_h = width * fit, height * fit
        left = (_num(_read(self.widget, "width", 1)) - view_w) / 2.0 + 20
        top = (_num(_read(self.widget, "height", 1)) - view_h) / 2.0 + 20
        frame = owner.core.QRectF(left, top, view_w, view_h)
        p.fillRect(frame, owner.gui.QColor(owner.bg_color))
        p.setPen(owner.gui.QPen(owner.gui.QColor(owner.colors["border"]), 1))
        p.drawRect(frame)
        p.save()
        p.setClipRect(frame)
        p.translate(left, top)
        p.scale(fit, fit)
        if owner.bg_image is not None and not owner.bg_image.isNull():
            p.drawImage(owner.core.QRectF(0, 0, width, height), owner.bg_image)
        rel_t = owner.current_time / max(0.001, owner.duration)
        for layer in owner.layers:
            if not layer.get("visible", True) or layer.get("font") is None:
                continue
            alpha = _interp(layer.get("alpha", []), rel_t, 1.0)
            size = _interp(layer.get("size", []), rel_t, 50.0)
            color = _interp_color(layer.get("color", []), rel_t)
            x = _num(layer["position"].get("x"), width / 2) + _interp(layer.get("x_offset", []), rel_t, 0.0)
            y = _num(layer["position"].get("y"), height / 2) - _interp(layer.get("y_offset", []), rel_t, 0.0)
            axes = {a["tag"]: _interp(layer.get("axis_curves", {}).get(a["tag"], []), rel_t, a["default"]) for a in layer.get("axes", [])}
            p.save()
            p.setOpacity(_clamp(alpha, 0.0, 1.0))
            lines = str(layer.get("text", "")).split("\n")
            line_height = size * 1.2
            first_y = y - (len(lines) - 1) * line_height / 2.0
            for i, line in enumerate(lines):
                self._draw_glyph_line(p, layer, line, x, first_y + i * line_height, size, color, axes)
            p.restore()
        p.restore()
        # rulers around the frame
        p.setPen(owner.gui.QPen(owner.gui.QColor(owner.colors["muted"])))
        for x in range(0, width + 1, 100):
            xx = left + x * fit
            p.drawLine(int(xx), int(top - 9), int(xx), int(top - 2))
            p.drawText(int(xx + 2), int(top - 11), str(x))
        for y in range(0, height + 1, 100):
            yy = top + y * fit
            p.drawLine(int(left - 9), int(yy), int(left - 2), int(yy))
            p.drawText(int(left - 20), int(yy + 4), str(y))
        p.end()


class VideoVarWindow:
    def __init__(self, font: Any, core: Any, gui: Any) -> None:
        self.core, self.gui = core, gui
        self.font = font
        self.fonts = []
        self.dark = False
        self.colors = dict(LIGHT)
        self.delete_mode = False
        self.layers: list[dict[str, Any]] = []
        self.active_index = 0
        self.bg_color = "#ffffff"
        self.bg_image = None
        self.bg_image_path = ""
        self.recording_width, self.recording_height = 800, 600
        self.fps, self.duration, self.current_time = 30, 5.0, 0.0
        self.playing = False
        self._timer = self.core.QTimer()
        self._timer.timeout.connect(self._tick)
        self.window = gui.QDialog(None, core.Qt.Window)
        self.window.setWindowTitle("VideoVar — FontLab 9")
        self.window.setAttribute(core.Qt.WA_DeleteOnClose, True)
        self.window.setAttribute(core.Qt.WA_QuitOnClose, False)
        self.window.resize(1480, 920)
        self.window.setMinimumSize(1080, 700)
        self._build_ui()
        self._refresh_font_list()
        if font is not None:
            self.layers.append(_new_layer(font, 0))
        self._render_layers()
        self._load_layer_controls()
        self._update_theme()
        self.update_preview()
        self.window.finished.connect(lambda *a: self._stop())

    def _label(self, text: str) -> Any:
        w = self.gui.QLabel(text)
        w.setWordWrap(True)
        return w

    def _group(self, title: str, parent_layout: Any) -> tuple[Any, Any]:
        box = self.gui.QGroupBox(title)
        layout = self.gui.QVBoxLayout(box)
        layout.setContentsMargins(10, 12, 10, 10)
        layout.setSpacing(7)
        parent_layout.addWidget(box)
        return box, layout

    def _button(self, text: str, fn: Callable[..., Any], parent: Any = None) -> Any:
        b = self.gui.QPushButton(text, parent)
        b.clicked.connect(lambda *a: fn())
        return b

    def _spin(self, value: float, low: float, high: float, decimals: int = 0, step: float = 1) -> Any:
        if decimals:
            w = self.gui.QDoubleSpinBox()
            w.setDecimals(decimals)
        else:
            w = self.gui.QSpinBox()
        w.setRange(low, high); w.setValue(value); w.setSingleStep(step)
        return w

    def _build_ui(self) -> None:
        root = self.gui.QHBoxLayout(self.window)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(12)
        # Left side: toolbar, timeline and recording canvas.
        left = self.gui.QWidget()
        left_layout = self.gui.QVBoxLayout(left)
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_layout.setSpacing(8)
        toolbar = self.gui.QHBoxLayout()
        self.play_button = self.gui.QPushButton("Воспроизвести")
        self.record_button = self.gui.QPushButton("Запись видео (WebM)")
        toolbar.addWidget(self.play_button); toolbar.addWidget(self.record_button)
        toolbar.addStretch(1)
        self.time_label = self._label("0.00 с")
        toolbar.addWidget(self.time_label)
        left_layout.addLayout(toolbar)
        self.time_slider = self.gui.QSlider(self.core.Qt.Horizontal)
        self.time_slider.setRange(0, 1000)
        self.time_slider.setValue(0)
        left_layout.addWidget(self.time_slider)
        self.preview = PreviewWidget(self)
        left_layout.addWidget(self.preview.widget, 1)
        self.progress = self.gui.QProgressBar()
        self.progress.setVisible(False)
        left_layout.addWidget(self.progress)
        root.addWidget(left, 1)
        # Right side: same control groups and order as videovar.html.
        scroll = self.gui.QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setMinimumWidth(430); scroll.setMaximumWidth(470)
        panel = self.gui.QWidget()
        self.panel_layout = self.gui.QVBoxLayout(panel)
        self.panel_layout.setContentsMargins(2, 2, 2, 2)
        self.panel_layout.setSpacing(9)
        scroll.setWidget(panel)
        root.addWidget(scroll)

        _, layer_layout = self._group("Слои", self.panel_layout)
        self.layers_host = self.gui.QWidget()
        self.layers_layout = self.gui.QVBoxLayout(self.layers_host)
        self.layers_layout.setContentsMargins(0, 0, 0, 0); self.layers_layout.setSpacing(4)
        layer_layout.addWidget(self.layers_host)
        layer_layout.addWidget(self._button("+ Добавить слой", self.add_layer))

        _, text_layout = self._group("Текст", self.panel_layout)
        self.font_button = self._button("Выбрать шрифт для активного слоя", self.choose_layer_font)
        text_layout.addWidget(self.font_button)
        self.font_name_label = self._label("Шрифт не выбран")
        text_layout.addWidget(self.font_name_label)
        self.text_edit = self.gui.QPlainTextEdit()
        self.text_edit.setPlainText("Наберите свой текст.")
        self.text_edit.setMaximumHeight(76)
        text_layout.addWidget(self._label("Текст для анимации:")); text_layout.addWidget(self.text_edit)
        align_row = self.gui.QHBoxLayout()
        self.align_buttons = {}
        for key, caption in (("left", "Слева"), ("center", "По центру"), ("right", "Справа")):
            b = self.gui.QPushButton(caption); b.setCheckable(True)
            b.clicked.connect(lambda checked=False, k=key: self.set_alignment(k))
            self.align_buttons[key] = b; align_row.addWidget(b)
        text_layout.addLayout(align_row)
        bg_row = self.gui.QHBoxLayout()
        self.bg_button = self._button("Цвет фона…", self.choose_bg_color)
        self.bg_image_button = self._button("Фоновое изображение…", self.choose_bg_image)
        self.bg_remove_button = self._button("Удалить фон", self.remove_bg_image)
        bg_row.addWidget(self.bg_button); bg_row.addWidget(self.bg_image_button); bg_row.addWidget(self.bg_remove_button)
        text_layout.addLayout(bg_row)

        _, mode_layout = self._group("Режим работы с точками", self.panel_layout)
        self.delete_checkbox = self.gui.QCheckBox("Удаление (выключено — добавление и редактирование)")
        self.delete_checkbox.stateChanged.connect(self._delete_mode_changed)
        mode_layout.addWidget(self.delete_checkbox)

        _, alpha_layout = self._group("Прозрачность слоя", self.panel_layout)
        self.alpha_curve = None; self.alpha_host = self.gui.QWidget(); self.alpha_layout = self.gui.QVBoxLayout(self.alpha_host)
        self.alpha_layout.setContentsMargins(0,0,0,0); alpha_layout.addWidget(self.alpha_host)

        _, color_layout = self._group("Цвет текста", self.panel_layout)
        self.color_curve = None; self.color_host = self.gui.QWidget(); self.color_layout = self.gui.QVBoxLayout(self.color_host)
        self.color_layout.setContentsMargins(0,0,0,0); color_layout.addWidget(self.color_host)
        color_pick_row = self.gui.QHBoxLayout()
        self.selected_color_button = self._button("Цвет активной точки…", self.choose_curve_color)
        color_pick_row.addWidget(self.selected_color_button); color_layout.addLayout(color_pick_row)

        _, size_layout = self._group("Размер шрифта", self.panel_layout)
        self.size_host = self.gui.QWidget(); self.size_layout = self.gui.QVBoxLayout(self.size_host); self.size_layout.setContentsMargins(0,0,0,0)
        size_layout.addWidget(self.size_host)

        _, position_layout = self._group("Анимация позиции текста", self.panel_layout)
        self.x_host = self.gui.QWidget(); self.x_layout = self.gui.QVBoxLayout(self.x_host); self.x_layout.setContentsMargins(0,0,0,0)
        self.y_host = self.gui.QWidget(); self.y_layout = self.gui.QVBoxLayout(self.y_host); self.y_layout.setContentsMargins(0,0,0,0)
        position_layout.addWidget(self._label("Горизонтальное смещение (px)")); position_layout.addWidget(self.x_host)
        position_layout.addWidget(self._label("Вертикальное смещение (px)")); position_layout.addWidget(self.y_host)

        _, axes_layout = self._group("Оси вариаций", self.panel_layout)
        self.axes_host = self.gui.QWidget(); self.axes_layout = self.gui.QVBoxLayout(self.axes_host); self.axes_layout.setContentsMargins(0,0,0,0)
        axes_layout.addWidget(self.axes_host)

        _, settings_layout = self._group("Настройки записи", self.panel_layout)
        row = self.gui.QGridLayout()
        self.width_spin = self._spin(800, 100, 4000); self.height_spin = self._spin(600, 100, 4000)
        self.fps_spin = self._spin(30, 1, 90); self.duration_spin = self._spin(5, 1, 7200)
        for r, (label, widget) in enumerate((("Ширина кадра", self.width_spin), ("Высота кадра", self.height_spin), ("Кадров в секунду", self.fps_spin), ("Длительность (сек.)", self.duration_spin))):
            row.addWidget(self._label(label), r // 2, (r % 2) * 2)
            row.addWidget(widget, r // 2, (r % 2) * 2 + 1)
        settings_layout.addLayout(row)
        settings_layout.addWidget(self._button("Установить размер области записи", self.apply_video_size))

        _, project_layout = self._group("Управление проектом", self.panel_layout)
        project_layout.addWidget(self._button("Новый проект", self.new_project))
        project_layout.addWidget(self._button("Сохранить проект", self.save_project))
        project_layout.addWidget(self._button("Загрузить проект", self.load_project))
        footer = self.gui.QHBoxLayout()
        self.theme_button = self.gui.QPushButton("Сменить тему")
        self.theme_button.clicked.connect(self.toggle_theme)
        self.status_label = self._label("Готово")
        footer.addWidget(self.theme_button); footer.addStretch(1); footer.addWidget(self.status_label)
        self.panel_layout.addLayout(footer)
        self.panel_layout.addStretch(1)

        self.text_edit.textChanged.connect(self._text_changed)
        self.time_slider.valueChanged.connect(self._time_slider_changed)
        self.play_button.clicked.connect(self.toggle_play)
        self.record_button.clicked.connect(self.export_video)
        self.duration_spin.valueChanged.connect(self._duration_changed)

    def _refresh_font_list(self) -> None:
        try:
            import fontlab as fl
            self.fonts = list(fl.AllFonts())
        except Exception:
            self.fonts = [self.font] if self.font is not None else []

    def _font_axes(self, font: Any) -> list[dict[str, Any]]:
        return _font_axes(font)

    def active_layer(self) -> dict[str, Any] | None:
        if 0 <= self.active_index < len(self.layers): return self.layers[self.active_index]
        return None

    def _clear_layout(self, layout: Any) -> None:
        while layout.count():
            item = layout.takeAt(0)
            widget = item.widget()
            child_layout = item.layout()
            if widget is not None: widget.deleteLater()
            if child_layout is not None: self._clear_layout(child_layout)

    def _render_layers(self) -> None:
        self._clear_layout(self.layers_layout)
        for i, layer in enumerate(self.layers):
            row = self.gui.QHBoxLayout()
            select = self.gui.QPushButton(layer.get("name", "Слой"))
            select.setCheckable(True); select.setChecked(i == self.active_index)
            select.clicked.connect(lambda checked=False, ix=i: self.set_active_layer(ix))
            visible = self.gui.QToolButton(); visible.setText("◉" if layer.get("visible", True) else "○")
            visible.setToolTip("Показать/скрыть слой")
            visible.clicked.connect(lambda checked=False, ix=i: self.toggle_layer_visibility(ix))
            remove = self.gui.QToolButton(); remove.setText("×"); remove.setToolTip("Удалить слой")
            remove.clicked.connect(lambda checked=False, ix=i: self.remove_layer(ix))
            row.addWidget(select, 1); row.addWidget(visible); row.addWidget(remove)
            row_widget = self.gui.QWidget(); row_widget.setLayout(row)
            self.layers_layout.addWidget(row_widget)
        self.layers_layout.addStretch(1)

    def add_layer(self) -> None:
        layer = _new_layer(self.font, len(self.layers))
        if self.layers:
            src = self.active_layer() or self.layers[-1]
            layer["text"] = src.get("text", "")
            layer["position"] = dict(src.get("position", {}))
        self.layers.append(layer); self.active_index = len(self.layers) - 1
        self._render_layers(); self._load_layer_controls(); self.update_preview()

    def remove_layer(self, index: int) -> None:
        if len(self.layers) <= 1:
            self.status_label.setText("Нельзя удалить последний слой."); return
        self.layers.pop(index)
        self.active_index = min(self.active_index, len(self.layers) - 1)
        self._render_layers(); self._load_layer_controls(); self.update_preview()

    def set_active_layer(self, index: int) -> None:
        self.save_active_layer()
        self.active_index = index
        self._render_layers(); self._load_layer_controls(); self.update_preview()

    def toggle_layer_visibility(self, index: int) -> None:
        self.layers[index]["visible"] = not self.layers[index].get("visible", True)
        self._render_layers(); self.update_preview()

    def save_active_layer(self) -> None:
        layer = self.active_layer()
        if layer is None: return
        layer["text"] = self.text_edit.toPlainText()

    def _load_layer_controls(self) -> None:
        layer = self.active_layer()
        if layer is None: return
        self.text_edit.blockSignals(True); self.text_edit.setPlainText(layer.get("text", "")); self.text_edit.blockSignals(False)
        for key, b in self.align_buttons.items(): b.setChecked(layer.get("align") == key)
        self.font_name_label.setText(_font_label(layer.get("font")) if layer.get("font") is not None else "Шрифт не выбран")
        for layout in (self.alpha_layout, self.color_layout, self.size_layout, self.x_layout, self.y_layout, self.axes_layout): self._clear_layout(layout)
        self.alpha_curve = CurveEditor(self, layer["alpha"], "alpha", 0.0, 1.0, 1.0); self.alpha_layout.addWidget(self.alpha_curve.widget); self.alpha_curve.paint()
        self.color_curve = ColorCurveEditor(self, layer["color"]); self.color_layout.addWidget(self.color_curve.widget); self.color_curve.paint()
        self.size_curve = CurveEditor(self, layer["size"], "size", 1.0, 1000.0, 50.0); self.size_layout.addWidget(self.size_curve.widget); self.size_curve.paint()
        self.x_curve = CurveEditor(self, layer["x_offset"], "x", -2000.0, 2000.0, 0.0); self.x_layout.addWidget(self.x_curve.widget); self.x_curve.paint()
        self.y_curve = CurveEditor(self, layer["y_offset"], "y", -2000.0, 2000.0, 0.0); self.y_layout.addWidget(self.y_curve.widget); self.y_curve.paint()
        for axis in layer.get("axes", []):
            tag = axis["tag"]
            box = self.gui.QGroupBox("%s (%s)  [%g … %g]" % (axis.get("name", tag), tag, axis["min"], axis["max"]))
            lay = self.gui.QVBoxLayout(box); lay.setContentsMargins(6, 7, 6, 6)
            curve = CurveEditor(self, layer["axis_curves"].setdefault(tag, [{"t":0,"v":axis["default"]},{"t":1,"v":axis["default"]}]), tag, axis["min"], axis["max"], axis["default"])
            lay.addWidget(curve.widget); curve.paint(); self.axes_layout.addWidget(box)
        if not layer.get("axes"):
            self.axes_layout.addWidget(self._label("У выбранного шрифта нет вариативных осей."))

    def choose_layer_font(self) -> None:
        self._refresh_font_list()
        if not self.fonts:
            self.status_label.setText("В FontLab нет доступных открытых шрифтов."); return
        names = [_font_label(f) for f in self.fonts]
        current = self.active_layer().get("font") if self.active_layer() else None
        current_ix = next((i for i, f in enumerate(self.fonts) if f is current), 0)
        value, ok = self.gui.QInputDialog.getItem(self.window, "Шрифт слоя", "Выберите один из открытых в FontLab шрифтов:", names, current_ix, False)
        if not ok: return
        ix = names.index(str(value))
        layer = self.active_layer()
        if layer is None: return
        layer["font"] = self.fonts[ix]; layer["font_path"] = _font_path(self.fonts[ix])
        layer["axes"] = self._font_axes(self.fonts[ix])
        layer["axis_curves"] = {a["tag"]:[{"t":0.0,"v":a["default"]},{"t":1.0,"v":a["default"]}] for a in layer["axes"]}
        self._load_layer_controls(); self.update_preview(); self.status_label.setText("Шрифт слоя изменён.")

    def set_alignment(self, key: str) -> None:
        layer = self.active_layer()
        if layer is not None: layer["align"] = key
        for k, b in self.align_buttons.items(): b.setChecked(k == key)
        self.update_preview(); self.save_active_layer()

    def _text_changed(self) -> None:
        self.save_active_layer(); self.update_preview()

    def _delete_mode_changed(self, state: int) -> None:
        self.delete_mode = bool(state); self.update_preview()

    def _select_curve_color(self, color: str) -> None:
        self.selected_curve_color = color

    def choose_curve_color(self) -> None:
        layer = self.active_layer()
        if not layer or not layer["color"]: return
        ix = getattr(self.color_curve, "selected", 0)
        ix = max(0, min(ix, len(layer["color"]) - 1))
        initial = str(layer["color"][ix].get("color", "#202020"))
        chosen = self.gui.QColorDialog.getColor(self.gui.QColor(initial), self.window, "Цвет текста")
        if chosen.isValid():
            layer["color"][ix]["color"] = chosen.name(); self.color_curve.paint(); self.update_preview(); self.save_active_layer()

    def choose_bg_color(self) -> None:
        c = self.gui.QColorDialog.getColor(self.gui.QColor(self.bg_color), self.window, "Цвет фона")
        if c.isValid(): self.bg_color = c.name(); self.update_preview()

    def choose_bg_image(self) -> None:
        path = self.gui.QFileDialog.getOpenFileName(self.window, "Фоновое изображение", "", "Images (*.png *.jpg *.jpeg *.bmp *.gif)")
        if isinstance(path, (tuple, list)): path = path[0] if path else ""
        if not path: return
        image = self.gui.QImage(str(path))
        if image.isNull(): self._error("Не удалось загрузить изображение", RuntimeError(str(path))); return
        self.bg_image, self.bg_image_path = image, str(path); self.update_preview()

    def remove_bg_image(self) -> None:
        self.bg_image = None; self.bg_image_path = ""; self.update_preview()

    def apply_video_size(self) -> None:
        self.recording_width = int(_read(self.width_spin, "value", 800)); self.recording_height = int(_read(self.height_spin, "value", 600))
        for layer in self.layers:
            if not layer.get("position") or layer["position"].get("x") == 400.0: layer["position"]["x"] = self.recording_width / 2
            if not layer.get("position") or layer["position"].get("y") == 300.0: layer["position"]["y"] = self.recording_height / 2
        self.update_preview(); self.status_label.setText("Размер области записи обновлён.")

    def _duration_changed(self, value: Any) -> None:
        self.duration = max(0.1, _num(value, 5.0)); self.current_time = min(self.current_time, self.duration); self.update_preview()

    def _time_slider_changed(self, value: int) -> None:
        self.current_time = self.duration * int(value) / 1000.0
        self.update_preview()

    def update_preview(self) -> None:
        self.duration = _num(_read(self.duration_spin, "value", 5.0), 5.0) if hasattr(self, "duration_spin") else self.duration
        self.fps = int(_read(self.fps_spin, "value", 30)) if hasattr(self, "fps_spin") else self.fps
        if hasattr(self, "preview"):
            self.time_label.setText("%.2f с" % self.current_time)
            self.preview.widget.update()

    def toggle_play(self) -> None:
        if self.playing: self._stop(); return
        self.duration = max(0.1, _num(_read(self.duration_spin, "value", 5.0), 5.0))
        self.playing = True; self.start_ms = _num(self.core.QDateTime.currentMSecsSinceEpoch())
        self.play_button.setText("Остановить"); self._timer.start(16)

    def _tick(self) -> None:
        now = _num(self.core.QDateTime.currentMSecsSinceEpoch())
        self.current_time = (now - self.start_ms) / 1000.0
        if self.current_time >= self.duration:
            self.current_time = self.duration; self._stop()
        self.time_slider.blockSignals(True); self.time_slider.setValue(round(1000 * self.current_time / max(0.001, self.duration))); self.time_slider.blockSignals(False)
        self.update_preview()

    def _stop(self) -> None:
        self.playing = False
        try: self._timer.stop()
        except Exception: pass
        if hasattr(self, "play_button"): self.play_button.setText("Воспроизвести")

    def _layer_axis_values(self, layer: dict[str, Any], t: float) -> dict[str, float]:
        return {a["tag"]: _interp(layer.get("axis_curves", {}).get(a["tag"], []), t, a["default"]) for a in layer.get("axes", [])}

    def _project_data(self) -> dict[str, Any]:
        serial_layers = []
        for layer in self.layers:
            item = {k: v for k, v in layer.items() if k not in ("font",)}
            item["font_path"] = _font_path(layer.get("font")) or item.get("font_path", "")
            serial_layers.append(item)
        return {"schema": PROJECT_SCHEMA, "version": PROJECT_VERSION,
                "layers": serial_layers, "active_layer": self.active_index,
                "background_color": self.bg_color, "background_image": self.bg_image_path,
                "width": self.recording_width, "height": self.recording_height,
                "fps": self.fps, "duration": self.duration}

    def save_project(self) -> None:
        path = self.gui.QFileDialog.getSaveFileName(self.window, "Сохранить проект VideoVar", "VideoVar.vvproj", "VideoVar project (*.vvproj);;JSON (*.json)")
        if isinstance(path, (tuple, list)): path = path[0] if path else ""
        if not path: return
        if not os.path.splitext(str(path))[1]: path = str(path) + ".vvproj"
        try:
            with open(str(path), "w", encoding="utf-8") as f: json.dump(self._project_data(), f, ensure_ascii=False, indent=2)
            self.status_label.setText("Проект сохранён: " + str(path))
        except Exception as e: self._error("Не удалось сохранить проект", e)

    def load_project(self) -> None:
        path = self.gui.QFileDialog.getOpenFileName(self.window, "Загрузить проект VideoVar", "", "VideoVar project (*.vvproj *.json)")
        if isinstance(path, (tuple, list)): path = path[0] if path else ""
        if not path: return
        try:
            with open(str(path), "r", encoding="utf-8") as f: data = json.load(f)
            if data.get("schema") != PROJECT_SCHEMA: raise ValueError("Файл не является проектом VideoVar.")
            self._refresh_font_list()
            fonts_by_path = {_font_path(f): f for f in self.fonts if _font_path(f)}
            restored = []
            for raw in data.get("layers", []):
                item = dict(raw); item.setdefault("align", "left"); item["font"] = fonts_by_path.get(item.get("font_path", ""))
                if item["font"] is not None:
                    item["axes"] = _font_axes(item["font"])
                    for ax in item["axes"]:
                        item.setdefault("axis_curves", {}).setdefault(ax["tag"], [{"t":0.0,"v":ax["default"]},{"t":1.0,"v":ax["default"]}])
                else: item["axes"] = []
                restored.append(item)
            if not restored: raise ValueError("В проекте нет слоёв.")
            self.layers = restored; self.active_index = min(int(data.get("active_layer", 0)), len(restored)-1)
            self.bg_color = str(data.get("background_color", "#ffffff"))
            self.bg_image_path = str(data.get("background_image", ""))
            self.bg_image = self.gui.QImage(self.bg_image_path) if self.bg_image_path and os.path.exists(self.bg_image_path) else None
            self.recording_width = int(data.get("width", 800)); self.recording_height = int(data.get("height", 600))
            self.width_spin.setValue(self.recording_width); self.height_spin.setValue(self.recording_height)
            self.fps_spin.setValue(int(data.get("fps", 30))); self.duration_spin.setValue(float(data.get("duration", 5)))
            self.duration = float(data.get("duration", 5)); self._render_layers(); self._load_layer_controls(); self.update_preview()
            self.status_label.setText("Проект загружен. Шрифты должны быть открыты в FontLab.")
        except Exception as e: self._error("Не удалось открыть проект", e)

    def new_project(self) -> None:
        if self.gui.QMessageBox.question(self.window, "Новый проект", "Создать новый проект? Текущий несохранённый проект будет заменён.", self.gui.QMessageBox.Yes | self.gui.QMessageBox.No, self.gui.QMessageBox.No) != self.gui.QMessageBox.Yes:
            return
        self.layers = [_new_layer(self.font, 0)] if self.font is not None else []
        self.active_index = 0; self.bg_color = "#ffffff"; self.bg_image = None; self.bg_image_path = ""
        self.current_time = 0.0; self._render_layers()
        if self.layers: self._load_layer_controls()
        self.update_preview(); self.status_label.setText("Создан новый проект.")

    def _render_to_image(self, t: float) -> Any:
        image = self.gui.QImage(self.recording_width, self.recording_height, self.gui.QImage.Format_ARGB32)
        image.fill(self.gui.QColor(self.bg_color))
        painter = self.gui.QPainter(image)
        painter.setRenderHint(self.gui.QPainter.Antialiasing, True)
        if self.bg_image is not None and not self.bg_image.isNull(): painter.drawImage(self.core.QRectF(0, 0, self.recording_width, self.recording_height), self.bg_image)
        rel_t = t / max(0.001, self.duration)
        for layer in self.layers:
            if not layer.get("visible", True) or layer.get("font") is None: continue
            painter.save(); painter.setOpacity(_clamp(_interp(layer.get("alpha", []), rel_t, 1.0), 0, 1))
            size = _interp(layer.get("size", []), rel_t, 50.0); color = _interp_color(layer.get("color", []), rel_t)
            x = _num(layer["position"].get("x"), self.recording_width/2) + _interp(layer.get("x_offset", []), rel_t, 0)
            y = _num(layer["position"].get("y"), self.recording_height/2) - _interp(layer.get("y_offset", []), rel_t, 0)
            axes = self._layer_axis_values(layer, rel_t)
            lines = str(layer.get("text", "")).split("\n"); line_height = size * 1.2
            for i, line in enumerate(lines): self.preview._draw_glyph_line(painter, layer, line, x, y - (len(lines)-1)*line_height/2 + i*line_height, size, color, axes)
            painter.restore()
        painter.end()
        return image

    def _image_bytes(self, image: Any) -> bytes:
        rgb = image.convertToFormat(self.gui.QImage.Format_RGB888)
        bits = rgb.bits()
        stride = int(rgb.bytesPerLine())
        height = int(_read(rgb, "height", 0))
        width = int(_read(rgb, "width", 0))
        size = stride * height
        try: raw = bits.asstring(size)
        except Exception: raw = bytes(bits[:size])
        row_bytes = width * 3
        if stride == row_bytes:
            return raw
        return b"".join(raw[y * stride:y * stride + row_bytes] for y in range(height))

    def export_video(self) -> None:
        try:
            import imageio_ffmpeg
        except Exception as e:
            self._error("Не найден видеокодер", RuntimeError("Установите imageio-ffmpeg в Python 3.11 FontLab. " + str(e))); return
        path = self.gui.QFileDialog.getSaveFileName(self.window, "Записать видео", "VideoVar.webm", "WebM video (*.webm)")
        if isinstance(path, (tuple, list)): path = path[0] if path else ""
        if not path: return
        if not str(path).lower().endswith(".webm"): path = str(path) + ".webm"
        self._stop(); self.save_active_layer()
        fps = int(_read(self.fps_spin, "value", 30)); duration = float(_read(self.duration_spin, "value", 5.0)); frames = max(1, round(fps * duration))
        self.recording_width = int(_read(self.width_spin, "value", 800)); self.recording_height = int(_read(self.height_spin, "value", 600)); self.duration = duration
        writer = None
        self.record_button.setEnabled(False); self.progress.setVisible(True); self.progress.setRange(0, frames); self.progress.setValue(0)
        try:
            writer = imageio_ffmpeg.write_frames(str(path), (self.recording_width, self.recording_height), fps=fps, codec="libvpx-vp9", pix_fmt_in="rgb24", pix_fmt_out="yuv420p", macro_block_size=1, ffmpeg_log_level="error", output_params=["-crf", "30", "-b:v", "0"])
            writer.send(None)
            for i in range(frames + 1):
                t = duration * i / frames
                frame = self._render_to_image(t)
                writer.send(self._image_bytes(frame)); self.progress.setValue(i)
                self.gui.QApplication.processEvents()
            writer.close(); writer = None
            if not os.path.exists(str(path)) or os.path.getsize(str(path)) <= 0: raise RuntimeError("FFmpeg не создал видеофайл.")
            self.status_label.setText("Видео записано: " + str(path))
        except Exception as e: self._error("Ошибка записи видео", e)
        finally:
            if writer is not None:
                try: writer.close()
                except Exception: pass
            self.record_button.setEnabled(True); self.progress.setVisible(False); self.update_preview()

    def toggle_theme(self) -> None:
        self.dark = not self.dark; self.colors = dict(DARK if self.dark else LIGHT); self._update_theme()
        for curve in (self.alpha_curve, self.size_curve, self.x_curve, self.y_curve):
            if curve: curve.paint()
        if self.color_curve: self.color_curve.paint()
        self.update_preview()

    def _update_theme(self) -> None:
        c = self.colors
        self.window.setStyleSheet("""
            QDialog { background: %(window)s; color: %(text)s; }
            QWidget { color: %(text)s; font-size: 12px; }
            QGroupBox { background: %(panel)s; border: 1px solid %(border)s; border-radius: 6px; margin-top: 8px; padding-top: 8px; font-weight: 600; }
            QGroupBox::title { subcontrol-origin: margin; left: 10px; padding: 0 4px; }
            QPushButton, QToolButton { background: %(panel2)s; border: 1px solid %(border)s; border-radius: 4px; padding: 5px 8px; }
            QPushButton:hover, QToolButton:hover { background: %(selection)s; }
            QPushButton:checked { background: %(selection)s; border-color: %(accent)s; }
            QPlainTextEdit, QSpinBox, QDoubleSpinBox, QListWidget, QComboBox { background: %(input)s; border: 1px solid %(border)s; border-radius: 4px; padding: 4px; }
            QScrollArea { border: none; background: transparent; }
            QCheckBox { spacing: 6px; }
            QSlider::groove:horizontal { height: 4px; background: %(border)s; border-radius: 2px; }
            QSlider::handle:horizontal { width: 12px; margin: -5px 0; background: %(accent)s; border-radius: 6px; }
            QProgressBar { border: 1px solid %(border)s; border-radius: 4px; text-align: center; }
            QProgressBar::chunk { background: %(accent)s; }
        """ % c)

    def _error(self, title: str, error: Exception) -> None:
        self.status_label.setText(title + ": " + str(error))
        self.gui.QMessageBox.warning(self.window, title, str(error))


def main() -> Any:
    try:
        import fontlab as fl
        from PythonQt import QtCore, QtGui
        font = fl.CurrentFont()
        if font is None:
            QtGui.QMessageBox.information(None, APP_TITLE, "Откройте вариативный шрифт в FontLab 9 и запустите VideoVar снова.")
            return None
        # Controller is kept in sys.__dict__ to survive PythonQt callback lifetimes.
        old = sys.__dict__.get(STATE_KEY)
        if isinstance(old, dict):
            try:
                old.get("controller").window.close()
            except Exception: pass
        controller = VideoVarWindow(font, QtCore, QtGui)
        sys.__dict__[STATE_KEY] = {"controller": controller, "window": controller.window}
        controller.window.show(); controller.window.raise_(); controller.window.activateWindow()
        return controller.window
    except Exception as error:
        message = "%s could not start: %s\n\n%s" % (APP_TITLE, error, traceback.format_exc())
        try:
            from PythonQt import QtGui
            QtGui.QMessageBox.critical(None, APP_TITLE, message)
        except Exception: print(message)
        return None


if __name__ == "__main__":
    main()