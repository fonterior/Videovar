# Changelog

All notable changes to VideoVar are documented in this file.

## [0.4.0] — 2026-12-24

### Русский

Первая публикация нативной версии VideoVar для FontLab 9.

- Интерфейс на PythonQt с предпросмотром и временной шкалой.
- Несколько текстовых слоёв с независимыми настройками.
- Анимация вариативных осей и параметров текста с помощью кривых ключевых кадров.
- Выравнивание текста, направляющие, цвет фона и фоновое изображение.
- Сохранение и загрузка проектов `.vvproj`.
- Экспорт AVI с PNG, JPEG или несжатыми кадрами.
- Переключение русского и английского интерфейса, светлая и тёмная темы.

### English

First release of the native VideoVar version for FontLab 9.

- PythonQt interface with a live preview and timeline.
- Multiple text layers with independent settings.
- Keyframe animation for variable-font axes and text properties.
- Text alignment, guides, background color and background image.
- Save and load `.vvproj` projects.
- AVI export with PNG, JPEG or uncompressed frames.
- Russian and English interface, with light and dark themes.

### Known limitations / Известные ограничения

- Full OpenType shaping (including GSUB/GPOS features, ligatures and contextual substitutions) is not implemented.
- AVI export is limited to 4 GB per file.
- MP4, WebM and audio export are not available.
