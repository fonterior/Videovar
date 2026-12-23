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

## Current preview scope

- Reads axis tags, names, minimum/default/maximum values from the current font.
- Lets the user set values and add, update and delete timed keyframes.
- Interpolates axis values linearly between keyframes.
- Saves and opens standalone `.vvproj` JSON project files.
- Does not modify the font's glyph data or save anything into the source font.
- Detects an installed `imageio-ffmpeg` backend and the VP9 / H.264 encoders.
- Can write a short synthetic test video to check the encoder installation.

The visible preview is still a numeric interpolation readout. The final design
requires a rendered text preview inside the VideoVar window itself. It must not
ask users to open a separate Metrics, Text, or Preview panel.

## Native preview integration research

The FontLab API exposes `fgSymbolList.setString()` for text content and
`fgSymbol.setLocation()` / `flGlyphInfo.setLocation()` for per-occurrence
variation locations. `flTextBlock` exposes a mutable `symbolList()` and
`drawContent()`, but it is a canvas-oriented model. Its documented
`init(flCanvas)` attaches it to a FontLab canvas, so an external Metrics/Text
window is not an acceptable final workflow.

FontLab also has a native Preview panel widget. Its availability and safe
embedding into the VideoVar dialog, including per-layer variation control,
must be verified before it is used. VideoVar should reuse native rendering,
not move the user into another panel.

## Not implemented yet

The preview does not yet render text, manage multiple independently animated
text layers, draw editable animation curves, composite backgrounds, or export
the actual VideoVar animation. The encoder test still writes synthetic frames.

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
