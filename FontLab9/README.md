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
- Adds an independent native `flTextBlock` to the active FontLab canvas.
- Uses FontLab's own text-layout engine and rendered glyph occurrences.
- Applies an `flLocation` through `flGlyphInfo.setLocation()` to each rendered
  glyph occurrence. This does not change the font's global variation location
  or source glyph data.
- Detects an installed `imageio-ffmpeg` backend and the VP9 / H.264 encoders.
- Can write a short synthetic test video to check the encoder installation.

## Connect the native preview

1. Open a spare Glyph Window for the current font.
2. Switch it to Text mode (`T`) or Metrics mode (`M`).
3. Make that FontLab canvas active.
4. In VideoVar, click **Connect active FontLab window**.

VideoVar adds a separate text block to the selected canvas. It does not replace
the existing text block. Click **Remove native preview** or close VideoVar to
remove only the temporary VideoVar block.

## Not implemented yet

The preview currently uses one text layer and linear interpolation. Multiple
independently animated text layers, editable animation curves, composited
backgrounds, and export of the actual native FontLab preview to WebM/MP4 are
not implemented yet. The encoder test still writes synthetic frames; it does
not record the native canvas.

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
