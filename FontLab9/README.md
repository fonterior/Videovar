# VideoVar for FontLab 9 — preview

This folder contains the first single-file FontLab 9 prototype.

## Platform scope

FontLab 9 is officially supported on Windows and macOS. This script targets
those FontLab platforms; Linux is not listed as a supported FontLab platform.

The video backend is checked at runtime rather than assuming that every
platform build contains the same FFmpeg encoders. The current optional backend
candidate is `imageio-ffmpeg` 0.8.2.

## Install

Copy `VideoVar.py` to a FontLab 9 Scripts folder and run it from the Scripts
menu while a variable font is open.

The script uses FontLab's own `fontlab` API and bundled `PythonQt`. It does
not create another QApplication or event loop.

## Current preview scope — 0.2.0-render-probe

- Reads axis tags, names, minimum/default/maximum values from the current font.
- Lets the user set values and add, update and delete timed keyframes.
- Interpolates axis values linearly between keyframes.
- Saves and opens standalone `.vvproj` JSON project files.
- Does not modify glyph data or save anything into the source font.
- Probes FontLab's native `flCanvas` + `flTextBlock` rendering path inside a
  QWidget owned by the VideoVar dialog.
- Detects an installed `imageio-ffmpeg` backend and the VP9 / H.264 encoders.
- Can write a short synthetic test video to check the encoder installation.

### Native renderer smoke test

Run `VideoVar.py` from FontLab's Scripts menu with a font open, then click
**Test native renderer**. The experimental path creates a detached
`flCanvas`, assigns the in-dialog preview widget to its `viewPort`, initializes
an `flTextBlock`, sends text through `fgSymbolList.setString()`, and paints
with `flTextBlock.drawContent()`.

The test is deliberately contained in VideoVar: it does not ask the user to
open Glyph, Metrics, Text, or Preview windows, and it does not register a
canvas with the workspace. The source font is not edited. This is an API
smoke test, not yet a finished animation renderer; actual display inside
FontLab still needs to be confirmed by running it in the host application.

## Native rendering research

The official API documents `flCanvas.createInstance()`, its writable
`viewPort` QWidget property, `flTextBlock.init(flCanvas)`, and
`flTextBlock.drawContent(QPainter, flCanvas, QRectF)`. The symbol-list API
documents `fgSymbolList.setString()`; per-occurrence overrides are available
through `fgSymbol.setLocation()` and `flGlyphInfo.setLocation()`.

The separate `FontPreviewWidget` in FontLab's Preview panel remains an
alternative, but the VideoVar implementation is currently testing the
detached-canvas route first. It avoids moving or altering the user's Preview
panel.

## Not implemented yet

The native preview probe attempts to render one text block inside VideoVar,
but this path is not confirmed until it is run in FontLab 9. Even after that
test succeeds, multiple independently animated text layers, per-layer
variation locations, editable animation curves, background compositing and
actual VideoVar video export remain to be implemented. The encoder test still
writes synthetic frames.

## Optional video backend

For the encoder test, install `imageio-ffmpeg==0.8.2` into the Python 3.11
environment used by FontLab, not into an unrelated system Python. FontLab's
embedded Python package path is normally under its user-data folder at
`python/3.11/site-packages`; check `sys.path` inside FontLab before choosing
the target directory.

The PyPI wheels include platform-specific FFmpeg executables and are roughly
60 MB. The script probes the installed binary and enables VP9 or H.264 only
when the corresponding encoder is present. No FFmpeg binary is redistributed
by this prototype.

Before distributing a bundled FFmpeg build with VideoVar, review that exact
binary's source, configuration and licence. The Python wrapper's BSD licence
does not replace the FFmpeg binary's own licence obligations.
