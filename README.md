# VideoVar

**Variable-font animation for FontLab 9**  
[Русский](#русский) · [English](#english)

VideoVar is a native FontLab 9 Python script for designing text animations with variable fonts and exporting them as AVI video.

**FontLab 9 · Python 3.11 · PythonQt · MIT License**

<p align="center">
  <img src="VideoVar.png" alt="VideoVar interface in FontLab 9" width="1000">
</p>
<p align="center"><em>Интерфейс VideoVar в FontLab 9 · VideoVar interface in FontLab 9</em></p>

---

## Русский

VideoVar позволяет анимировать текст с помощью вариативных осей шрифта и настраиваемых кривых ключевых кадров. Предпросмотр и экспорт используют контуры и интерполяцию FontLab, а отрисовка кадров выполняется средствами Qt.

### Возможности

- **Несколько слоёв текста.** Для каждого слоя можно выбрать любой шрифт, открытый в FontLab, задать собственный текст, выравнивание и видимость.
- **Анимация вариативных осей.** Каждая ось шрифта получает собственную кривую ключевых кадров.
- **Кривые параметров слоя.** Можно анимировать размер текста, прозрачность, цвет, горизонтальное и вертикальное смещение, а также интерлиньяж.
- **Предпросмотр и временная шкала.** Воспроизведение, пауза, переход к началу и концу, перемещение по времени.
- **Фон и композиция.** Сплошной цвет или фоновое изображение, направляющие, выравнивание текста слева, по центру или справа.
- **Экспорт AVI.** Кадры PNG без потерь, JPEG или несжатые кадры.
- **Проекты VideoVar.** Сохранение и загрузка настроек, слоёв, кривых, направляющих и параметров видео в файлы `.vvproj`.
- **Русский и английский интерфейс**, светлая и тёмная темы.

### Требования

- FontLab 9.
- Хотя бы один вариативный шрифт, открытый в FontLab.
- Отдельная установка Python и сторонних Python-пакетов не требуется: скрипт использует встроенный Python FontLab и PythonQt.

### Установка и запуск

**Быстрый запуск**

1. Скачайте файл [FontLab9/VideoVar.py](FontLab9/VideoVar.py).
2. В FontLab 9 откройте **Window → Panels → Scripting**.
3. Откройте `VideoVar.py` в редакторе панели и нажмите **Run**.
4. Перед запуском откройте вариативный шрифт. Он будет использован для первого слоя.

**Добавление в меню Script**

Скопируйте `VideoVar.py` в папку `Scripts` пользовательских данных FontLab 9. После копирования обновите список команд через **Script → Refresh Scripts**. Файл появится в меню Script и его можно будет запускать оттуда.

Подробности о встроенной среде и способах запуска скриптов — в [руководстве FontLab 9 по Python scripting](https://help.fontlab.com/fontlab/9/articles/python-scripting/index.html).

### Работа с проектом

1. Откройте вариативный шрифт в FontLab 9 и запустите VideoVar.
2. Настройте текст и кривые ключевых кадров. Точки кривых задают значения параметров во времени.
3. Добавьте слои, если требуется несколько независимо настраиваемых текстовых элементов.
4. Настройте фон, размер кадра, частоту кадров и длительность.
5. Сохраните проект в `.vvproj`, чтобы продолжить работу позднее, или экспортируйте AVI.

При загрузке проекта соответствующие шрифты должны быть открыты в FontLab. Путь к фоновому изображению сохраняется в проекте, поэтому для повторного открытия изображения оно должно оставаться доступным по прежнему пути.

### Экспорт видео

VideoVar экспортирует видео в контейнер AVI. Доступны три варианта записи кадров:

| Режим | Особенности |
| --- | --- |
| PNG | Сжатие без потерь |
| JPEG | Сжатие с потерями, качество кадра 100 |
| Без сжатия | Несжатые 32-битные кадры |

Основные параметры экспорта: ширина и высота кадра, частота кадров и длительность. **Максимальный размер AVI — 4 ГБ.** Несжатый режим быстро занимает место, поэтому перед записью проверьте расчётный размер и свободное место на диске.

Программа создаёт видео без звуковой дорожки. Форматы MP4 и WebM напрямую не экспортируются.

### Известные ограничения

- Текст обрабатывается как последовательность Unicode-символов с поиском соответствующих глифов в FontLab.
- Полноценный OpenType shaping пока не реализован: лигатуры, контекстные подстановки и сложные сценарии GSUB/GPOS не поддерживаются на уровне полноценного текстового движка.
- Используется доступный в FontLab парный кернинг, но это не эквивалентно полной обработке GPOS.
- Для восстановления проекта шрифты должны быть открыты в FontLab; фоновое изображение должно быть доступно по сохранённому пути.

VideoVar предназначен для работы внутри FontLab 9 и не является самостоятельным видеоредактором.

### Версия и лицензия

Первая публикация GitHub: **VideoVar 0.4.0**.  
Лицензия: [MIT](LICENSE). История изменений: [CHANGELOG.md](CHANGELOG.md).

---

## English

VideoVar is a native FontLab 9 Python script for creating text animations driven by variable-font axes and editable keyframe curves. It uses FontLab font data and interpolation for glyph outlines, with Qt handling frame rendering.

### Features

- **Multiple text layers.** Choose any font currently open in FontLab, set independent text, alignment and visibility for each layer.
- **Variable-axis animation.** Each variation axis has its own editable keyframe curve.
- **Animated layer properties.** Animate text size, opacity, color, horizontal and vertical position offsets, and line spacing.
- **Timeline and preview.** Play, pause, jump to the beginning or end, and scrub through the animation.
- **Background and layout tools.** Use a solid background or an image, add guides, and align text left, center or right.
- **AVI export.** Write PNG-compressed lossless frames, JPEG frames, or uncompressed frames.
- **VideoVar projects.** Save and restore layers, curves, guides, background settings and video parameters in `.vvproj` files.
- **Russian and English UI**, with light and dark themes.

### Requirements

- FontLab 9.
- At least one variable font open in FontLab.
- No separate Python installation or third-party Python packages are required. The script runs inside FontLab's bundled Python environment and uses PythonQt.

### Installation and launch

**Quick start**

1. Download [FontLab9/VideoVar.py](FontLab9/VideoVar.py).
2. In FontLab 9, open **Window → Panels → Scripting**.
3. Open `VideoVar.py` in the panel editor and click **Run**.
4. Open a variable font before launching the script. It will be used for the first layer.

**Add VideoVar to the Script menu**

Copy `VideoVar.py` into the `Scripts` folder inside FontLab 9's user data folder. Then refresh the script list using **Script → Refresh Scripts**. VideoVar will appear in the Script menu and can be launched from there.

For details, see the [FontLab 9 Python scripting guide](https://help.fontlab.com/fontlab/9/articles/python-scripting/index.html).

### Workflow

1. Open a variable font in FontLab 9 and launch VideoVar.
2. Set the text and edit the keyframe curves. Curve points define parameter values over time.
3. Add layers when you need multiple independently controlled text elements.
4. Set the background, frame dimensions, frame rate and duration.
5. Save a `.vvproj` project to continue later, or export an AVI file.

Fonts referenced by a project must be open in FontLab when the project is loaded. The project stores the background image path; keep the image available at that path to restore it.

### Video export

VideoVar exports to the AVI container. Three frame-storage modes are available:

| Mode | Description |
| --- | --- |
| PNG | Lossless compression |
| JPEG | Lossy compression, frame quality 100 |
| Uncompressed | Raw 32-bit frames |

You can set frame width and height, frame rate and duration. **The maximum AVI file size is 4 GB.** Uncompressed video can consume disk space quickly, so check the estimated size and available disk space before recording.

The exported video has no audio track. MP4 and WebM are not exported directly.

### Known limitations

- Text is processed as a sequence of Unicode characters, with glyph lookup performed through FontLab.
- Full OpenType shaping is not implemented. Ligatures, contextual substitutions and complex GSUB/GPOS shaping are not supported as they would be by a dedicated text-shaping engine.
- Available FontLab pair kerning is applied, but this is not equivalent to full GPOS processing.
- Fonts must be open in FontLab when restoring a project; the background image must remain available at its saved path.

VideoVar runs inside FontLab 9 and is not a standalone video editor.

### Version and license

First GitHub release: **VideoVar 0.4.0**.  
License: [MIT](LICENSE). See [CHANGELOG.md](CHANGELOG.md) for release notes.
