# MenuTitle: VideoVar - Variable Font Animation
# Version: 0.4.4-fontlab8-9
# SPDX-License-Identifier: MIT
"""VideoVar for FontLab 8 and 9.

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
import re
import shutil
import struct
import sys
import traceback
from typing import Any, Callable

APP_TITLE = "VideoVar"
APP_VERSION = "0.4.4-fontlab8-9"
STATE_KEY = "_fonterior_videovar_window"
PROJECT_SCHEMA = "fonterior.videovar.project"
PROJECT_VERSION = 2

LIGHT = {
    "window": "#f2f3f5", "panel": "#ffffff", "panel2": "#f7f8fa",
    "text": "#202124", "muted": "#6b7280", "border": "#d8dce2",
    "accent": "#64748b", "accent_text": "#ffffff", "grid": "#e6e8ec",
    "canvas": "#ffffff", "side": "#f2f3f5", "curve": "#64748b", "point": "#ffffff",
    "point_border": "#475569", "selection": "#e8edf3", "input": "#ffffff",
}
DARK = {
    "window": "#202226", "panel": "#292c31", "panel2": "#24272c",
    "text": "#e7e9ed", "muted": "#a0a6b0", "border": "#41464f",
    "accent": "#9aa7b8", "accent_text": "#17191d", "grid": "#3a3f47",
    "canvas": "#f8f8f8", "side": "#2b2e34", "curve": "#68798e", "point": "#ffffff",
    "point_border": "#475569", "selection": "#39414c", "input": "#202328",
}


PAD = 11  # horizontal and vertical inset of graphs, fits the colour handles
DEFAULT_TEXT = "\u041d\u0430\u0431\u0435\u0440\u0438\u0442\u0435 \u0441\u0432\u043e\u0439 \u0442\u0435\u043a\u0441\u0442."
LANG = ["ru"]


EN = {
    "\u041d\u0435 \u0438\u043d\u0442\u0435\u0440\u043f\u043e\u043b\u0438\u0440\u0443\u0435\u0442\u0441\u044f, \u043f\u043e\u043a\u0430\u0437\u0430\u043d\u0430 \u0431\u0435\u0437 \u0438\u0437\u043c\u0435\u043d\u0435\u043d\u0438\u0439: %s": "Not interpolated, shown unchanged: %s",  # Не интерполируется
    '\u0421\u043b\u043e\u0439 %d': 'Layer %d',  # Слой %d
    '\u0417\u043d\u0430\u0447\u0435\u043d\u0438\u0435 \u0442\u043e\u0447\u043a\u0438': 'Keyframe',  # Значение точки
    '\u0417\u043d\u0430\u0447\u0435\u043d\u0438\u0435 (%g \u2026 %g)': 'Value (%g \u2026 %g)',  # Value (%g … %g)  # Значение (%g … %g)
    '\u0412\u0440\u0435\u043c\u044f, \u0441': 'Time, s',  # Время, с
    '\u0426\u0432\u0435\u0442 \u0442\u043e\u0447\u043a\u0438': 'Keyframe color',  # Цвет точки
    '\u041d\u0430\u043f\u0440\u0430\u0432\u043b\u044f\u044e\u0449\u0430\u044f': 'Guide',  # Направляющая
    '\u041f\u043e\u043b\u043e\u0436\u0435\u043d\u0438\u0435, px': 'Position, px',  # Положение, px
    '\u0423\u0434\u0430\u043b\u0438\u0442\u044c': 'Delete',  # Удалить
    '\u041e\u0441\u0438 \u043d\u0435 \u043f\u0440\u0438\u043c\u0435\u043d\u0435\u043d\u044b: ': 'Axes not applied: ',  # Оси не применены: 
    '\u041e\u0448\u0438\u0431\u043a\u0430 \u043a\u043e\u043d\u0442\u0443\u0440\u0430 %s: %s': 'Outline error %s: %s',  # Ошибка контура %s: %s
    '\u041d\u0435\u043f\u043e\u043b\u043d\u044b\u0439 \u0431\u0443\u0444\u0435\u0440 \u043a\u0430\u0434\u0440\u0430': 'Incomplete frame buffer',  # Неполный буфер кадра
    'Qt \u043d\u0435 \u0441\u043c\u043e\u0433 \u0441\u043e\u0445\u0440\u0430\u043d\u0438\u0442\u044c \u043a\u0430\u0434\u0440. \u0412\u044b\u0431\u0435\u0440\u0438\u0442\u0435 \u0437\u0430\u043f\u0438\u0441\u044c \u0431\u0435\u0437 \u0441\u0436\u0430\u0442\u0438\u044f.': 'Qt could not save the frame. Choose uncompressed recording.',  # Qt не смог сохранить кадр. Выберите запись без сжатия.
    '\u0414\u043e\u0441\u0442\u0438\u0433\u043d\u0443\u0442 \u043f\u0440\u0435\u0434\u0435\u043b AVI \u0432 4 \u0413\u0411. \u0423\u043c\u0435\u043d\u044c\u0448\u0438\u0442\u0435 \u043a\u0430\u0434\u0440, FPS \u0438\u043b\u0438 \u0434\u043b\u0438\u0442\u0435\u043b\u044c\u043d\u043e\u0441\u0442\u044c.': 'The 4 GB AVI limit is reached. Reduce frame size, FPS or duration.',  # Достигнут предел AVI в 4 ГБ. Уменьшите кадр, FPS или длительность.
    '\u041e\u041a': 'OK',  # ОК
    '\u041e\u0442\u043c\u0435\u043d\u0430': 'Cancel',  # Отмена
    '\u0412 \u043d\u0430\u0447\u0430\u043b\u043e': 'Go to start',  # В начало
    '\u0412\u043e\u0441\u043f\u0440\u043e\u0438\u0437\u0432\u0435\u0434\u0435\u043d\u0438\u0435 / \u043f\u0430\u0443\u0437\u0430': 'Play / pause',  # Воспроизведение / пауза
    '\u0412 \u043a\u043e\u043d\u0435\u0446': 'Go to end',  # В конец
    '\u0417\u0430\u043f\u0438\u0441\u044c \u0432\u0438\u0434\u0435\u043e (AVI)': 'Record video (AVI)',  # Запись видео (AVI)
    '\u0414\u043e\u0431\u0430\u0432\u0438\u0442\u044c \u0432\u0435\u0440\u0442\u0438\u043a\u0430\u043b\u044c\u043d\u0443\u044e \u043d\u0430\u043f\u0440\u0430\u0432\u043b\u044f\u044e\u0449\u0443\u044e': 'Add vertical guide',  # Добавить вертикальную направляющую
    '\u0414\u043e\u0431\u0430\u0432\u0438\u0442\u044c \u0433\u043e\u0440\u0438\u0437\u043e\u043d\u0442\u0430\u043b\u044c\u043d\u0443\u044e \u043d\u0430\u043f\u0440\u0430\u0432\u043b\u044f\u044e\u0449\u0443\u044e': 'Add horizontal guide',  # Добавить горизонтальную направляющую
    '\u041f\u043e\u043a\u0430\u0437\u0430\u0442\u044c / \u0441\u043a\u0440\u044b\u0442\u044c \u043d\u0430\u043f\u0440\u0430\u0432\u043b\u044f\u044e\u0449\u0438\u0435': 'Show / hide guides',  # Показать / скрыть направляющие
    '\u0421\u043b\u043e\u0438': 'Layers',  # Слои
    '+ \u0414\u043e\u0431\u0430\u0432\u0438\u0442\u044c \u0441\u043b\u043e\u0439': '+ Add layer',  # + Добавить слой
    '\u0422\u0435\u043a\u0441\u0442': 'Text',  # Текст
    '\u0412\u044b\u0431\u0440\u0430\u0442\u044c \u0448\u0440\u0438\u0444\u0442 \u0434\u043b\u044f \u0430\u043a\u0442\u0438\u0432\u043d\u043e\u0433\u043e \u0441\u043b\u043e\u044f': 'Choose font for the active layer',  # Выбрать шрифт для активного слоя
    '\u0428\u0440\u0438\u0444\u0442 \u043d\u0435 \u0432\u044b\u0431\u0440\u0430\u043d': 'No font selected',  # Шрифт не выбран
    '\u041d\u0430\u0431\u0435\u0440\u0438\u0442\u0435 \u0441\u0432\u043e\u0439 \u0442\u0435\u043a\u0441\u0442.': 'Type your text.',  # Наберите свой текст.
    '\u0422\u0435\u043a\u0441\u0442 \u0434\u043b\u044f \u0430\u043d\u0438\u043c\u0430\u0446\u0438\u0438:': 'Text to animate:',  # Текст для анимации:
    '\u0421\u043b\u0435\u0432\u0430': 'Left',  # Слева
    '\u041f\u043e \u0446\u0435\u043d\u0442\u0440\u0443': 'Center',  # По центру
    '\u0421\u043f\u0440\u0430\u0432\u0430': 'Right',  # Справа
    '\u0426\u0432\u0435\u0442 \u0444\u043e\u043d\u0430\u2026': 'Background color\u2026',  # Background color…  # Цвет фона…
    '\u0424\u043e\u043d\u043e\u0432\u043e\u0435 \u0438\u0437\u043e\u0431\u0440\u0430\u0436\u0435\u043d\u0438\u0435\u2026': 'Background image\u2026',  # Background image…  # Фоновое изображение…
    '\u0423\u0434\u0430\u043b\u0438\u0442\u044c \u0444\u043e\u043d': 'Remove image',  # Удалить фон
    '\u0420\u0435\u0436\u0438\u043c \u0440\u0430\u0431\u043e\u0442\u044b \u0441 \u0442\u043e\u0447\u043a\u0430\u043c\u0438': 'Keyframe mode',  # Режим работы с точками
    '\u0423\u0434\u0430\u043b\u0435\u043d\u0438\u0435 (\u0432\u044b\u043a\u043b\u044e\u0447\u0435\u043d\u043e \u2014 \u0434\u043e\u0431\u0430\u0432\u043b\u0435\u043d\u0438\u0435 \u0438 \u0440\u0435\u0434\u0430\u043a\u0442\u0438\u0440\u043e\u0432\u0430\u043d\u0438\u0435)': 'Delete (off: add and edit)',  # Удаление (выключено - добавление и редактирование)
    '\u041f\u0440\u043e\u0437\u0440\u0430\u0447\u043d\u043e\u0441\u0442\u044c \u0441\u043b\u043e\u044f': 'Layer opacity',  # Прозрачность слоя
    '\u0426\u0432\u0435\u0442 \u0442\u0435\u043a\u0441\u0442\u0430': 'Text color',  # Цвет текста
    '\u0426\u0432\u0435\u0442 \u0430\u043a\u0442\u0438\u0432\u043d\u043e\u0439 \u0442\u043e\u0447\u043a\u0438\u2026': 'Selected keyframe color\u2026',  # Selected keyframe color…  # Цвет активной точки…
    '\u0420\u0430\u0437\u043c\u0435\u0440 \u0448\u0440\u0438\u0444\u0442\u0430': 'Font size',  # Размер шрифта
    '\u0410\u043d\u0438\u043c\u0430\u0446\u0438\u044f \u043f\u043e\u0437\u0438\u0446\u0438\u0438 \u0442\u0435\u043a\u0441\u0442\u0430': 'Text position animation',  # Анимация позиции текста
    '\u0413\u043e\u0440\u0438\u0437\u043e\u043d\u0442\u0430\u043b\u044c\u043d\u043e\u0435 \u0441\u043c\u0435\u0449\u0435\u043d\u0438\u0435 (px)': 'Horizontal offset (px)',  # Горизонтальное смещение (px)
    '\u0412\u0435\u0440\u0442\u0438\u043a\u0430\u043b\u044c\u043d\u043e\u0435 \u0441\u043c\u0435\u0449\u0435\u043d\u0438\u0435 (px)': 'Vertical offset (px)',  # Вертикальное смещение (px)
    '\u0418\u043d\u0442\u0435\u0440\u043b\u0438\u043d\u044c\u044f\u0436 (% \u043e\u0442 \u0440\u043e\u0434\u043d\u043e\u0433\u043e)': 'Line spacing (% of native)',  # Интерлиньяж (% от родного)
    '\u041e\u0441\u0438 \u0432\u0430\u0440\u0438\u0430\u0446\u0438\u0439': 'Variation axes',  # Оси вариаций
    '\u041d\u0430\u0441\u0442\u0440\u043e\u0439\u043a\u0438 \u0437\u0430\u043f\u0438\u0441\u0438': 'Recording settings',  # Настройки записи
    'PNG, \u0431\u0435\u0437 \u043f\u043e\u0442\u0435\u0440\u044c': 'PNG, lossless',  # PNG, без потерь
    'JPEG, \u0441 \u043f\u043e\u0442\u0435\u0440\u044f\u043c\u0438': 'JPEG, lossy',  # JPEG, с потерями
    '\u0411\u0435\u0437 \u0441\u0436\u0430\u0442\u0438\u044f': 'Uncompressed',  # Без сжатия
    '\u0428\u0438\u0440\u0438\u043d\u0430 \u043a\u0430\u0434\u0440\u0430': 'Frame width',  # Ширина кадра
    '\u0412\u044b\u0441\u043e\u0442\u0430 \u043a\u0430\u0434\u0440\u0430': 'Frame height',  # Высота кадра
    '\u041a\u0430\u0434\u0440\u043e\u0432 \u0432 \u0441\u0435\u043a\u0443\u043d\u0434\u0443': 'Frames per second',  # Кадров в секунду
    '\u0414\u043b\u0438\u0442\u0435\u043b\u044c\u043d\u043e\u0441\u0442\u044c (\u0441\u0435\u043a.)': 'Duration (s)',  # Длительность (сек.)
    '\u0421\u0436\u0430\u0442\u0438\u0435 \u0432\u0438\u0434\u0435\u043e': 'Video compression',  # Сжатие видео
    '\u0423\u0441\u0442\u0430\u043d\u043e\u0432\u0438\u0442\u044c \u0440\u0430\u0437\u043c\u0435\u0440 \u043e\u0431\u043b\u0430\u0441\u0442\u0438 \u0437\u0430\u043f\u0438\u0441\u0438': 'Apply frame size',  # Установить размер области записи
    '\u0423\u043f\u0440\u0430\u0432\u043b\u0435\u043d\u0438\u0435 \u043f\u0440\u043e\u0435\u043a\u0442\u043e\u043c': 'Project',  # Управление проектом
    '\u041d\u043e\u0432\u044b\u0439 \u043f\u0440\u043e\u0435\u043a\u0442': 'New project',  # Новый проект
    '\u0421\u043e\u0445\u0440\u0430\u043d\u0438\u0442\u044c \u043f\u0440\u043e\u0435\u043a\u0442': 'Save project',  # Сохранить проект
    '\u0417\u0430\u0433\u0440\u0443\u0437\u0438\u0442\u044c \u043f\u0440\u043e\u0435\u043a\u0442': 'Load project',  # Загрузить проект
    '\u0421\u043c\u0435\u043d\u0438\u0442\u044c \u0442\u0435\u043c\u0443': 'Switch theme',  # Сменить тему
    '\u0413\u043e\u0442\u043e\u0432\u043e': 'Ready',  # Готово
    '\u0421\u043b\u043e\u0439': 'Layer',  # Слой
    '\u041f\u043e\u043a\u0430\u0437\u0430\u0442\u044c/\u0441\u043a\u0440\u044b\u0442\u044c \u0441\u043b\u043e\u0439': 'Show / hide layer',  # Показать/скрыть слой
    '\u0423\u0434\u0430\u043b\u0438\u0442\u044c \u0441\u043b\u043e\u0439': 'Delete layer',  # Удалить слой
    '\u041d\u0435\u043b\u044c\u0437\u044f \u0443\u0434\u0430\u043b\u0438\u0442\u044c \u043f\u043e\u0441\u043b\u0435\u0434\u043d\u0438\u0439 \u0441\u043b\u043e\u0439.': 'The last layer cannot be deleted.',  # Нельзя удалить последний слой.
    '\u0423 \u0432\u044b\u0431\u0440\u0430\u043d\u043d\u043e\u0433\u043e \u0448\u0440\u0438\u0444\u0442\u0430 \u043d\u0435\u0442 \u0432\u0430\u0440\u0438\u0430\u0442\u0438\u0432\u043d\u044b\u0445 \u043e\u0441\u0435\u0439.': 'The selected font has no variation axes.',  # У выбранного шрифта нет вариативных осей.
    '\u0412 FontLab \u043d\u0435\u0442 \u0434\u043e\u0441\u0442\u0443\u043f\u043d\u044b\u0445 \u043e\u0442\u043a\u0440\u044b\u0442\u044b\u0445 \u0448\u0440\u0438\u0444\u0442\u043e\u0432.': 'No open fonts in FontLab.',  # В FontLab нет доступных открытых шрифтов.
    '\u0428\u0440\u0438\u0444\u0442 \u0441\u043b\u043e\u044f': 'Layer font',  # Шрифт слоя
    '\u0412\u044b\u0431\u0435\u0440\u0438\u0442\u0435 \u043e\u0434\u0438\u043d \u0438\u0437 \u043e\u0442\u043a\u0440\u044b\u0442\u044b\u0445 \u0432 FontLab \u0448\u0440\u0438\u0444\u0442\u043e\u0432:': 'Choose one of the fonts open in FontLab:',  # Выберите один из открытых в FontLab шрифтов:
    '\u0428\u0440\u0438\u0444\u0442 \u0441\u043b\u043e\u044f \u0438\u0437\u043c\u0435\u043d\u0451\u043d.': 'Layer font changed.',  # Шрифт слоя изменён.
    '\u0426\u0432\u0435\u0442 \u0444\u043e\u043d\u0430': 'Background color',  # Цвет фона
    '\u0424\u043e\u043d\u043e\u0432\u043e\u0435 \u0438\u0437\u043e\u0431\u0440\u0430\u0436\u0435\u043d\u0438\u0435': 'Background image',  # Фоновое изображение
    '\u0418\u0437\u043e\u0431\u0440\u0430\u0436\u0435\u043d\u0438\u044f': 'Images',  # Изображения
    '\u041d\u0435 \u0443\u0434\u0430\u043b\u043e\u0441\u044c \u0437\u0430\u0433\u0440\u0443\u0437\u0438\u0442\u044c \u0438\u0437\u043e\u0431\u0440\u0430\u0436\u0435\u043d\u0438\u0435': 'Could not load the image',  # Не удалось загрузить изображение
    '\u0420\u0430\u0437\u043c\u0435\u0440 \u043e\u0431\u043b\u0430\u0441\u0442\u0438 \u0437\u0430\u043f\u0438\u0441\u0438 \u043e\u0431\u043d\u043e\u0432\u043b\u0451\u043d.': 'Frame size updated.',  # Размер области записи обновлён.
    '%.2f / %.2f \u0441': '%.2f / %.2f s',  # %.2f / %.2f с
    '\u0421\u043e\u0445\u0440\u0430\u043d\u0438\u0442\u044c \u043f\u0440\u043e\u0435\u043a\u0442 VideoVar': 'Save VideoVar project',  # Сохранить проект VideoVar
    '\u041f\u0440\u043e\u0435\u043a\u0442 VideoVar': 'VideoVar project',  # Проект VideoVar
    '\u041f\u0440\u043e\u0435\u043a\u0442 \u0441\u043e\u0445\u0440\u0430\u043d\u0451\u043d: ': 'Project saved: ',  # Проект сохранён: 
    '\u041d\u0435 \u0443\u0434\u0430\u043b\u043e\u0441\u044c \u0441\u043e\u0445\u0440\u0430\u043d\u0438\u0442\u044c \u043f\u0440\u043e\u0435\u043a\u0442': 'Could not save the project',  # Не удалось сохранить проект
    '\u0417\u0430\u0433\u0440\u0443\u0437\u0438\u0442\u044c \u043f\u0440\u043e\u0435\u043a\u0442 VideoVar': 'Load VideoVar project',  # Загрузить проект VideoVar
    '\u0424\u0430\u0439\u043b \u043d\u0435 \u044f\u0432\u043b\u044f\u0435\u0442\u0441\u044f \u043f\u0440\u043e\u0435\u043a\u0442\u043e\u043c VideoVar.': 'This is not a VideoVar project.',  # Файл не является проектом VideoVar.
    '\u0412 \u043f\u0440\u043e\u0435\u043a\u0442\u0435 \u043d\u0435\u0442 \u0441\u043b\u043e\u0451\u0432.': 'The project has no layers.',  # В проекте нет слоёв.
    '\u041f\u0440\u043e\u0435\u043a\u0442 \u0437\u0430\u0433\u0440\u0443\u0436\u0435\u043d. \u0428\u0440\u0438\u0444\u0442\u044b \u0434\u043e\u043b\u0436\u043d\u044b \u0431\u044b\u0442\u044c \u043e\u0442\u043a\u0440\u044b\u0442\u044b \u0432 FontLab.': 'Project loaded. Its fonts must be open in FontLab.',  # Проект загружен. Шрифты должны быть открыты в FontLab.
    '\u041d\u0435 \u0443\u0434\u0430\u043b\u043e\u0441\u044c \u043e\u0442\u043a\u0440\u044b\u0442\u044c \u043f\u0440\u043e\u0435\u043a\u0442': 'Could not open the project',  # Не удалось открыть проект
    '\u0421\u043e\u0437\u0434\u0430\u0442\u044c \u043d\u043e\u0432\u044b\u0439 \u043f\u0440\u043e\u0435\u043a\u0442? \u0422\u0435\u043a\u0443\u0449\u0438\u0439 \u043d\u0435\u0441\u043e\u0445\u0440\u0430\u043d\u0451\u043d\u043d\u044b\u0439 \u043f\u0440\u043e\u0435\u043a\u0442 \u0431\u0443\u0434\u0435\u0442 \u0437\u0430\u043c\u0435\u043d\u0451\u043d.': 'Create a new project? The unsaved project will be replaced.',  # Создать новый проект? Текущий несохранённый проект будет заменён.
    '\u0414\u0430': 'Yes',  # Да
    '\u041d\u0435\u0442': 'No',  # Нет
    '\u0421\u043e\u0437\u0434\u0430\u043d \u043d\u043e\u0432\u044b\u0439 \u043f\u0440\u043e\u0435\u043a\u0442.': 'New project created.',  # Создан новый проект.
    '\u0417\u0430\u043f\u0438\u0441\u0430\u0442\u044c \u0432\u0438\u0434\u0435\u043e': 'Record video',  # Записать видео
    '\u0412\u0438\u0434\u0435\u043e AVI': 'AVI video',  # Видео AVI
    '\u041f\u043e\u043b\u0443\u0447\u0438\u0442\u0441\u044f %.1f \u0413\u0411, \u0430 AVI \u0432\u043c\u0435\u0449\u0430\u0435\u0442 \u0434\u043e 4 \u0413\u0411. \u0423\u043c\u0435\u043d\u044c\u0448\u0438\u0442\u0435 \u043a\u0430\u0434\u0440, FPS \u0438\u043b\u0438 \u0434\u043b\u0438\u0442\u0435\u043b\u044c\u043d\u043e\u0441\u0442\u044c.': 'The file would be %.1f GB, AVI holds up to 4 GB. Reduce frame size, FPS or duration.',  # Получится %.1f ГБ, а AVI вмещает до 4 ГБ. Уменьшите кадр, FPS или длительность.
    '\u041d\u0435 \u0445\u0432\u0430\u0442\u0430\u0435\u0442 \u043c\u0435\u0441\u0442\u0430 \u043d\u0430 \u0434\u0438\u0441\u043a\u0435: \u043d\u0443\u0436\u043d\u043e %d \u041c\u0411.': 'Not enough disk space: %d MB needed.',  # Не хватает места на диске: нужно %d МБ.
    '\u0417\u0430\u043f\u0438\u0441\u044c \u0432\u0438\u0434\u0435\u043e': 'Recording video',  # Запись видео
    '\u0417\u0430\u043f\u0438\u0441\u044c \u0432\u0438\u0434\u0435\u043e, \u043e\u043a\u043e\u043b\u043e %d \u041c\u0411': 'Recording video, about %d MB',  # Запись видео, около %d МБ
    '\u0417\u0430\u043f\u0438\u0441\u044c \u043e\u0442\u043c\u0435\u043d\u0435\u043d\u0430': 'Recording cancelled',  # Запись отменена
    '\u0412\u0438\u0434\u0435\u043e \u0437\u0430\u043f\u0438\u0441\u0430\u043d\u043e: ': 'Video saved: ',  # Видео записано: 
    '\u041e\u0448\u0438\u0431\u043a\u0430 \u0437\u0430\u043f\u0438\u0441\u0438 \u0432\u0438\u0434\u0435\u043e': 'Video recording error',  # Ошибка записи видео
    '\u041e\u0442\u043a\u0440\u043e\u0439\u0442\u0435 \u0432\u0430\u0440\u0438\u0430\u0442\u0438\u0432\u043d\u044b\u0439 \u0448\u0440\u0438\u0444\u0442 \u0432 FontLab \u0438 \u0437\u0430\u043f\u0443\u0441\u0442\u0438\u0442\u0435 VideoVar \u0441\u043d\u043e\u0432\u0430.': 'Open a variable font in FontLab and run VideoVar again.',  # Откройте вариативный шрифт в FontLab и запустите VideoVar снова.
}


def tr(text: str) -> str:
    return EN.get(text, text) if LANG[0] == "en" else text


def _native_leading(font: Any) -> float:
    """Line height of the font itself, as a multiple of the em."""
    try:
        import fontlab as fl
        package = fl.flPackage(font)
        upm = _num(_read(package, "upm", 1000.0), 1000.0) or 1000.0
        total = (_num(_read(package, "ascender_value", 0.0)) + abs(_num(_read(package, "descender_value", 0.0)))
                 + _num(_read(package, "lineGap_value", 0.0)))
        if total > 0:
            return total / upm
    except Exception:
        pass
    return 1.2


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
    try:
        import fontlab as fl
        package = fl.flPackage(font)
    except Exception:
        package = None

    for owner in (font, package):
        try:
            source = list(_read(owner, "axes", []) or [])
        except Exception:
            source = []
        axes = _parse_axes(source, package)
        if axes:
            return axes
    return []


def _parse_axes(source: list[Any], package: Any) -> list[dict[str, Any]]:
    axes = []
    for axis in source:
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
        minimum = _num(_read(axis, "minimal", _read(axis, "minimum", _read(axis, "minValue", _read(axis, "designMin", 0.0)))))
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
    return name + (" \u2014 " + os.path.basename(path) if path else "")


def _font_path(font: Any) -> str:
    return str(_read(font, "path", "") or "")



def _make_location(fl: Any, values: dict[str, float]) -> Any:
    """Build a new flLocation from {axis short name: value}.

    The API reference lists only flLocation() and flLocation(flLocation), with
    item assignment, so use that if the dict form is rejected.
    """
    try:
        return fl.flLocation(values)
    except Exception:
        location = fl.flLocation()
        for key, value in values.items():
            location[key] = value
        return location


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
        "name": tr("\u0421\u043b\u043e\u0439 %d") % (index + 1), "leading": [{"t": 0.0, "v": 100.0}, {"t": 1.0, "v": 100.0}], "font": font, "font_path": _font_path(font),
        "text": tr(DEFAULT_TEXT), "align": "left", "visible": True,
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
                 height: int = 150) -> None:
        self.owner, self.points, self.kind = owner, points, kind
        self.minimum, self.maximum, self.default = minimum, maximum, default
        self.height = height
        class CurveWidget(owner.gui.QWidget):
            def __init__(self, editor: Any) -> None:
                owner.gui.QWidget.__init__(self)
                self.editor = editor
                self.setMinimumWidth(300); self.setFixedHeight(editor.height)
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

    @property
    def width(self) -> int:
        return int(_num(_read(self.widget, "width", 348), 348))

    def _label_rect(self, point: dict[str, Any]) -> tuple[int, int, int, int]:
        x, y = self._coords(point)
        w, h = 48, 15
        left = _clamp(x - w / 2, 1, self.width - w - 1)
        top = y - 8 - h
        if top < 1:
            top = y + 8
        return int(left), int(top), w, h

    def _label_text(self, point: dict[str, Any]) -> str:
        v = _num(point.get("v"), self.default)
        if self.kind == "alpha":
            return "%.0f%%" % (v * 100.0)
        if self.kind == "leading":
            return "%.0f%%" % v
        return ("%.2f" if self.maximum - self.minimum <= 10 else "%.0f") % v

    def _edit_value(self, index: int) -> None:
        point = self.points[index]
        k = 100.0 if self.kind == "alpha" else 1.0
        duration = max(0.02, self.owner.duration)
        end = index in (0, len(self.points) - 1)  # ends stay at the start and finish
        seconds = _num(point.get("t")) * duration
        result = self.owner.ask(tr("\u0417\u043d\u0430\u0447\u0435\u043d\u0438\u0435 \u0442\u043e\u0447\u043a\u0438"), fields=[
            (tr("\u0417\u043d\u0430\u0447\u0435\u043d\u0438\u0435 (%g \u2026 %g)") % (self.minimum * k, self.maximum * k), _num(point.get("v"), self.default) * k,
             self.minimum * k, self.maximum * k, True),
            (tr("\u0412\u0440\u0435\u043c\u044f, \u0441"), seconds, 0.0 if end else 0.01, duration if end else duration - 0.01, not end)])
        if result is None:
            return
        point["v"] = result[0] / k
        if not end and abs(result[1] - seconds) > 0.005:
            point["t"] = result[1] / duration
            self.points.sort(key=lambda q: _num(q.get("t")))
        self.selected = next(i for i, q in enumerate(self.points) if q is point)
        self._changed()

    def _coords(self, point: dict[str, Any]) -> tuple[float, float]:
        x = PAD + _num(point.get("t")) * (self.width - 2 * PAD)
        v = _num(point.get("v"), self.default)
        norm = (v - self.minimum) / ((self.maximum - self.minimum) or 1.0)
        y = PAD + (1.0 - norm) * (self.height - 2 * PAD)
        return x, y

    def _value(self, x: float, y: float) -> dict[str, float]:
        t = _clamp((x - PAD) / (self.width - 2 * PAD), 0.0, 1.0)
        norm = _clamp(1.0 - (y - PAD) / (self.height - 2 * PAD), 0.0, 1.0)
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
        if hit is None:
            for i in reversed(range(len(self.points))):
                left, top, w, h = self._label_rect(self.points[i])
                px, py = self._coords(self.points[i])
                if (left <= x <= left + w and top <= y <= top + h) or (px - x) ** 2 + (py - y) ** 2 < 18 ** 2:
                    self._edit_value(i)
                    return
        if hit is not None:
            self.selected, self.dragging = hit, True
        else:
            value = self._value(x, y)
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
        dragged = self.points[self.selected]
        dragged.update(value)
        self.points.sort(key=lambda point: _num(point.get("t")))
        self.selected = next(i for i, point in enumerate(self.points) if point is dragged)
        self._changed()

    def _release_event(self, ev: Any) -> None:
        self.dragging = False
        self.owner.save_active_layer()

    def _double_click_event(self, ev: Any) -> None:
        if not self.points:
            return
        x, y = _num(_read(ev, "x")), _num(_read(ev, "y"))
        index = min(range(len(self.points)), key=lambda i: (self._coords(self.points[i])[0] - x) ** 2 + (self._coords(self.points[i])[1] - y) ** 2)
        px, py = self._coords(self.points[index])
        if (px - x) ** 2 + (py - y) ** 2 <= 9 ** 2:
            self.dragging = False
            self._edit_value(index)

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
            x = PAD + i * (self.width - 2 * PAD) / 4
            y = PAD + i * (self.height - 2 * PAD) / 4
            p.drawLine(int(x), PAD, int(x), self.height - PAD)
            p.drawLine(PAD, int(y), self.width - PAD, int(y))
        p.setPen(self.owner.gui.QPen(self.owner.gui.QColor(c["curve"]), 2))
        pts = sorted(self.points, key=lambda q: _num(q.get("t")))
        for a, b in zip(pts, pts[1:]):
            ax, ay = self._coords(a); bx, by = self._coords(b)
            p.drawLine(int(ax), int(ay), int(bx), int(by))
        play_x = int(PAD + self.owner.current_time / max(0.001, self.owner.duration) * (self.width - 2 * PAD))
        p.setPen(self.owner.gui.QPen(self.owner.gui.QColor("#e05252"), 1))
        p.drawLine(play_x, 0, play_x, self.height)
        for i, point in enumerate(pts):
            x, y = self._coords(point)
            p.setBrush(self.owner.gui.QBrush(self.owner.gui.QColor(c["point"])))
            p.setPen(self.owner.gui.QPen(self.owner.gui.QColor(c["point_border"]), 2 if i == self.selected else 1))
            p.drawEllipse(self.owner.core.QPointF(x, y), 5.0, 5.0)
        for point in pts:
            left, top, w, h = self._label_rect(point)
            p.fillRect(left + 4, top, w - 8, h, self.owner.gui.QColor(c["panel2"]))
            p.setPen(self.owner.gui.QPen(self.owner.gui.QColor(c["text"])))
            p.drawText(left, top, w, h, self.owner.core.Qt.AlignCenter, self._label_text(point))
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
                self.setMinimumWidth(300); self.setFixedHeight(48)
                self.setMouseTracking(True)
            def paintEvent(self, event: Any) -> None:
                self.editor._paint_event()
            def mousePressEvent(self, event: Any) -> None:
                self.editor._press(event)
            def mouseDoubleClickEvent(self, event: Any) -> None:
                self.editor._double(event)
            def mouseMoveEvent(self, event: Any) -> None:
                self.editor._move(event)
            def mouseReleaseEvent(self, event: Any) -> None:
                self.editor.drag = None
        self.widget = ColorWidget(self)
        self.selected = 0
        self.drag: Any = None

    @property
    def span(self) -> int:
        return int(_num(_read(self.widget, "width", 348), 348)) - 2 * PAD

    def paint(self) -> None:
        self.widget.update()

    def _paint_event(self) -> None:
        p = self.owner.gui.QPainter(self.widget)
        p.fillRect(0, 0, self.span + 2 * PAD, 48, self.owner.gui.QColor(self.owner.colors["panel2"]))
        pts = sorted(self.points, key=lambda q: _num(q.get("t")))
        grad = self.owner.gui.QLinearGradient(PAD, 0, PAD + self.span, 0)
        if pts:
            for q in pts:
                grad.setColorAt(_clamp(_num(q.get("t")), 0, 1), self.owner.gui.QColor(str(q.get("color", "#000000"))))
        else:
            grad.setColorAt(0, self.owner.gui.QColor("#202020")); grad.setColorAt(1, self.owner.gui.QColor("#202020"))
        p.setPen(self.owner.gui.QPen(self.owner.gui.QColor(self.owner.colors["border"])))
        p.setBrush(self.owner.gui.QBrush(grad))
        p.drawRoundedRect(PAD, 13, self.span, 14, 3, 3)
        grey = self.owner.gui.QColor("#808080")
        for i, q in enumerate(pts):
            center = self.owner.core.QPointF(PAD + _num(q.get("t")) * self.span, 20)
            p.setBrush(self.owner.gui.QBrush(self.owner.gui.QColor(str(q.get("color", "#000000")))))
            p.setPen(self.owner.gui.QPen(grey, 2))
            p.drawEllipse(center, 8.0, 8.0)
            if i == self.selected:
                p.setBrush(self.owner.gui.QBrush())
                p.setPen(self.owner.gui.QPen(grey, 1))
                p.drawEllipse(center, 10.5, 10.5)
        p.end()

    def _press(self, ev: Any) -> None:
        x = _num(_read(ev, "x"))
        idx = None
        for i, q in enumerate(self.points):
            px = PAD + _num(q.get("t")) * self.span
            if abs(px - x) <= 10:
                idx = i; break
        if self.owner.delete_mode:
            if idx is not None and idx not in (0, len(self.points) - 1):
                self.points.pop(idx); self.selected = 0
                self.paint(); self.owner.update_preview(); self.owner.save_active_layer()
            return
        if idx is None:
            t = _clamp((x - PAD) / self.span, 0, 1)
            color = _interp_color(self.points, t)
            self.points.append({"t": t, "color": color})
            self.points.sort(key=lambda q: _num(q.get("t")))
            idx = min(range(len(self.points)), key=lambda i: abs(_num(self.points[i].get("t")) - t))
        self.selected = idx
        self.drag = self.points[idx] if 0 < idx < len(self.points) - 1 else None
        self.paint()
        self.owner._select_curve_color(str(self.points[idx].get("color", "#000000")))
        self.owner.update_preview(); self.owner.save_active_layer()

    def _move(self, ev: Any) -> None:
        if self.drag is None or self.owner.delete_mode: return
        self.drag["t"] = _clamp((_num(_read(ev, "x")) - PAD) / self.span, 0.001, 0.999)
        self.points.sort(key=lambda q: _num(q.get("t")))
        self.selected = next(i for i, q in enumerate(self.points) if q is self.drag)
        self.paint(); self.owner.update_preview()

    def _double(self, ev: Any) -> None:
        if not self.points: return
        x = _num(_read(ev, "x"))
        self.selected = min(range(len(self.points)), key=lambda i: abs(PAD + _num(self.points[i].get("t")) * self.span - x))
        color = self.owner.gui.QColorDialog.getColor(self.owner.gui.QColor(str(self.points[self.selected].get("color", "#000000"))), self.owner.window, tr("\u0426\u0432\u0435\u0442 \u0442\u043e\u0447\u043a\u0438"))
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
            def mouseDoubleClickEvent(self, event: Any) -> None:
                self.preview._double(event)
        self.widget = PreviewArea(self)
        self.dragging = False
        self.drag_offset = (0.0, 0.0)
        self.guide: Any = None  # (axis, index) while a guide is dragged
        self.extents: tuple[float, list[float]] = (0.0, [0.0])  # active layer: width, baselines

    def _geometry(self) -> tuple[float, float, float]:
        width, height = self.owner.recording_width, self.owner.recording_height
        widget_w = _num(_read(self.widget, "width", 1), 1)
        widget_h = _num(_read(self.widget, "height", 1), 1)
        fit = min(max(1, widget_w - 80) / max(1, width), max(1, widget_h - 80) / max(1, height), 1.0)
        return fit, (widget_w - width * fit) / 2.0 + 20, (widget_h - height * fit) / 2.0 + 20

    def _screen_to_canvas(self, x: float, y: float) -> tuple[float, float]:
        fit, left, top = self._geometry()
        return ((x - left) / fit, (y - top) / fit)

    def _guide_at(self, sx: float, sy: float) -> Any:
        """Guides are grabbed by their handle on the ruler, so text stays draggable."""
        if not self.owner.show_guides: return None
        fit, left, top = self._geometry()
        if top - 28 <= sy < top:
            for i, x in enumerate(self.owner.guides["v"]):
                if abs(left + x * fit - sx) <= 6: return ("v", i)
        if left - 56 <= sx < left:
            for i, y in enumerate(self.owner.guides["h"]):
                if abs(top + y * fit - sy) <= 6: return ("h", i)
        return None

    def _press(self, ev: Any) -> None:
        sx, sy = _num(_read(ev, "x")), _num(_read(ev, "y"))
        fit, left, top = self._geometry()
        x, y = self._screen_to_canvas(sx, sy)
        hit = self._guide_at(sx, sy)
        if hit is None and top - 28 <= sy < top and 0 <= x <= self.owner.recording_width:
            hit = self.owner.add_guide("v", x)
        elif hit is None and left - 56 <= sx < left and 0 <= y <= self.owner.recording_height:
            hit = self.owner.add_guide("h", y)
        if hit is not None:
            self.guide = hit; self.widget.update(); return
        layer = self.owner.active_layer()
        if layer is None or sx < left or sy < top: return
        self.dragging = True
        self.drag_offset = (x - _num(layer["position"].get("x")), y - _num(layer["position"].get("y")))

    def _snap(self, layer: dict[str, Any], px: float, py: float) -> tuple[float, float]:
        limit = 8.0 / self._geometry()[0]
        rel_t = self.owner.current_time / max(0.001, self.owner.duration)
        dx = _interp(layer.get("x_offset", []), rel_t, 0.0)
        dy = _interp(layer.get("y_offset", []), rel_t, 0.0)
        width, baselines = self.extents
        align = layer.get("align", "left")
        shift = width / 2.0 if align == "center" else width if align == "right" else 0.0
        edges = (-shift, width / 2.0 - shift, width - shift)  # left, middle, right of text
        def nearest(value: float, targets: list[float]) -> float:
            best = min(targets, key=lambda g: abs(g - value), default=value)
            return best if abs(best - value) <= limit else value
        return (nearest(px, [g - dx - e for g in self.owner.guides["v"] for e in edges]),
                nearest(py, [g + dy - b for g in self.owner.guides["h"] for b in baselines]))

    def _move(self, ev: Any) -> None:
        x, y = self._screen_to_canvas(_num(_read(ev, "x")), _num(_read(ev, "y")))
        if self.guide is not None:
            axis, index = self.guide
            self.owner.guides[axis][index] = round(x if axis == "v" else y)
            self.widget.update(); return
        layer = self.owner.active_layer()
        if not self.dragging or layer is None: return
        px, py = x - self.drag_offset[0], y - self.drag_offset[1]
        if self.owner.show_guides:
            px, py = self._snap(layer, px, py)
        layer["position"]["x"], layer["position"]["y"] = px, py
        self.owner.update_preview()

    def _release(self, ev: Any) -> None:
        if self.guide is not None:  # dragged off the frame means delete
            axis, index = self.guide
            limit = self.owner.recording_width if axis == "v" else self.owner.recording_height
            if not 0 <= self.owner.guides[axis][index] <= limit:
                self.owner.guides[axis].pop(index)
            self.guide = None; self.widget.update()
        self.dragging = False
        self.owner.save_active_layer()

    def _double(self, ev: Any) -> None:
        hit = self._guide_at(_num(_read(ev, "x")), _num(_read(ev, "y")))
        if hit is None: return
        self.guide = None
        axis, index = hit
        limit = self.owner.recording_width if axis == "v" else self.owner.recording_height
        result = self.owner.ask(tr("\u041d\u0430\u043f\u0440\u0430\u0432\u043b\u044f\u044e\u0449\u0430\u044f"), fields=[(tr("\u041f\u043e\u043b\u043e\u0436\u0435\u043d\u0438\u0435, px"), self.owner.guides[axis][index], 0, limit, True)], extra=tr("\u0423\u0434\u0430\u043b\u0438\u0442\u044c"))
        if result == "extra": self.owner.guides[axis].pop(index)
        elif result is not None: self.owner.guides[axis][index] = result[0]
        self.widget.update()

    def draw_layers(self, painter: Any, rel_t: float) -> None:
        """Draw all visible layers; used by both the preview and the video."""
        owner = self.owner
        for layer in owner.layers:
            if not layer.get("visible", True) or layer.get("font") is None: continue
            painter.save()
            painter.setOpacity(_clamp(_interp(layer.get("alpha", []), rel_t, 1.0), 0.0, 1.0))
            size = _interp(layer.get("size", []), rel_t, 50.0)
            color = _interp_color(layer.get("color", []), rel_t)
            x = _num(layer["position"].get("x"), owner.recording_width / 2) + _interp(layer.get("x_offset", []), rel_t, 0.0)
            y = _num(layer["position"].get("y"), owner.recording_height / 2) - _interp(layer.get("y_offset", []), rel_t, 0.0)
            axes = owner._layer_axis_values(layer, rel_t)
            lines = str(layer.get("text", "")).split("\n")
            step = size * _native_leading(layer["font"]) * _interp(layer.get("leading", []), rel_t, 100.0) / 100.0
            offsets = [(i - (len(lines) - 1) / 2.0) * step for i in range(len(lines))]
            widths = [self._draw_glyph_line(painter, layer, line, x, y + off, size, color, axes) or 0.0
                      for line, off in zip(lines, offsets)]
            if layer is owner.active_layer():
                self.extents = (max(widths), offsets)
            painter.restore()

    def _glyph_outline(self, package: Any, glyph: Any, location: Any, cache: dict[str, Any],
                       depth: int = 0) -> tuple[Any, Any, bool]:
        """Outline, advance width and "partly static" flag of a glyph.

        Every glyph takes this one route. Own contours come from its interpolated
        layer; components always come from their interpolated source glyph,
        because FontLab 8 returns an empty layer for some composite glyphs.
        """
        name = str(_read(glyph, "name", "") or "")
        if name in cache:
            return cache[name]
        try:
            layer = glyph.interpolateInstance(location, False)  # keeps fractions
            moved = list(_read(layer, "shapes", []) or [])
        except Exception:
            layer, moved = None, []
        # What a glyph is made of is read from a master: FontLab 8 may return an
        # interpolated composite that is empty or has lost its component links.
        reference = self._reference_layer(package, glyph)
        shapes = list(_read(reference, "shapes", []) or [])
        sources = [self._component_source(package, shape, name) if depth < 8 else None for shape in shapes]
        composite = any(source is not None for source in sources)
        if moved and not composite:
            shapes, sources, matched = moved, [None] * len(moved), True
        else:
            matched = len(moved) == len(shapes)
        path = self.owner.gui.QPainterPath()
        static, widest = False, None
        for index, shape in enumerate(shapes):
            placed = moved[index] if matched and moved else shape  # interpolated offset
            source = sources[index]
            if source is None:
                path.addPath(self._shape_path(package, placed, location, cache, name, depth))
                static = static or not moved
                continue
            inner = self._glyph_outline(package, source, location, cache, depth + 1)
            transform = _read(placed, "transform", None)
            path.addPath(inner[0] if transform is None else transform.map(inner[0]))
            static = static or inner[2]
            if inner[1] is not None and (widest is None or inner[1] > widest[1]):
                widest = (source, inner[1])
        chosen = layer if moved else reference
        advance = None if chosen is None else _num(_read(chosen, "advanceWidth", 0.0))
        master_advance = _num(_read(reference, "advanceWidth", 0.0))
        if widest is not None and (not moved or abs(advance - master_advance) < 0.5):
            # no width of its own came through: follow the base glyph
            base = self._layer_named(widest[0], _read(reference, "name", ""))
            extra = 0.0 if base is None else master_advance - _num(_read(base, "advanceWidth", 0.0))
            advance = widest[1] + extra
        reported = self.__dict__.setdefault("_reported", set())
        if composite and name not in reported:  # once per glyph, to the Output panel
            reported.add(name)
            print("VideoVar %s: %s = %s; interpolated shapes: %d of %d" % (APP_VERSION, name,
                  "+".join(str(_read(x, "name", "?")) for x in sources if x is not None), len(moved), len(shapes)))
        cache[name] = (path, advance, static)
        return cache[name]

    def _component_source(self, package: Any, shape: Any, owner_name: str) -> Any:
        name = str(_read(_read(shape, "shapeData", None), "componentGlyph", "") or "")
        return package.findName(name) if name and name != owner_name else None

    def _shape_path(self, package: Any, shape: Any, location: Any, cache: dict[str, Any],
                    owner_name: str, depth: int) -> Any:
        """One contour shape, group or component, placed by its own transform."""
        path = self.owner.gui.QPainterPath()
        if depth > 8:
            return path
        source = self._component_source(package, shape, owner_name)
        if source is not None:
            path.addPath(self._glyph_outline(package, source, location, cache, depth + 1)[0])
        else:
            children = list(_read(shape, "includesList", None) or [])
            if children:
                for child in children:
                    path.addPath(self._shape_path(package, child, location, cache, owner_name, depth + 1))
            else:
                for contour in list(shape.getContours()):
                    path.addPath(contour.path())
        transform = _read(shape, "transform", None)
        # QPainterPath has no transformed(); QTransform.map() does this.
        return path if transform is None else transform.map(path)

    def _reference_layer(self, package: Any, glyph: Any) -> Any:
        layers = [_read(glyph, "activeLayer", None)] + list(_read(glyph, "layers", []) or [])
        filled = [l for l in layers if l is not None and len(list(_read(l, "shapes", []) or []))]
        preferred = str(_read(package, "defaultMaster", "") or "")
        return next((l for l in filled if str(_read(l, "name", "")) == preferred), filled[0] if filled else None)

    def _layer_named(self, glyph: Any, name: Any) -> Any:
        return next((l for l in list(_read(glyph, "layers", []) or []) if str(_read(l, "name", "")) == str(name)), None)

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
                         color: str, axis_values: dict[str, float]) -> Any:
        font = layer.get("font")
        if font is None:
            return
        try:
            import fontlab as fl
            package = fl.flPackage(font)
        except Exception:
            return

        short_location = {}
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

        location = None
        if short_location:
            try:
                location = _make_location(fl, short_location)
            except Exception as error:
                self.owner.status_label.setText(tr("\u041e\u0441\u0438 \u043d\u0435 \u043f\u0440\u0438\u043c\u0435\u043d\u0435\u043d\u044b: ") + str(error))
        if location is None:
            try:
                location = package.location()
            except Exception:
                location = fl.flLocation()

        glyph_records = []
        cache: dict[str, Any] = {}
        for char in text:
            path, advance, name = None, None, ""
            try:
                glyph = package.findUnicode(ord(char))
                if glyph is not None:
                    name = str(_read(glyph, "name", "") or "")
                    path, advance, static = self._glyph_outline(package, glyph, location, cache)
                    if static:
                        self.owner.status_label.setText(tr("\u041d\u0435 \u0438\u043d\u0442\u0435\u0440\u043f\u043e\u043b\u0438\u0440\u0443\u0435\u0442\u0441\u044f, \u043f\u043e\u043a\u0430\u0437\u0430\u043d\u0430 \u0431\u0435\u0437 \u0438\u0437\u043c\u0435\u043d\u0435\u043d\u0438\u0439: %s") % char)
            except Exception as error:
                self.owner.status_label.setText(tr("\u041e\u0448\u0438\u0431\u043a\u0430 \u043a\u043e\u043d\u0442\u0443\u0440\u0430 %s: %s") % (char, error))
            glyph_records.append((path, advance, char, name))

        kerning, kerning_lookup = self._kerning_data(font, package)
        upm = _num(_read(package, "upm", 1000.0), 1000.0) or 1000.0
        scale = size / max(upm, 1.0)

        # Apply native FontLab pair kerning before placing the next glyph.
        widths = []
        cursor_units = 0.0
        previous_name = ""
        for path, advance, char, glyph_name in glyph_records:
            if advance is None:
                advance = upm * (0.32 if char.isspace() else 0.55)
            if previous_name and glyph_name and not char.isspace():
                cursor_units += self._kerning_value(
                    kerning, kerning_lookup, previous_name, glyph_name
                )
            widths.append((path, cursor_units))
            cursor_units += advance
            previous_name = glyph_name if glyph_name and not char.isspace() else ""

        total = cursor_units * scale
        align = layer.get("align", "left")
        line_x = baseline_x - (total / 2.0 if align == "center" else total if align == "right" else 0.0)

        brush = self.owner.gui.QBrush(self.owner.gui.QColor(color))
        for combined_path, advance_pos in widths:
            if combined_path is None or combined_path.isEmpty():
                continue
            # Qt defaults to even-odd filling, which punches holes where
            # contours or components overlap. Fonts use non-zero winding.
            combined_path.setFillRule(self.owner.core.Qt.WindingFill)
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
        return total

    def paint(self) -> None:
        self.widget.update()

    def _paint_event(self) -> None:
        owner = self.owner
        p = owner.gui.QPainter(self.widget)
        p.setRenderHint(owner.gui.QPainter.Antialiasing, True)
        p.fillRect(_read(self.widget, "rect"), owner.gui.QColor(owner.colors["panel2"]))
        width, height = owner.recording_width, owner.recording_height
        fit, left, top = self._geometry()
        frame = owner.core.QRectF(left, top, width * fit, height * fit)
        p.fillRect(frame, owner.gui.QColor(owner.bg_color))
        p.setPen(owner.gui.QPen(owner.gui.QColor(owner.colors["border"]), 1))
        p.drawRect(frame)
        p.save()
        p.setClipRect(frame)
        p.translate(left, top)
        p.scale(fit, fit)
        if owner.bg_image is not None and not owner.bg_image.isNull():
            p.drawImage(owner.core.QRectF(0, 0, width, height), owner.bg_image)
        self.draw_layers(p, owner.current_time / max(0.001, owner.duration))
        p.restore()
        p.setRenderHint(owner.gui.QPainter.Antialiasing, False)
        self._paint_rulers(p, fit, left, top)
        self._paint_guides(p, fit, left, top)
        p.end()
        owner.align_controls(left, width * fit)

    def _paint_rulers(self, p: Any, fit: float, left: float, top: float) -> None:
        gui, qt = self.owner.gui, self.owner.core.Qt
        strong = gui.QPen(gui.QColor(self.owner.colors["muted"]))
        faded = gui.QColor(self.owner.colors["muted"]); faded.setAlpha(100)
        pale = gui.QPen(faded)
        major = 100
        while major * fit < 40:
            major *= 2
        minor = major // 10
        for length, vertical in ((self.owner.recording_width, False), (self.owner.recording_height, True)):
            for value in range(0, length + 1, minor):
                big = value % major == 0
                if not big and minor * fit < 3: continue
                tick = 8 if big else 5 if value % (major // 2) == 0 else 3
                pos = (top if vertical else left) + value * fit
                p.setPen(strong if big else pale)
                if vertical: p.drawLine(int(left - 2 - tick), int(pos), int(left - 2), int(pos))
                else: p.drawLine(int(pos), int(top - 2 - tick), int(pos), int(top - 2))
                if big and vertical:
                    p.drawText(int(left - 54), int(pos - 8), 40, 16, qt.AlignRight | qt.AlignVCenter, str(value))
                elif big:
                    p.drawText(int(pos - 30), int(top - 27), 60, 14, qt.AlignCenter, str(value))

    def _paint_guides(self, p: Any, fit: float, left: float, top: float) -> None:
        if not self.owner.show_guides: return
        color = self.owner.gui.QColor("#e0479e")
        p.setPen(self.owner.gui.QPen(color, 1))
        for x in self.owner.guides["v"]:
            sx = int(left + x * fit)
            p.drawLine(sx, int(top), sx, int(top + self.owner.recording_height * fit))
            p.fillRect(sx - 3, int(top - 11), 7, 10, color)
        for y in self.owner.guides["h"]:
            sy = int(top + y * fit)
            p.drawLine(int(left), sy, int(left + self.owner.recording_width * fit), sy)
            p.fillRect(int(left - 12), sy - 3, 10, 7, color)


class AviWriter:
    """AVI with PNG, JPEG or uncompressed frames, no external encoder. Limit: 4 GB."""

    def __init__(self, gui: Any, path: str, width: int, height: int, fps: int, frames: int, frame_path: str = "") -> None:
        self.gui, self.width, self.height = gui, width, height
        self.frame_size, self.index = width * height * 4, []
        self.frame_path, self.tag = frame_path, b"00dc" if frame_path else b"00db"
        handler, bits, compression = b"DIB ", 32, 0
        if frame_path:  # the temporary file's extension selects the codec
            handler = b"MPNG" if frame_path.endswith(".png") else b"MJPG"
            bits, compression = 24, struct.unpack("<I", handler)[0]

        def chunk(tag: bytes, data: bytes) -> bytes:
            return tag + struct.pack("<I", len(data)) + data

        avih = struct.pack("<14I", round(1000000 / fps), min(self.frame_size * fps, 0xFFFFFFFF), 0, 0x10,
                           frames, 0, 1, self.frame_size, width, height, 0, 0, 0, 0)
        strh = struct.pack("<4s4sIHH8I4h", b"vids", handler, 0, 0, 0, 0, 1, fps, 0, frames,
                           self.frame_size, 0xFFFFFFFF, 0, 0, 0, width, height)
        strf = struct.pack("<IiiHHIIiiII", 40, width, height, 1, bits, compression, self.frame_size, 0, 0, 0, 0)
        strl = chunk(b"LIST", b"strl" + chunk(b"strh", strh) + chunk(b"strf", strf))
        self.file = open(path, "wb")
        self.file.write(b"RIFF\0\0\0\0AVI " + chunk(b"LIST", b"hdrl" + chunk(b"avih", avih) + strl))
        self.file.write(b"LIST\0\0\0\0")
        self.movi = self.file.tell()
        self.file.write(b"movi")

    def _raw(self, image: Any) -> bytes:
        frame = image.convertToFormat(self.gui.QImage.Format_RGB32)
        stride, row = frame.bytesPerLine(), self.width * 4
        pixels = memoryview(frame.constBits())
        if pixels.nbytes < stride * self.height:
            raise ValueError(tr("\u041d\u0435\u043f\u043e\u043b\u043d\u044b\u0439 \u0431\u0443\u0444\u0435\u0440 \u043a\u0430\u0434\u0440\u0430"))
        # AVI rows go bottom-up
        return b"".join(pixels[y * stride:y * stride + row] for y in range(self.height - 1, -1, -1))

    def _encoded(self, image: Any) -> bytes:
        # Going through a temporary file avoids PythonQt byte array conversion.
        png = self.frame_path.endswith(".png")
        frame = image.convertToFormat(self.gui.QImage.Format_RGB32)
        if not frame.save(self.frame_path, "PNG" if png else "JPG", -1 if png else 100):
            raise RuntimeError(tr("Qt \u043d\u0435 \u0441\u043c\u043e\u0433 \u0441\u043e\u0445\u0440\u0430\u043d\u0438\u0442\u044c \u043a\u0430\u0434\u0440. \u0412\u044b\u0431\u0435\u0440\u0438\u0442\u0435 \u0437\u0430\u043f\u0438\u0441\u044c \u0431\u0435\u0437 \u0441\u0436\u0430\u0442\u0438\u044f."))
        with open(self.frame_path, "rb") as source:
            return source.read()

    def write_frame(self, image: Any) -> None:
        data = self._encoded(image) if self.frame_path else self._raw(image)
        position = self.file.tell()
        if position + len(data) + 16 * (len(self.index) + 1) + 32 > 0xFFFFFFFF:
            raise ValueError(tr("\u0414\u043e\u0441\u0442\u0438\u0433\u043d\u0443\u0442 \u043f\u0440\u0435\u0434\u0435\u043b AVI \u0432 4 \u0413\u0411. \u0423\u043c\u0435\u043d\u044c\u0448\u0438\u0442\u0435 \u043a\u0430\u0434\u0440, FPS \u0438\u043b\u0438 \u0434\u043b\u0438\u0442\u0435\u043b\u044c\u043d\u043e\u0441\u0442\u044c."))
        self.index.append((position - self.movi, len(data)))
        self.file.write(self.tag + struct.pack("<I", len(data)))
        self.file.write(data)
        if len(data) & 1:
            self.file.write(b"\0")

    def finish(self) -> None:
        end = self.file.tell()
        index = b"".join(struct.pack("<4sIII", self.tag, 0x10, offset, size) for offset, size in self.index)
        self.file.write(b"idx1" + struct.pack("<I", len(index)) + index)
        size = self.file.tell()
        self.file.seek(4); self.file.write(struct.pack("<I", size - 8))
        self.file.seek(self.movi - 4); self.file.write(struct.pack("<I", end - self.movi))
        self.close()

    def close(self) -> None:
        self.file.close()


class VideoVarWindow:
    def __init__(self, font: Any, core: Any, gui: Any) -> None:
        self.core, self.gui = core, gui
        self.font = font
        try:
            LANG[0] = "en" if str(core.QSettings("Fonterior", "VideoVar").value("lang")) == "en" else "ru"
        except Exception:
            pass
        self.guides: dict[str, list[float]] = {"v": [], "h": []}
        self.show_guides = True
        self.control_margins = (0, 0)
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
        class MainDialog(gui.QDialog):
            def keyPressEvent(self, event: Any) -> None:
                event.ignore()
        self.window = MainDialog(None, core.Qt.Window)
        self.window.setWindowTitle(APP_TITLE + " " + APP_VERSION)
        self.window.setAttribute(core.Qt.WA_DeleteOnClose, True)
        self.window.setAttribute(core.Qt.WA_QuitOnClose, False)
        self.window.resize(1480, 920)
        self.window.setMinimumSize(1080, 700)
        self.root = gui.QHBoxLayout(self.window)
        self.root.setContentsMargins(12, 12, 12, 12)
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

    def _no_wheel(self, base: Any, *args: Any) -> Any:
        """A value widget that leaves the mouse wheel to the scrolling panel."""
        class NoWheel(base):
            def __init__(self, *a: Any) -> None:
                base.__init__(self, *a)
            def wheelEvent(self, event: Any) -> None:
                event.ignore()
        return NoWheel(*args)

    def _spin(self, value: float, low: float, high: float, decimals: int = 0, step: float = 1) -> Any:
        if decimals:
            w = self._no_wheel(self.gui.QDoubleSpinBox)
            w.setDecimals(decimals)
        else:
            w = self._no_wheel(self.gui.QSpinBox)
        w.setRange(low, high); w.setValue(value); w.setSingleStep(step)
        return w

    def ask(self, title: str, message: str = "", fields: Any = (), buttons: Any = (tr("\u041e\u041a"), tr("\u041e\u0442\u043c\u0435\u043d\u0430")), extra: Any = None) -> Any:
        """Own dialog, so button captions follow the interface language.

        Returns the field values, "extra" for the extra button, or None.
        """
        dialog = self.gui.QDialog(self.window)
        dialog.setWindowTitle(tr(title))
        layout = self.gui.QVBoxLayout(dialog)
        if message:
            label = self._label(message); label.setMinimumWidth(320); layout.addWidget(label)
        form = self.gui.QGridLayout()
        spins = []
        for r, (caption, value, low, high, enabled) in enumerate(fields):
            spin = self._spin(value, low, high, 2); spin.setEnabled(enabled)
            form.addWidget(self.gui.QLabel(caption), r, 0); form.addWidget(spin, r, 1); spins.append(spin)
        layout.addLayout(form)
        row = self.gui.QHBoxLayout(); row.addStretch(1)
        for caption, code in ((extra, 2), (buttons[0], 1), (buttons[1], 0)):
            if caption is None: continue
            b = self.gui.QPushButton(tr(caption))
            b.clicked.connect(lambda checked=False, c=code: dialog.done(c))
            if code == 1: b.setDefault(True)
            row.addWidget(b)
        layout.addLayout(row)
        result = int(dialog.exec_())
        values = [_num(_read(spin, "value")) for spin in spins]
        dialog.deleteLater()
        if result == 2: return "extra"
        return values if result == 1 else None

    def _icon(self, kind: str) -> Any:
        gui, qt = self.gui, self.core.Qt
        pixmap = gui.QPixmap(48, 48)
        pixmap.fill(gui.QColor(0, 0, 0, 0))
        p = gui.QPainter(pixmap)
        p.setRenderHint(gui.QPainter.Antialiasing, True)
        p.scale(2.0, 2.0)
        color = gui.QColor("#d93636" if kind == "record" else self.colors["text"])
        path = gui.QPainterPath()

        def triangle(a: Any, b: Any, c: Any) -> None:
            path.moveTo(*a); path.lineTo(*b); path.lineTo(*c); path.closeSubpath()

        if kind == "start": path.addRect(5, 5, 3, 14); triangle((19, 5), (9, 12), (19, 19))
        elif kind == "end": triangle((5, 5), (15, 12), (5, 19)); path.addRect(16, 5, 3, 14)
        elif kind == "play": triangle((7, 4), (20, 12), (7, 20))
        elif kind == "pause": path.addRect(6, 5, 4, 14); path.addRect(14, 5, 4, 14)
        elif kind == "record": path.addEllipse(5, 5, 14, 14)
        p.fillPath(path, gui.QBrush(color))
        p.setPen(gui.QPen(color, 2))
        p.setBrush(gui.QBrush())
        if kind in ("eye", "eye_off"):
            p.drawEllipse(self.core.QPointF(12, 12), 10.0, 6.0)
            p.drawEllipse(self.core.QPointF(12, 12), 2.5, 2.5)
            if kind == "eye_off": p.drawLine(4, 20, 20, 4)
        elif kind == "cross":
            p.drawLine(6, 6, 18, 18); p.drawLine(6, 18, 18, 6)
        elif kind in ("vguide", "hguide"):
            p.drawLine(9, 3, 9, 21) if kind == "vguide" else p.drawLine(3, 9, 21, 9)
            p.drawLine(14, 18, 22, 18); p.drawLine(18, 14, 18, 22)
        elif kind == "guides":
            p.setPen(gui.QPen(color, 2, qt.DashLine))
            p.drawLine(9, 2, 9, 22); p.drawLine(2, 15, 22, 15)
        p.end()
        return gui.QIcon(pixmap)

    def _icon_button(self, kind: str, tip: str, fn: Callable[..., Any]) -> Any:
        b = self._button("", fn)
        b.setObjectName("icon")
        b.setFixedSize(38, 32)
        b.setIconSize(self.core.QSize(20, 20))
        b.setIcon(self._icon(kind))
        b.setToolTip(tr(tip))
        return b

    def _refresh_icons(self) -> None:
        for button, kind in self.icon_buttons:
            button.setIcon(self._icon(kind))
        self.play_button.setIcon(self._icon("pause" if self.playing else "play"))

    def add_guide(self, axis: str, position: float) -> tuple[str, int]:
        self.show_guides = True
        self.guides_button.setChecked(True)
        self.guides[axis].append(round(position))
        self.preview.widget.update()
        return axis, len(self.guides[axis]) - 1

    def toggle_guides(self) -> None:
        self.show_guides = not self.show_guides
        self.guides_button.setChecked(self.show_guides)
        self.preview.widget.update()

    def seek(self, seconds: float) -> None:
        self._stop()
        self.current_time = _clamp(seconds, 0.0, self.duration)
        self._sync_slider()
        self.update_preview()

    def _sync_slider(self) -> None:
        self.time_slider.blockSignals(True)
        self.time_slider.setValue(round(1000 * self.current_time / max(0.001, self.duration)))
        self.time_slider.blockSignals(False)

    def align_controls(self, left: float, view_w: float) -> None:
        """Keep the transport bar and timeline within the edges of the video frame."""
        right = _num(_read(self.preview.widget, "width", 1)) - left - view_w
        margins = (int(left), int(max(0.0, right))) if view_w >= 440 else (0, 0)
        if margins != self.control_margins:
            self.control_margins = margins
            self.controls_layout.setContentsMargins(margins[0], 0, margins[1], 0)

    def toggle_language(self) -> None:
        self._stop(); self.save_active_layer()
        spins = lambda: (self.width_spin, self.height_spin, self.fps_spin, self.duration_spin)
        values = [int(_read(w, "value")) for w in spins()]
        codec, delete = int(_read(self.codec_combo, "currentIndex", 0)), self.delete_mode
        sizes = self.splitter.sizes()
        untouched = [layer for layer in self.layers if layer.get("text") == tr(DEFAULT_TEXT)]
        LANG[0] = "en" if LANG[0] == "ru" else "ru"
        try: self.core.QSettings("Fonterior", "VideoVar").setValue("lang", LANG[0])
        except Exception: pass
        for layer in untouched: layer["text"] = tr(DEFAULT_TEXT)
        old = self.body; old.hide()
        self._build_ui(); old.deleteLater()
        for widget, value in zip(spins(), values): widget.setValue(value)
        self.codec_combo.setCurrentIndex(codec); self.delete_checkbox.setChecked(delete)
        self.splitter.setSizes(sizes); self._sync_slider()
        self._render_layers(); self._load_layer_controls(); self._update_theme(); self.update_preview()

    def _build_ui(self) -> None:
        self.icon_buttons: list[Any] = []
        self.alpha_curve = self.color_curve = self.size_curve = self.x_curve = self.y_curve = self.leading_curve = None
        self.axis_editors: list[Any] = []
        self.control_margins = (0, 0)
        self.body = self.gui.QWidget()
        root = self.gui.QHBoxLayout(self.body)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(12)
        # Left side: toolbar, timeline and recording canvas.
        left = self.gui.QWidget()
        left_layout = self.gui.QVBoxLayout(left)
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_layout.setSpacing(8)
        controls = self.gui.QWidget()
        controls.setMinimumWidth(440)
        self.controls_layout = self.gui.QVBoxLayout(controls)
        self.controls_layout.setContentsMargins(0, 0, 0, 0)
        toolbar = self.gui.QHBoxLayout()
        start = self._icon_button("start", tr("\u0412 \u043d\u0430\u0447\u0430\u043b\u043e"), lambda: self.seek(0.0))
        self.play_button = self._icon_button("play", tr("\u0412\u043e\u0441\u043f\u0440\u043e\u0438\u0437\u0432\u0435\u0434\u0435\u043d\u0438\u0435 / \u043f\u0430\u0443\u0437\u0430"), self.toggle_play)
        end = self._icon_button("end", tr("\u0412 \u043a\u043e\u043d\u0435\u0446"), lambda: self.seek(self.duration))
        self.record_button = self._icon_button("record", tr("\u0417\u0430\u043f\u0438\u0441\u044c \u0432\u0438\u0434\u0435\u043e (AVI)"), self.export_video)
        for b in (start, self.play_button, end, self.record_button): toolbar.addWidget(b)
        toolbar.addStretch(1)
        vertical = self._icon_button("vguide", tr("\u0414\u043e\u0431\u0430\u0432\u0438\u0442\u044c \u0432\u0435\u0440\u0442\u0438\u043a\u0430\u043b\u044c\u043d\u0443\u044e \u043d\u0430\u043f\u0440\u0430\u0432\u043b\u044f\u044e\u0449\u0443\u044e"), lambda: self.add_guide("v", self.recording_width / 2))
        horizontal = self._icon_button("hguide", tr("\u0414\u043e\u0431\u0430\u0432\u0438\u0442\u044c \u0433\u043e\u0440\u0438\u0437\u043e\u043d\u0442\u0430\u043b\u044c\u043d\u0443\u044e \u043d\u0430\u043f\u0440\u0430\u0432\u043b\u044f\u044e\u0449\u0443\u044e"), lambda: self.add_guide("h", self.recording_height / 2))
        self.guides_button = self._icon_button("guides", tr("\u041f\u043e\u043a\u0430\u0437\u0430\u0442\u044c / \u0441\u043a\u0440\u044b\u0442\u044c \u043d\u0430\u043f\u0440\u0430\u0432\u043b\u044f\u044e\u0449\u0438\u0435"), self.toggle_guides)
        self.guides_button.setCheckable(True); self.guides_button.setChecked(self.show_guides)
        for b in (vertical, horizontal, self.guides_button): toolbar.addWidget(b)
        self.icon_buttons = [(start, "start"), (end, "end"), (self.record_button, "record"),
                             (vertical, "vguide"), (horizontal, "hguide"), (self.guides_button, "guides")]
        self.time_label = self.gui.QLabel("")
        self.time_label.setFixedWidth(120)
        self.time_label.setAlignment(self.core.Qt.AlignRight | self.core.Qt.AlignVCenter)
        toolbar.addWidget(self.time_label)
        self.controls_layout.addLayout(toolbar)
        self.time_slider = self._no_wheel(self.gui.QSlider, self.core.Qt.Horizontal)
        self.time_slider.setRange(0, 1000)
        self.time_slider.setValue(0)
        self.controls_layout.addWidget(self.time_slider)
        left_layout.addWidget(controls)
        self.preview = PreviewWidget(self)
        left_layout.addWidget(self.preview.widget, 1)
        self.progress = self.gui.QProgressBar()
        self.progress.setVisible(False)
        left_layout.addWidget(self.progress)
        splitter = self.splitter = self.gui.QSplitter(self.core.Qt.Horizontal)
        root.addWidget(splitter)
        splitter.addWidget(left)
        # Right side: same control groups and order as videovar.html.
        scroll = self.gui.QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setMinimumWidth(430)
        panel = self.gui.QWidget()
        panel.setObjectName("side")
        self.panel_layout = self.gui.QVBoxLayout(panel)
        self.panel_layout.setContentsMargins(2, 2, 2, 2)
        self.panel_layout.setSpacing(9)
        scroll.setWidget(panel)
        splitter.addWidget(scroll)
        splitter.setStretchFactor(0, 1)
        splitter.setSizes([850, 600])

        _, layer_layout = self._group(tr("\u0421\u043b\u043e\u0438"), self.panel_layout)
        self.layers_host = self.gui.QWidget()
        self.layers_layout = self.gui.QVBoxLayout(self.layers_host)
        self.layers_layout.setContentsMargins(0, 0, 0, 0); self.layers_layout.setSpacing(4)
        layer_layout.addWidget(self.layers_host)
        layer_layout.addWidget(self._button(tr("+ \u0414\u043e\u0431\u0430\u0432\u0438\u0442\u044c \u0441\u043b\u043e\u0439"), self.add_layer))

        _, text_layout = self._group(tr("\u0422\u0435\u043a\u0441\u0442"), self.panel_layout)
        self.font_button = self._button(tr("\u0412\u044b\u0431\u0440\u0430\u0442\u044c \u0448\u0440\u0438\u0444\u0442 \u0434\u043b\u044f \u0430\u043a\u0442\u0438\u0432\u043d\u043e\u0433\u043e \u0441\u043b\u043e\u044f"), self.choose_layer_font)
        text_layout.addWidget(self.font_button)
        self.font_name_label = self._label(tr("\u0428\u0440\u0438\u0444\u0442 \u043d\u0435 \u0432\u044b\u0431\u0440\u0430\u043d"))
        text_layout.addWidget(self.font_name_label)
        self.text_edit = self.gui.QPlainTextEdit()
        self.text_edit.setPlainText(tr("\u041d\u0430\u0431\u0435\u0440\u0438\u0442\u0435 \u0441\u0432\u043e\u0439 \u0442\u0435\u043a\u0441\u0442."))
        self.text_edit.setMaximumHeight(76)
        text_layout.addWidget(self._label(tr("\u0422\u0435\u043a\u0441\u0442 \u0434\u043b\u044f \u0430\u043d\u0438\u043c\u0430\u0446\u0438\u0438:"))); text_layout.addWidget(self.text_edit)
        align_row = self.gui.QHBoxLayout()
        self.align_buttons = {}
        for key, caption in (("left", tr("\u0421\u043b\u0435\u0432\u0430")), ("center", tr("\u041f\u043e \u0446\u0435\u043d\u0442\u0440\u0443")), ("right", tr("\u0421\u043f\u0440\u0430\u0432\u0430"))):
            b = self.gui.QPushButton(caption); b.setCheckable(True)
            b.clicked.connect(lambda checked=False, k=key: self.set_alignment(k))
            self.align_buttons[key] = b; align_row.addWidget(b)
        text_layout.addLayout(align_row)
        bg_row = self.gui.QHBoxLayout()
        self.bg_button = self._button(tr("\u0426\u0432\u0435\u0442 \u0444\u043e\u043d\u0430\u2026"), self.choose_bg_color)
        self.bg_image_button = self._button(tr("\u0424\u043e\u043d\u043e\u0432\u043e\u0435 \u0438\u0437\u043e\u0431\u0440\u0430\u0436\u0435\u043d\u0438\u0435\u2026"), self.choose_bg_image)
        self.bg_remove_button = self._button(tr("\u0423\u0434\u0430\u043b\u0438\u0442\u044c \u0444\u043e\u043d"), self.remove_bg_image)
        bg_row.addWidget(self.bg_button); bg_row.addWidget(self.bg_image_button); bg_row.addWidget(self.bg_remove_button)
        text_layout.addLayout(bg_row)

        _, mode_layout = self._group(tr("\u0420\u0435\u0436\u0438\u043c \u0440\u0430\u0431\u043e\u0442\u044b \u0441 \u0442\u043e\u0447\u043a\u0430\u043c\u0438"), self.panel_layout)
        self.delete_checkbox = self.gui.QCheckBox(tr("\u0423\u0434\u0430\u043b\u0435\u043d\u0438\u0435 (\u0432\u044b\u043a\u043b\u044e\u0447\u0435\u043d\u043e \u2014 \u0434\u043e\u0431\u0430\u0432\u043b\u0435\u043d\u0438\u0435 \u0438 \u0440\u0435\u0434\u0430\u043a\u0442\u0438\u0440\u043e\u0432\u0430\u043d\u0438\u0435)"))
        self.delete_checkbox.stateChanged.connect(self._delete_mode_changed)
        mode_layout.addWidget(self.delete_checkbox)

        _, alpha_layout = self._group(tr("\u041f\u0440\u043e\u0437\u0440\u0430\u0447\u043d\u043e\u0441\u0442\u044c \u0441\u043b\u043e\u044f"), self.panel_layout)
        self.alpha_curve = None; self.alpha_host = self.gui.QWidget(); self.alpha_layout = self.gui.QVBoxLayout(self.alpha_host)
        self.alpha_layout.setContentsMargins(0,0,0,0); alpha_layout.addWidget(self.alpha_host)

        _, color_layout = self._group(tr("\u0426\u0432\u0435\u0442 \u0442\u0435\u043a\u0441\u0442\u0430"), self.panel_layout)
        self.color_curve = None; self.color_host = self.gui.QWidget(); self.color_layout = self.gui.QVBoxLayout(self.color_host)
        self.color_layout.setContentsMargins(0,0,0,0); color_layout.addWidget(self.color_host)
        color_pick_row = self.gui.QHBoxLayout()
        self.selected_color_button = self._button(tr("\u0426\u0432\u0435\u0442 \u0430\u043a\u0442\u0438\u0432\u043d\u043e\u0439 \u0442\u043e\u0447\u043a\u0438\u2026"), self.choose_curve_color)
        color_pick_row.addWidget(self.selected_color_button); color_layout.addLayout(color_pick_row)

        _, size_layout = self._group(tr("\u0420\u0430\u0437\u043c\u0435\u0440 \u0448\u0440\u0438\u0444\u0442\u0430"), self.panel_layout)
        self.size_host = self.gui.QWidget(); self.size_layout = self.gui.QVBoxLayout(self.size_host); self.size_layout.setContentsMargins(0,0,0,0)
        size_layout.addWidget(self.size_host)

        _, position_layout = self._group(tr("\u0410\u043d\u0438\u043c\u0430\u0446\u0438\u044f \u043f\u043e\u0437\u0438\u0446\u0438\u0438 \u0442\u0435\u043a\u0441\u0442\u0430"), self.panel_layout)
        self.x_host = self.gui.QWidget(); self.x_layout = self.gui.QVBoxLayout(self.x_host); self.x_layout.setContentsMargins(0,0,0,0)
        self.y_host = self.gui.QWidget(); self.y_layout = self.gui.QVBoxLayout(self.y_host); self.y_layout.setContentsMargins(0,0,0,0)
        position_layout.addWidget(self._label(tr("\u0413\u043e\u0440\u0438\u0437\u043e\u043d\u0442\u0430\u043b\u044c\u043d\u043e\u0435 \u0441\u043c\u0435\u0449\u0435\u043d\u0438\u0435 (px)"))); position_layout.addWidget(self.x_host)
        position_layout.addWidget(self._label(tr("\u0412\u0435\u0440\u0442\u0438\u043a\u0430\u043b\u044c\u043d\u043e\u0435 \u0441\u043c\u0435\u0449\u0435\u043d\u0438\u0435 (px)"))); position_layout.addWidget(self.y_host)

        _, leading_layout = self._group(tr("\u0418\u043d\u0442\u0435\u0440\u043b\u0438\u043d\u044c\u044f\u0436 (% \u043e\u0442 \u0440\u043e\u0434\u043d\u043e\u0433\u043e)"), self.panel_layout)
        self.leading_layout = self.gui.QVBoxLayout(); leading_layout.addLayout(self.leading_layout)

        _, axes_layout = self._group(tr("\u041e\u0441\u0438 \u0432\u0430\u0440\u0438\u0430\u0446\u0438\u0439"), self.panel_layout)
        self.axes_host = self.gui.QWidget(); self.axes_layout = self.gui.QVBoxLayout(self.axes_host); self.axes_layout.setContentsMargins(0,0,0,0)
        axes_layout.addWidget(self.axes_host)

        _, settings_layout = self._group(tr("\u041d\u0430\u0441\u0442\u0440\u043e\u0439\u043a\u0438 \u0437\u0430\u043f\u0438\u0441\u0438"), self.panel_layout)
        row = self.gui.QGridLayout()
        self.width_spin = self._spin(800, 100, 4000); self.height_spin = self._spin(600, 100, 4000)
        self.fps_spin = self._spin(30, 1, 90); self.duration_spin = self._spin(5, 1, 7200)
        self.codec_combo = self._no_wheel(self.gui.QComboBox)
        self.codec_combo.addItems([tr("PNG, \u0431\u0435\u0437 \u043f\u043e\u0442\u0435\u0440\u044c"), tr("JPEG, \u0441 \u043f\u043e\u0442\u0435\u0440\u044f\u043c\u0438"), tr("\u0411\u0435\u0437 \u0441\u0436\u0430\u0442\u0438\u044f")])
        for r, (label, widget) in enumerate(((tr("\u0428\u0438\u0440\u0438\u043d\u0430 \u043a\u0430\u0434\u0440\u0430"), self.width_spin), (tr("\u0412\u044b\u0441\u043e\u0442\u0430 \u043a\u0430\u0434\u0440\u0430"), self.height_spin), (tr("\u041a\u0430\u0434\u0440\u043e\u0432 \u0432 \u0441\u0435\u043a\u0443\u043d\u0434\u0443"), self.fps_spin), (tr("\u0414\u043b\u0438\u0442\u0435\u043b\u044c\u043d\u043e\u0441\u0442\u044c (\u0441\u0435\u043a.)"), self.duration_spin), (tr("\u0421\u0436\u0430\u0442\u0438\u0435 \u0432\u0438\u0434\u0435\u043e"), self.codec_combo))):
            row.addWidget(self._label(label), r // 2, (r % 2) * 2)
            row.addWidget(widget, r // 2, (r % 2) * 2 + 1)
        settings_layout.addLayout(row)
        settings_layout.addWidget(self._button(tr("\u0423\u0441\u0442\u0430\u043d\u043e\u0432\u0438\u0442\u044c \u0440\u0430\u0437\u043c\u0435\u0440 \u043e\u0431\u043b\u0430\u0441\u0442\u0438 \u0437\u0430\u043f\u0438\u0441\u0438"), self.apply_video_size))

        _, project_layout = self._group(tr("\u0423\u043f\u0440\u0430\u0432\u043b\u0435\u043d\u0438\u0435 \u043f\u0440\u043e\u0435\u043a\u0442\u043e\u043c"), self.panel_layout)
        project_layout.addWidget(self._button(tr("\u041d\u043e\u0432\u044b\u0439 \u043f\u0440\u043e\u0435\u043a\u0442"), self.new_project))
        project_layout.addWidget(self._button(tr("\u0421\u043e\u0445\u0440\u0430\u043d\u0438\u0442\u044c \u043f\u0440\u043e\u0435\u043a\u0442"), self.save_project))
        project_layout.addWidget(self._button(tr("\u0417\u0430\u0433\u0440\u0443\u0437\u0438\u0442\u044c \u043f\u0440\u043e\u0435\u043a\u0442"), self.load_project))
        footer = self.gui.QHBoxLayout()
        footer.setContentsMargins(11, 0, 11, 0)  # line up with the project buttons
        self.theme_button = self._button(tr("\u0421\u043c\u0435\u043d\u0438\u0442\u044c \u0442\u0435\u043c\u0443"), self.toggle_theme)
        language = self._button("English" if LANG[0] == "ru" else tr("\u0420\u0443\u0441\u0441\u043a\u0438\u0439"), self.toggle_language)
        self.status_label = self._label(tr("\u0413\u043e\u0442\u043e\u0432\u043e"))
        self.status_label.setMinimumWidth(1)
        self.status_label.setAlignment(self.core.Qt.AlignRight | self.core.Qt.AlignVCenter)
        footer.addWidget(self.theme_button); footer.addWidget(language); footer.addWidget(self.status_label, 1)
        self.panel_layout.addLayout(footer)
        self.panel_layout.addStretch(1)

        self.text_edit.textChanged.connect(self._text_changed)
        self.time_slider.valueChanged.connect(self._time_slider_changed)
        self.duration_spin.valueChanged.connect(self._duration_changed)
        self.root.addWidget(self.body)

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
            name = str(layer.get("name", tr("\u0421\u043b\u043e\u0439")))
            number = re.match(r"(?:\u0421\u043b\u043e\u0439|Layer) (\d+)$", name)
            if number: name = tr("\u0421\u043b\u043e\u0439 %d") % int(number.group(1))
            select = self.gui.QPushButton(name)
            select.setFixedHeight(32)
            select.setCheckable(True); select.setChecked(i == self.active_index)
            select.clicked.connect(lambda checked=False, ix=i: self.set_active_layer(ix))
            visible = self._icon_button("eye" if layer.get("visible", True) else "eye_off", tr("\u041f\u043e\u043a\u0430\u0437\u0430\u0442\u044c/\u0441\u043a\u0440\u044b\u0442\u044c \u0441\u043b\u043e\u0439"),
                                        lambda ix=i: self.toggle_layer_visibility(ix))
            remove = self._icon_button("cross", tr("\u0423\u0434\u0430\u043b\u0438\u0442\u044c \u0441\u043b\u043e\u0439"), lambda ix=i: self.remove_layer(ix))
            row.setContentsMargins(0, 0, 0, 0)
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
            self.status_label.setText(tr("\u041d\u0435\u043b\u044c\u0437\u044f \u0443\u0434\u0430\u043b\u0438\u0442\u044c \u043f\u043e\u0441\u043b\u0435\u0434\u043d\u0438\u0439 \u0441\u043b\u043e\u0439.")); return
        self.layers.pop(index)
        if index < self.active_index: self.active_index -= 1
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
        layer.setdefault("leading", [{"t": 0.0, "v": 100.0}, {"t": 1.0, "v": 100.0}])
        self.text_edit.blockSignals(True); self.text_edit.setPlainText(layer.get("text", "")); self.text_edit.blockSignals(False)
        for key, b in self.align_buttons.items(): b.setChecked(layer.get("align") == key)
        self.font_name_label.setText(_font_label(layer.get("font")) if layer.get("font") is not None else tr("\u0428\u0440\u0438\u0444\u0442 \u043d\u0435 \u0432\u044b\u0431\u0440\u0430\u043d"))
        for layout in (self.alpha_layout, self.color_layout, self.size_layout, self.x_layout, self.y_layout, self.leading_layout, self.axes_layout): self._clear_layout(layout)
        self.alpha_curve = CurveEditor(self, layer["alpha"], "alpha", 0.0, 1.0, 1.0); self.alpha_layout.addWidget(self.alpha_curve.widget); self.alpha_curve.paint()
        self.color_curve = ColorCurveEditor(self, layer["color"]); self.color_layout.addWidget(self.color_curve.widget); self.color_curve.paint()
        self.size_curve = CurveEditor(self, layer["size"], "size", 1.0, 1000.0, 50.0); self.size_layout.addWidget(self.size_curve.widget); self.size_curve.paint()
        self.x_curve = CurveEditor(self, layer["x_offset"], "x", -2000.0, 2000.0, 0.0); self.x_layout.addWidget(self.x_curve.widget); self.x_curve.paint()
        self.y_curve = CurveEditor(self, layer["y_offset"], "y", -2000.0, 2000.0, 0.0); self.y_layout.addWidget(self.y_curve.widget); self.y_curve.paint()
        self.leading_curve = CurveEditor(self, layer["leading"], "leading", 0.0, 300.0, 100.0); self.leading_layout.addWidget(self.leading_curve.widget)
        self.axis_editors = []
        for axis in layer.get("axes", []):
            tag = axis["tag"]
            box = self.gui.QGroupBox("%s (%s)  [%g \u2026 %g]" % (axis.get("name", tag), tag, axis["min"], axis["max"]))
            lay = self.gui.QVBoxLayout(box); lay.setContentsMargins(6, 7, 6, 6)
            curve = CurveEditor(self, layer["axis_curves"].setdefault(tag, [{"t":0,"v":axis["default"]},{"t":1,"v":axis["default"]}]), tag, axis["min"], axis["max"], axis["default"])
            lay.addWidget(curve.widget); curve.paint(); self.axes_layout.addWidget(box); self.axis_editors.append(curve)
        if not layer.get("axes"):
            self.axes_layout.addWidget(self._label(tr("\u0423 \u0432\u044b\u0431\u0440\u0430\u043d\u043d\u043e\u0433\u043e \u0448\u0440\u0438\u0444\u0442\u0430 \u043d\u0435\u0442 \u0432\u0430\u0440\u0438\u0430\u0442\u0438\u0432\u043d\u044b\u0445 \u043e\u0441\u0435\u0439.")))

    def choose_layer_font(self) -> None:
        self._refresh_font_list()
        if not self.fonts:
            self.status_label.setText(tr("\u0412 FontLab \u043d\u0435\u0442 \u0434\u043e\u0441\u0442\u0443\u043f\u043d\u044b\u0445 \u043e\u0442\u043a\u0440\u044b\u0442\u044b\u0445 \u0448\u0440\u0438\u0444\u0442\u043e\u0432.")); return
        names = [_font_label(f) for f in self.fonts]
        current = self.active_layer().get("font") if self.active_layer() else None
        current_ix = next((i for i, f in enumerate(self.fonts) if f is current), 0)
        dialog = self.gui.QInputDialog(self.window)
        dialog.setWindowTitle(tr("\u0428\u0440\u0438\u0444\u0442 \u0441\u043b\u043e\u044f")); dialog.setLabelText(tr("\u0412\u044b\u0431\u0435\u0440\u0438\u0442\u0435 \u043e\u0434\u0438\u043d \u0438\u0437 \u043e\u0442\u043a\u0440\u044b\u0442\u044b\u0445 \u0432 FontLab \u0448\u0440\u0438\u0444\u0442\u043e\u0432:"))
        dialog.setComboBoxItems(names); dialog.setTextValue(names[current_ix])
        dialog.setOkButtonText(tr("\u041e\u041a")); dialog.setCancelButtonText(tr("\u041e\u0442\u043c\u0435\u043d\u0430"))
        if not dialog.exec_(): return
        ix = names.index(str(_read(dialog, "textValue")))
        layer = self.active_layer()
        if layer is None: return
        old_defaults = {a["tag"]: a["default"] for a in layer.get("axes", [])}
        curves = dict(layer.get("axis_curves", {}))
        layer["font"] = self.fonts[ix]; layer["font_path"] = _font_path(self.fonts[ix])
        layer["axes"] = self._font_axes(self.fonts[ix])
        for a in layer["axes"]:
            tag, default = a["tag"], a["default"]
            points = curves.get(tag) or []
            old = old_defaults.get(tag)
            untouched = old is not None and all(abs(_num(p.get("v")) - old) < 1e-6 for p in points)
            if not points or untouched:
                points = [{"t": 0.0, "v": default}, {"t": 1.0, "v": default}]
            curves[tag] = [{"t": p["t"], "v": _clamp(_num(p.get("v"), default), a["min"], a["max"])} for p in points]
        layer["axis_curves"] = curves
        self._load_layer_controls(); self.update_preview(); self.status_label.setText(tr("\u0428\u0440\u0438\u0444\u0442 \u0441\u043b\u043e\u044f \u0438\u0437\u043c\u0435\u043d\u0451\u043d."))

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
        chosen = self.gui.QColorDialog.getColor(self.gui.QColor(initial), self.window, tr("\u0426\u0432\u0435\u0442 \u0442\u0435\u043a\u0441\u0442\u0430"))
        if chosen.isValid():
            layer["color"][ix]["color"] = chosen.name(); self.color_curve.paint(); self.update_preview(); self.save_active_layer()

    def choose_bg_color(self) -> None:
        c = self.gui.QColorDialog.getColor(self.gui.QColor(self.bg_color), self.window, tr("\u0426\u0432\u0435\u0442 \u0444\u043e\u043d\u0430"))
        if c.isValid(): self.bg_color = c.name(); self.update_preview()

    def choose_bg_image(self) -> None:
        path = self.gui.QFileDialog.getOpenFileName(self.window, tr("\u0424\u043e\u043d\u043e\u0432\u043e\u0435 \u0438\u0437\u043e\u0431\u0440\u0430\u0436\u0435\u043d\u0438\u0435"), "", tr("\u0418\u0437\u043e\u0431\u0440\u0430\u0436\u0435\u043d\u0438\u044f") + " (*.png *.jpg *.jpeg *.bmp *.gif)")
        if isinstance(path, (tuple, list)): path = path[0] if path else ""
        if not path: return
        image = self.gui.QImage(str(path))
        if image.isNull(): self._error(tr("\u041d\u0435 \u0443\u0434\u0430\u043b\u043e\u0441\u044c \u0437\u0430\u0433\u0440\u0443\u0437\u0438\u0442\u044c \u0438\u0437\u043e\u0431\u0440\u0430\u0436\u0435\u043d\u0438\u0435"), RuntimeError(str(path))); return
        self.bg_image, self.bg_image_path = image, str(path); self.update_preview()

    def remove_bg_image(self) -> None:
        self.bg_image = None; self.bg_image_path = ""; self.update_preview()

    def apply_video_size(self) -> None:
        self.recording_width = int(_read(self.width_spin, "value", 800)); self.recording_height = int(_read(self.height_spin, "value", 600))
        for layer in self.layers:
            if not layer.get("position") or layer["position"].get("x") == 400.0: layer["position"]["x"] = self.recording_width / 2
            if not layer.get("position") or layer["position"].get("y") == 300.0: layer["position"]["y"] = self.recording_height / 2
        self.update_preview(); self.status_label.setText(tr("\u0420\u0430\u0437\u043c\u0435\u0440 \u043e\u0431\u043b\u0430\u0441\u0442\u0438 \u0437\u0430\u043f\u0438\u0441\u0438 \u043e\u0431\u043d\u043e\u0432\u043b\u0451\u043d."))

    def _duration_changed(self, value: Any) -> None:
        self.duration = max(0.1, _num(value, 5.0)); self.current_time = min(self.current_time, self.duration); self.update_preview()

    def _time_slider_changed(self, value: int) -> None:
        self.current_time = self.duration * int(value) / 1000.0
        self.update_preview()

    def update_preview(self) -> None:
        self.duration = _num(_read(self.duration_spin, "value", 5.0), 5.0) if hasattr(self, "duration_spin") else self.duration
        self.fps = int(_read(self.fps_spin, "value", 30)) if hasattr(self, "fps_spin") else self.fps
        if hasattr(self, "preview"):
            self.time_label.setText(tr("%.2f / %.2f \u0441") % (self.current_time, self.duration))
            self.preview.widget.update()
        for name in ("alpha_curve", "size_curve", "x_curve", "y_curve", "color_curve", "leading_curve"):
            curve = getattr(self, name, None)
            if curve is not None:
                curve.paint()
        for curve in getattr(self, "axis_editors", []):
            curve.paint()

    def toggle_play(self) -> None:
        if self.playing: self._stop(); return
        self.duration = max(0.1, _num(_read(self.duration_spin, "value", 5.0), 5.0))
        if self.current_time >= self.duration: self.current_time = 0.0
        self.playing = True; self.start_ms = _num(self.core.QDateTime.currentMSecsSinceEpoch()) - self.current_time * 1000.0
        self.play_button.setIcon(self._icon("pause")); self._timer.start(16)

    def _tick(self) -> None:
        now = _num(self.core.QDateTime.currentMSecsSinceEpoch())
        self.current_time = (now - self.start_ms) / 1000.0
        if self.current_time >= self.duration:
            self.current_time = self.duration; self._stop()
        self._sync_slider()
        self.update_preview()

    def _stop(self) -> None:
        self.playing = False
        try: self._timer.stop()
        except Exception: pass
        if hasattr(self, "play_button"): self.play_button.setIcon(self._icon("play"))

    def _layer_axis_values(self, layer: dict[str, Any], t: float) -> dict[str, float]:
        return {a["tag"]: _interp(layer.get("axis_curves", {}).get(a["tag"], []), t, a["default"]) for a in layer.get("axes", [])}

    def _project_data(self) -> dict[str, Any]:
        serial_layers = []
        for layer in self.layers:
            item = {k: v for k, v in layer.items() if k not in ("font",)}
            item["font_path"] = _font_path(layer.get("font")) or item.get("font_path", "")
            serial_layers.append(item)
        return {"schema": PROJECT_SCHEMA, "version": PROJECT_VERSION,
                "layers": serial_layers, "guides": self.guides, "active_layer": self.active_index,
                "background_color": self.bg_color, "background_image": self.bg_image_path,
                "width": self.recording_width, "height": self.recording_height,
                "fps": self.fps, "duration": self.duration}

    def save_project(self) -> None:
        path = self.gui.QFileDialog.getSaveFileName(self.window, tr("\u0421\u043e\u0445\u0440\u0430\u043d\u0438\u0442\u044c \u043f\u0440\u043e\u0435\u043a\u0442 VideoVar"), "VideoVar.vvproj", tr("\u041f\u0440\u043e\u0435\u043a\u0442 VideoVar") + " (*.vvproj);;JSON (*.json)")
        if isinstance(path, (tuple, list)): path = path[0] if path else ""
        if not path: return
        if not os.path.splitext(str(path))[1]: path = str(path) + ".vvproj"
        try:
            with open(str(path), "w", encoding="utf-8") as f: json.dump(self._project_data(), f, ensure_ascii=False, indent=2)
            self.status_label.setText(tr("\u041f\u0440\u043e\u0435\u043a\u0442 \u0441\u043e\u0445\u0440\u0430\u043d\u0451\u043d: ") + str(path))
        except Exception as e: self._error(tr("\u041d\u0435 \u0443\u0434\u0430\u043b\u043e\u0441\u044c \u0441\u043e\u0445\u0440\u0430\u043d\u0438\u0442\u044c \u043f\u0440\u043e\u0435\u043a\u0442"), e)

    def load_project(self) -> None:
        path = self.gui.QFileDialog.getOpenFileName(self.window, tr("\u0417\u0430\u0433\u0440\u0443\u0437\u0438\u0442\u044c \u043f\u0440\u043e\u0435\u043a\u0442 VideoVar"), "", tr("\u041f\u0440\u043e\u0435\u043a\u0442 VideoVar") + " (*.vvproj *.json)")
        if isinstance(path, (tuple, list)): path = path[0] if path else ""
        if not path: return
        try:
            with open(str(path), "r", encoding="utf-8") as f: data = json.load(f)
            if data.get("schema") != PROJECT_SCHEMA: raise ValueError(tr("\u0424\u0430\u0439\u043b \u043d\u0435 \u044f\u0432\u043b\u044f\u0435\u0442\u0441\u044f \u043f\u0440\u043e\u0435\u043a\u0442\u043e\u043c VideoVar."))
            self._refresh_font_list()
            fonts_by_path = {_font_path(f): f for f in self.fonts if _font_path(f)}
            restored = []
            for raw in data.get("layers", []):
                item = dict(raw); item.setdefault("leading", [{"t": 0.0, "v": 100.0}, {"t": 1.0, "v": 100.0}]); item.setdefault("align", "left"); item["font"] = fonts_by_path.get(item.get("font_path", ""))
                if item["font"] is not None:
                    item["axes"] = _font_axes(item["font"])
                    for ax in item["axes"]:
                        item.setdefault("axis_curves", {}).setdefault(ax["tag"], [{"t":0.0,"v":ax["default"]},{"t":1.0,"v":ax["default"]}])
                else: item["axes"] = []
                restored.append(item)
            if not restored: raise ValueError(tr("\u0412 \u043f\u0440\u043e\u0435\u043a\u0442\u0435 \u043d\u0435\u0442 \u0441\u043b\u043e\u0451\u0432."))
            self.layers = restored; self.active_index = min(int(data.get("active_layer", 0)), len(restored)-1)
            saved = data.get("guides") or {}
            self.guides = {axis: [_num(v) for v in saved.get(axis, [])] for axis in ("v", "h")}
            self.bg_color = str(data.get("background_color", "#ffffff"))
            self.bg_image_path = str(data.get("background_image", ""))
            self.bg_image = self.gui.QImage(self.bg_image_path) if self.bg_image_path and os.path.exists(self.bg_image_path) else None
            self.recording_width = int(data.get("width", 800)); self.recording_height = int(data.get("height", 600))
            self.width_spin.setValue(self.recording_width); self.height_spin.setValue(self.recording_height)
            self.fps_spin.setValue(int(data.get("fps", 30))); self.duration_spin.setValue(float(data.get("duration", 5)))
            self.duration = float(data.get("duration", 5)); self._render_layers(); self._load_layer_controls(); self.update_preview()
            self.status_label.setText(tr("\u041f\u0440\u043e\u0435\u043a\u0442 \u0437\u0430\u0433\u0440\u0443\u0436\u0435\u043d. \u0428\u0440\u0438\u0444\u0442\u044b \u0434\u043e\u043b\u0436\u043d\u044b \u0431\u044b\u0442\u044c \u043e\u0442\u043a\u0440\u044b\u0442\u044b \u0432 FontLab."))
        except Exception as e: self._error(tr("\u041d\u0435 \u0443\u0434\u0430\u043b\u043e\u0441\u044c \u043e\u0442\u043a\u0440\u044b\u0442\u044c \u043f\u0440\u043e\u0435\u043a\u0442"), e)

    def new_project(self) -> None:
        if self.ask(tr("\u041d\u043e\u0432\u044b\u0439 \u043f\u0440\u043e\u0435\u043a\u0442"), tr("\u0421\u043e\u0437\u0434\u0430\u0442\u044c \u043d\u043e\u0432\u044b\u0439 \u043f\u0440\u043e\u0435\u043a\u0442? \u0422\u0435\u043a\u0443\u0449\u0438\u0439 \u043d\u0435\u0441\u043e\u0445\u0440\u0430\u043d\u0451\u043d\u043d\u044b\u0439 \u043f\u0440\u043e\u0435\u043a\u0442 \u0431\u0443\u0434\u0435\u0442 \u0437\u0430\u043c\u0435\u043d\u0451\u043d."), buttons=(tr("\u0414\u0430"), tr("\u041d\u0435\u0442"))) is None:
            return
        self.layers = [_new_layer(self.font, 0)] if self.font is not None else []
        self.active_index = 0; self.bg_color = "#ffffff"; self.bg_image = None; self.bg_image_path = ""
        self.current_time = 0.0; self.guides = {"v": [], "h": []}; self._render_layers()
        if self.layers: self._load_layer_controls()
        self.update_preview(); self.status_label.setText(tr("\u0421\u043e\u0437\u0434\u0430\u043d \u043d\u043e\u0432\u044b\u0439 \u043f\u0440\u043e\u0435\u043a\u0442."))

    def _render_to_image(self, t: float) -> Any:
        image = self.gui.QImage(self.recording_width, self.recording_height, self.gui.QImage.Format_ARGB32)
        image.fill(self.gui.QColor(self.bg_color))
        painter = self.gui.QPainter(image)
        painter.setRenderHint(self.gui.QPainter.Antialiasing, True)
        if self.bg_image is not None and not self.bg_image.isNull(): painter.drawImage(self.core.QRectF(0, 0, self.recording_width, self.recording_height), self.bg_image)
        self.preview.draw_layers(painter, t / max(0.001, self.duration))
        painter.end()
        return image

    def export_video(self) -> None:
        path = self.gui.QFileDialog.getSaveFileName(self.window, tr("\u0417\u0430\u043f\u0438\u0441\u0430\u0442\u044c \u0432\u0438\u0434\u0435\u043e"), "VideoVar.avi", tr("\u0412\u0438\u0434\u0435\u043e AVI") + " (*.avi)")
        if isinstance(path, (tuple, list)): path = path[0] if path else ""
        if not path: return
        path = str(path)
        if not path.lower().endswith(".avi"): path += ".avi"
        self._stop(); self.save_active_layer()
        fps = int(_read(self.fps_spin, "value", 30)); duration = float(_read(self.duration_spin, "value", 5.0))
        frames = max(1, round(fps * duration))
        width = int(_read(self.width_spin, "value", 800)); height = int(_read(self.height_spin, "value", 600))
        self.recording_width, self.recording_height, self.duration = width, height, duration
        ext = (".png", ".jpg", "")[int(_read(self.codec_combo, "currentIndex", 0))]
        # Compressed size is not known in advance; the writer checks the 4 GB limit.
        total = 0 if ext else frames * (width * height * 4 + 24) + 4096
        part, writer, progress, time_before = path + ".part", None, None, self.current_time
        try:
            if total > 0xFFFFFFFF:
                raise ValueError(tr("\u041f\u043e\u043b\u0443\u0447\u0438\u0442\u0441\u044f %.1f \u0413\u0411, \u0430 AVI \u0432\u043c\u0435\u0449\u0430\u0435\u0442 \u0434\u043e 4 \u0413\u0411. \u0423\u043c\u0435\u043d\u044c\u0448\u0438\u0442\u0435 \u043a\u0430\u0434\u0440, FPS \u0438\u043b\u0438 \u0434\u043b\u0438\u0442\u0435\u043b\u044c\u043d\u043e\u0441\u0442\u044c.") % (total / 1024 ** 3))
            if total > shutil.disk_usage(os.path.dirname(os.path.abspath(path))).free:
                raise OSError(tr("\u041d\u0435 \u0445\u0432\u0430\u0442\u0430\u0435\u0442 \u043c\u0435\u0441\u0442\u0430 \u043d\u0430 \u0434\u0438\u0441\u043a\u0435: \u043d\u0443\u0436\u043d\u043e %d \u041c\u0411.") % (total // 1024 ** 2))
            progress = self.gui.QProgressDialog(tr("\u0417\u0430\u043f\u0438\u0441\u044c \u0432\u0438\u0434\u0435\u043e") if ext else tr("\u0417\u0430\u043f\u0438\u0441\u044c \u0432\u0438\u0434\u0435\u043e, \u043e\u043a\u043e\u043b\u043e %d \u041c\u0411") % (total // 1024 ** 2), tr("\u041e\u0442\u043c\u0435\u043d\u0430"), 0, frames, self.window)
            progress.setWindowModality(self.core.Qt.ApplicationModal); progress.setMinimumDuration(0); progress.show()
            writer = AviWriter(self.gui, part, width, height, fps, frames, part + ext if ext else "")
            for i in range(frames):
                self.gui.QApplication.processEvents()
                if _read(progress, "wasCanceled", False):
                    self.status_label.setText(tr("\u0417\u0430\u043f\u0438\u0441\u044c \u043e\u0442\u043c\u0435\u043d\u0435\u043d\u0430"))
                    return
                writer.write_frame(self._render_to_image(duration * i / max(1, frames - 1)))
                progress.setValue(i + 1)
            writer.finish(); writer = None
            os.replace(part, path)
            self.status_label.setText(tr("\u0412\u0438\u0434\u0435\u043e \u0437\u0430\u043f\u0438\u0441\u0430\u043d\u043e: ") + path)
        except Exception as e: self._error(tr("\u041e\u0448\u0438\u0431\u043a\u0430 \u0437\u0430\u043f\u0438\u0441\u0438 \u0432\u0438\u0434\u0435\u043e"), e)
        finally:
            if writer is not None: writer.close()
            for leftover in (part, part + ".png", part + ".jpg"):
                if os.path.exists(leftover): os.remove(leftover)
            if progress is not None: progress.close()
            self.current_time = time_before; self.update_preview()

    def toggle_theme(self) -> None:
        self.dark = not self.dark; self.colors = dict(DARK if self.dark else LIGHT); self._update_theme()
        self._refresh_icons(); self._render_layers()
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
            QPushButton { background: %(panel2)s; border: 1px solid %(border)s; border-radius: 4px; padding: 5px 8px; }
            QPushButton:hover { background: %(selection)s; }
            QPushButton:checked { background: %(selection)s; border-color: %(accent)s; }
            QPlainTextEdit, QSpinBox, QDoubleSpinBox, QListWidget, QComboBox { background: %(input)s; border: 1px solid %(border)s; border-radius: 4px; padding: 4px; }
            QScrollArea { border: none; background: %(side)s; }
            QWidget#side { background: %(side)s; }
            QPushButton#icon { padding: 0px; }
            QScrollBar:vertical { background: %(side)s; width: 10px; margin: 0; }
            QScrollBar::handle:vertical { background: %(border)s; border-radius: 4px; min-height: 30px; }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
            QCheckBox { spacing: 6px; }
            QSlider::groove:horizontal { height: 4px; background: %(border)s; border-radius: 2px; }
            QSlider::handle:horizontal { width: 12px; margin: -5px 0; background: %(accent)s; border-radius: 6px; }
            QProgressBar { border: 1px solid %(border)s; border-radius: 4px; text-align: center; }
            QProgressBar::chunk { background: %(accent)s; }
        """ % c)

    def _error(self, title: str, error: Exception) -> None:
        self.status_label.setText(tr(title) + ": " + str(error))
        self.ask(title, str(error), buttons=(tr("\u041e\u041a"), None))


def main() -> Any:
    try:
        import fontlab as fl
        from PythonQt import QtCore, QtGui
        font = fl.CurrentFont()
        if font is None:
            QtGui.QMessageBox.information(None, APP_TITLE, tr("\u041e\u0442\u043a\u0440\u043e\u0439\u0442\u0435 \u0432\u0430\u0440\u0438\u0430\u0442\u0438\u0432\u043d\u044b\u0439 \u0448\u0440\u0438\u0444\u0442 \u0432 FontLab \u0438 \u0437\u0430\u043f\u0443\u0441\u0442\u0438\u0442\u0435 VideoVar \u0441\u043d\u043e\u0432\u0430."))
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