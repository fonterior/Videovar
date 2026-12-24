# Changelog

All notable changes to VideoVar are documented in this file.

## [v0.4.4] — 2026-12-24 — First public GitHub release

### Русский

Первая публичная публикация репозитория VideoVar с версиями для FontLab 8 и FontLab 9.

В релиз входят два скрипта:

- `FontLab8/VideoVarFL8.py` — сборка для FontLab 8, версия скрипта `0.4.4-fontlab8-9`.
- `FontLab9/VideoVar.py` — сборка для FontLab 9, версия скрипта `0.4.0`.

Основные возможности:

- Несколько текстовых слоёв с независимыми настройками.
- Анимация вариативных осей шрифта с помощью кривых ключевых кадров.
- Анимация размера, прозрачности, цвета, положения и интерлиньяжа.
- Предпросмотр и управление временем анимации.
- Направляющие, выравнивание текста, цвет фона и фоновое изображение.
- Сохранение и загрузка проектов `.vvproj`.
- Экспорт AVI с PNG, JPEG или несжатыми кадрами.
- Русский и английский интерфейс, светлая и тёмная темы.

### English

First public release of the VideoVar repository, including scripts for FontLab 8 and FontLab 9.

This release contains two scripts:

- `FontLab8/VideoVarFL8.py` — FontLab 8 build, script version `0.4.4-fontlab8-9`.
- `FontLab9/VideoVar.py` — FontLab 9 build, script version `0.4.0`.

Main features:

- Multiple text layers with independent settings.
- Variable-font axis animation using editable keyframe curves.
- Animated text size, opacity, color, position and line spacing.
- Animation preview and timeline controls.
- Guides, text alignment, background color and background image.
- Save and load `.vvproj` projects.
- AVI export with PNG, JPEG or uncompressed frames.
- Russian and English UI, with light and dark themes.

### Known limitations / Известные ограничения

- Full OpenType shaping (including GSUB/GPOS features, ligatures and contextual substitutions) is not implemented.
- AVI export is limited to 4 GB per file.
- MP4, WebM and audio export are not available.
