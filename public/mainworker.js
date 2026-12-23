const clientId = (typeof crypto !== 'undefined' && crypto.randomUUID) ? crypto.randomUUID() : ('c-' + Date.now());
const fontSelect = document.getElementById('font-select');
const fontSizeSlider = document.getElementById('font-size');
const fontSizeValue = document.getElementById('font-size-value');
const slidersContainer = document.getElementById('sliders-container');
const previewContainer = document.getElementById('preview-container');
const resetSettingsBtn = document.getElementById('reset-settings-btn');
const bgSelect = document.getElementById('bg-select');
const compareModeSelect = document.getElementById('compare-mode');
const typographyContainer = document.getElementById('typography-container');
const themeToggle = document.getElementById('theme-toggle');
const variationsContainer = document.getElementById('variations-container');
const glyphsPrevBtn = document.getElementById('glyphs-prev-btn');
const glyphsNextBtn = document.getElementById('glyphs-next-btn');
const glyphsPageInfo = document.getElementById('glyphs-page-info');
const studioBtnText = document.getElementById('studio-btn-text');
const GLYPHS_PER_PAGE = 120;
const metadataRetries = new Map();
let currentStudioElement = null;

let isLoadFontMetadataRunning = false;

let currentColorTarget = null; // 'text' или 'bg'
const textColorPreview = document.getElementById('text-color-preview');
const bgColorPreview = document.getElementById('bg-color-preview');

let selectedHue = 0;
let selectedSaturation = 100;
let selectedLightness = 50;
let selectedColor = '#000000';


const colorPickerModal = document.getElementById('color-picker-modal');
const colorInput = document.getElementById('color-input');
const hexValue = document.getElementById('hex-value');
const rgbValue = document.getElementById('rgb-value');
const cmykValue = document.getElementById('cmyk-value');
const applyColorBtn = document.getElementById('apply-color');
const closeColorPicker = document.getElementById('close-color-picker');

function debugLog(...args) {
    console.log("[DEBUG]", ...args);
}


// Добавляем переменную для отслеживания кнопки "Набор знаков"
let glyphsPresetBtn = null;

// Состояние вьюпортов
const defaultViewportState = {
  text: 'AaBbCcDdАаБбВв',
  fontSize: 50,
  studio: null,
  font: null,
  axes: {},
  variations: {},
  typography: {},
  background: 'solid',
  glyphsMode: false,
  glyphsPage: 1,
  totalGlyphsPages: 1,
  textAlign: 'left',
  textColor: '',
  backgroundColor: '',
  loadedFontFace: null,
  loadedFontUrl: null
};

let viewports = [];
let activeViewportIndex = 0;
let fontRendering = null;
const metadataCache = new Map();
let progressInterval = null;

// Пресеты текста
const textPresets = {
  cyrillic: "Жаркий июльский день выдался удивительно тихим. Звонкие жаворонки кружили над полем, где цвели ромашки и клевер. Весёлый пёс Зефир бегал по лужайке, поднимая пыль и прячась в высокой траве. Ветер играл листьями, принося запах мяты и речной воды. Мы сидели на веранде, пили чай с лимоном и слушали, как звенит лето. Таким был тёплый и добрый день.",
  latin: "A joyful breeze swept through the quiet village as the golden sun rose above the hills. Children laughed and zigzagged across the meadow, chasing butterflies and flying paper kites. Quentin, the old fox terrier, barked happily near the lilac bushes. Zoe and Max sipped lemonade with crushed ice. The day felt perfect — full of light, life, and laughter.",
  symbols: "1234567890 @#$%^&*(){}[]",
  glyphs: "AaBbCcАаБбВв"
};

// Добавим функцию для применения текущего шрифта и размера ко всем вьюпортам
function applyCurrentFontToAllViewports() {
    const currentFont = fontSelect.value;
    if (!currentFont) return;

    for (let i = 0; i < viewports.length; i++) {
        viewports[i].font = currentFont;
        viewports[i].fontSize = 20;
        
        const viewportElement = document.querySelector(`.viewport[data-id="${i}"] .viewport-content`);
        if (viewportElement) {
            viewportElement.style.fontSize = '20px';
        }
    }
    
    // Загружаем метаданные шрифта и применяем ко всем вьюпортам
    loadFontMetadata(currentFont).then(() => {
        // После загрузки шрифта обновляем все вьюпорты
        renderAllViewports();
    });
}

// Добавим функцию для рендера всех вьюпортов
function renderAllViewports() {
    for (let i = 0; i < viewports.length; i++) {
        const state = viewports[i];
        const viewportElement = document.querySelector(`.viewport[data-id="${i}"] .viewport-content`);
        
        if (viewportElement && state.font) {
            const parts = String(state.font).split('/');
            const studio = parts[0];
            const fontName = parts.slice(1).join('/');
            const familyName = `SecuredFont_${studio}_${fontName}`.replace(/\//g, '_');
            
            viewportElement.style.fontFamily = `"${familyName}", sans-serif`;
            viewportElement.style.fontSize = `${state.fontSize}px`;
        }
    }
}


function qs(sel, root = document) { return root.querySelector(sel); }
function qsa(sel, root = document) { return Array.from(root.querySelectorAll(sel)); }
function sleep(ms) { return new Promise(res => setTimeout(res, ms)); }

// Инициализация вьюпортов
function initViewports(mode = 'single', initialContent = null, initialState = null) {
  if (!previewContainer) return;
  previewContainer.className = 'preview-container ' + mode;
  previewContainer.innerHTML = '';
  viewports = [];

  let viewportCount = 1;
  if (mode === 'vertical-2' || mode === 'horizontal-2') viewportCount = 2;
  if (mode === 'vertical-3') viewportCount = 3;
  if (mode === 'mixed') viewportCount = 3;
  if (mode === 'grid-4') viewportCount = 4;

  for (let i = 0; i < viewportCount; i++) {
    const viewport = document.createElement('div');
    viewport.className = 'viewport';
    viewport.dataset.id = i;

    const content = document.createElement('div');
    content.className = 'preview-content viewport-content';
    content.contentEditable = 'true';

    if (initialState) {
        content.textContent = initialState.text || 'Съешь ещё этих мягких французских булочек, да выпей же чаю. 01: 23! 45? 67& 89$ Quick brown fox jumps over the lazy dog. AaGgHhKk ЁёЖжДдЙйКкЪъ';
        content.style.fontSize = `${initialState.fontSize || 20}px`;
    } else if (i === 0 && initialContent) {
        const clone = initialContent.cloneNode(true);
        clone.classList.add('viewport-content');
        viewport.appendChild(clone);
    } else {
        content.textContent = 'Съешь ещё этих мягких французских булочек, да выпей же чаю. 01: 23! 45? 67& 89$ Quick brown fox jumps over the lazy dog. AaGgHhKk ЁёЖжДдЙйКкЪъ';
        content.style.fontSize = '20px';
    }

    viewport.appendChild(content);
    previewContainer.appendChild(viewport);	

    // Инициализируем состояние вьюпорта
    viewports.push(JSON.parse(JSON.stringify(initialState || defaultViewportState)));

  
  }

  setActiveViewport(0);
  setupViewportEvents();
  updateControlsFromViewport();
}

// Установка событий для вьюпортов
function setupViewportEvents() {
  document.querySelectorAll('.viewport').forEach(viewport => {
    viewport.addEventListener('click', function () {
      const index = parseInt(this.dataset.id, 10);
      setActiveViewport(index);
    });
  });
}

// Управление активным вьюпортом
function setActiveViewport(index) {
  document.querySelectorAll('.viewport').forEach((v, i) => v.classList.toggle('active', i === index));
  activeViewportIndex = Math.max(0, Math.min(index, viewports.length - 1));
  updateControlsFromViewport();
}

function getActiveViewportState() {
  if (activeViewportIndex >= viewports.length) activeViewportIndex = 0;
  return viewports[activeViewportIndex];
}

function updateControlsFromViewport() {
  const state = getActiveViewportState();
  const activeViewport = document.querySelector('.viewport.active .viewport-content');
  if (activeViewport) {
    if (!state.glyphsMode) {
      state.text = activeViewport.textContent || state.text;
    }
  }

  // Обновляем только превью цветов, без форматов
  if (state.textColor) {
    textColorPreview.style.backgroundColor = state.textColor;
  } else {
    textColorPreview.style.backgroundColor = 'var(--text)';
  }
  
  if (state.backgroundColor) {
    bgColorPreview.style.backgroundColor = state.backgroundColor;
  } else {
    bgColorPreview.style.backgroundColor = 'var(--card)';
  }

  if (fontSizeSlider) fontSizeSlider.value = state.fontSize;
  if (fontSizeValue) fontSizeValue.textContent = String(state.fontSize);
  if (bgSelect) bgSelect.value = state.background || 'solid';
  updatePreviewBackground();
  renderPreview();
}

// UI управление
function showControls() {
  const noMsg = document.getElementById('no-studio-message');
  const controls = document.getElementById('controls-content');
  if (noMsg) noMsg.style.display = 'none';
  if (controls) controls.style.display = 'block';
}

function hideControls() {
  const noMsg = document.getElementById('no-studio-message');
  const controls = document.getElementById('controls-content');
  if (noMsg) noMsg.style.display = 'block';
  if (controls) controls.style.display = 'none';
}

// Управление overlay-загрузкой: создаёт/удаляет элемент .loading-overlay, не затирает содержимое в glyphsMode
function setLoading(flag, message = 'Загрузка') {
  const activeContent = document.querySelector('.viewport.active .viewport-content');
  if (!activeContent) return;

  if (flag) {
    activeContent.classList.add('loading');
    let overlay = activeContent.querySelector('.loading-overlay');
    if (!overlay) {
      overlay = document.createElement('div');
      overlay.className = 'loading-overlay';
      overlay.innerHTML = `<div class="loading-spinner"></div><p>${message}</p>`;
      // добавляем в конец — чтобы не удалять существующий контент при glyphsMode
      activeContent.appendChild(overlay);
    } else {
      const p = overlay.querySelector('p');
      if (p) p.textContent = message;
    }
  } else {
    // удаляем overlay и флаг загрузки, но не трогаем содержимое в glyphsMode
    activeContent.classList.remove('loading');
    const overlay = activeContent.querySelector('.loading-overlay');
    if (overlay) overlay.remove();

    const state = getActiveViewportState();

  }
}

// Фон превью
function updatePreviewBackground() {
  const state = getActiveViewportState();
  const activeViewport = document.querySelector('.viewport.active .viewport-content');
  if (!activeViewport) return;

  activeViewport.classList.remove('solid-bg', 'grid-bg-10', 'grid-bg-50', 'grid-bg-100', 'texture-bg');

  switch (state.background) {
    case 'grid-10': activeViewport.classList.add('grid-bg-10'); break;
    case 'grid-50': activeViewport.classList.add('grid-bg-50'); break;
    case 'grid-100': activeViewport.classList.add('grid-bg-100'); break;
    case 'texture': activeViewport.classList.add('texture-bg'); break;
    default: activeViewport.classList.add('solid-bg');
  }
}

// Загрузка студий
async function loadStudios() {
  try {
    const res = await fetch('/api/studios');
    if (!res.ok) throw new Error('Failed to load studios');
    return await res.json();
  } catch (e) {
    console.error('Error loading studios:', e);
    return [];
  }
}

// Экспорт для catalog.js
window.loadStudios = loadStudios;

// Загрузка шрифтов студии
// helper: получить отображаемое имя семьи (из parent.name если есть, иначе из family.name)
function familyDisplayName(family) {
    if (family && family.parent && family.parent.name) return family.parent.name;
    if (family && family.name) return family.name;
    return 'Unknown family';
}


async function loadStudioFonts(studioId) {
    const optionsContainer = document.getElementById('font-select-options');
    if (!optionsContainer) return Promise.resolve();
    // очищаем старые опции
    optionsContainer.innerHTML = '';

    // удаляет/скрывает блок начертаний семьи (если был)
    function clearFamilyVariants() {
        const fv = document.getElementById('family-variants-wrapper');
        if (fv) fv.remove();
        // отходим от выделения у family-опций
        document.querySelectorAll('.select-option.select-family').forEach(o => o.classList.remove('selected'));
    }

    try {
        const studioDetailRes = await fetch(`/api/studio/${encodeURIComponent(studioId)}`);
        if (!studioDetailRes.ok) throw new Error('Failed to load studio details');
        const studioDetail = await studioDetailRes.json();

        if (!Array.isArray(studioDetail.fonts) || studioDetail.fonts.length === 0) {
            optionsContainer.innerHTML = '<div class="no-selection">Нет шрифтов</div>';
            return;
        }

        // helper to create option element without triggering selection
        const addFontOption = (font, sId, isChild = false) => {
            const option = document.createElement('div');
            option.className = `select-option${isChild ? ' select-family' : ''}`;
            // keep old data-value attr for compatibility
            option.dataset.value = `${sId}/${font.id}`;
            option.dataset.studioId = sId;
            option.dataset.fontId = font.id;
            option.dataset.cleanName = font.cleanName || '';
            option.title = font.name || '';

            const img = document.createElement('img');
            img.className = 'font-preview';
            img.src = `/api/font-preview/${encodeURIComponent(sId)}/${encodeURIComponent(font.id)}`;
            img.alt = font.name || '';
            img.onerror = function() { this.src = ''; };

            const description = document.createElement('div');
            description.className = 'font-description';
            description.textContent = font.description || '';

            const label = document.createElement('div');
            label.className = 'font-name';
            label.textContent = font.name || option.dataset.cleanName || '';

            option.appendChild(img);
            option.appendChild(label);
            option.appendChild(description);

            // click handler sets selection and triggers font loading
            option.addEventListener('click', (ev) => {
                ev.preventDefault();
                const s = option.dataset.studioId;
                const f = option.dataset.fontId;
                const fname = option.dataset.cleanName || option.title || '';

                if (fontSelect) fontSelect.value = `${s}/${f}`;

                const selectedPreviewImg = document.getElementById('selected-font-preview');
                if (selectedPreviewImg) {
                    selectedPreviewImg.src = `/api/font-preview/${encodeURIComponent(s)}/${encodeURIComponent(f)}`;
                    selectedPreviewImg.alt = fname || '';
                }

                optionsContainer.querySelectorAll('.select-option').forEach(o => o.classList.remove('selected'));
                option.classList.add('selected');

                // dispatch event for other listeners
                document.dispatchEvent(new CustomEvent('fontSelected', {
                    detail: { studioId: s, fontId: f, studioName: studioDetail.name, fontName: fname }
                }));

                // load font explicitly (guarded inside function)
                if (typeof loadAndApplyFontFace === 'function') {
                    loadAndApplyFontFace(s, f).catch(err => console.error('loadAndApplyFontFace failed:', err));
                } else if (typeof loadFontMetadata === 'function') {
                    loadFontMetadata(`${s}/${f}`);
                }
            });

            optionsContainer.appendChild(option);
            return option;
        };

        // iterate fonts and expand families without auto-clicking
        for (const font of studioDetail.fonts) {
            if (font.type === 'family' && Array.isArray(font.fonts)) {
                const familyHeader = document.createElement('div');
                familyHeader.className = 'font-family-header';
                familyHeader.innerHTML = `<h4>${font.name}</h4><div class="font-family-description">${font.description || ''}</div>`;
                optionsContainer.appendChild(familyHeader);
                for (const subFont of font.fonts) {
                    addFontOption(subFont, studioId, true);
                }
            } else {
                addFontOption(font, studioId, false);
            }
        }

    } catch (e) {
        console.error('[loadStudioFonts] failed:', e);
        optionsContainer.innerHTML = '<div class="no-selection">Ошибка загрузки</div>';
    }
}
// Загрузка метаданных шрифта
async function loadFontMetadata(fontId) {
  const retryCount = metadataRetries.get(fontId) || 0;
  if (retryCount > 3) {
    console.error('Max retries exceeded for font', fontId);
    return;
  }
  if (!fontId) return; // проверяем до установки флага
  if (isLoadFontMetadataRunning) return;
  isLoadFontMetadataRunning = true;

  try {
    // при выборе шрифта обычно выходим из glyphs mode — оставляем это поведение
    exitGlyphsMode();
    const state = getActiveViewportState();
    state.font = fontId;

    const parts = String(fontId).split('/');
    const studioId = parts[0];
    const fontIdOnly = parts.slice(1).join('/');
    if (!studioId || !fontIdOnly) {
      console.error('Invalid font ID format:', fontId);
      return;
    }

    if (metadataCache.has(fontId)) {
      const data = metadataCache.get(fontId);
      createSliders(data.axes || []);
      createTypographyControls(data.typographyFeatures || []);
      await loadAndApplyFontFace(studioId, fontIdOnly);
      metadataRetries.delete(fontId);
      return;
    }

    // Используем setLoading — overlay управляется централизованно
    setLoading(true, 'Загрузка метаданных и шрифта');
    const res = await fetch(`/api/font/${encodeURIComponent(studioId)}/${encodeURIComponent(fontIdOnly)}/metadata`);

    if (!res.ok) throw new Error('metadata fetch failed: ' + res.status);

    const data = await res.json();
    metadataCache.set(fontId, data);
    createSliders(data.axes || []);
    createTypographyControls(data.typographyFeatures || []);
    await loadAndApplyFontFace(studioId, fontIdOnly);

    const previewImg = document.querySelector(`.select-option[data-value="${fontId}"] img`);
    if (previewImg) {
      const sel = document.getElementById('selected-font-preview');
      if (sel) sel.src = previewImg.src;
    }
    metadataRetries.delete(fontId);
  } catch (e) {
    const newRetry = (metadataRetries.get(fontId) || 0) + 1;
    metadataRetries.set(fontId, newRetry);
    const backoff = Math.min(5, newRetry) * 500; // экспоненциальный backoff, не слишком большой
    setTimeout(() => loadFontMetadata(fontId), backoff);
    console.error('loadFontMetadata error', e);
    if (slidersContainer) slidersContainer.innerHTML = '<p class="error">Ошибка загрузки</p>';
    if (typographyContainer) typographyContainer.innerHTML = '';
  } finally {
    isLoadFontMetadataRunning = false;
    setLoading(false);
  }
}

// Управление типографикой
function createTypographyControls(features) {
  if (!typographyContainer) return;
  typographyContainer.innerHTML = '';

  if (!Array.isArray(features) || features.length === 0) {
    typographyContainer.style.display = 'none';
    return;
  }

  typographyContainer.style.display = 'block';
  const header = document.createElement('h3');
  header.textContent = 'Стилистические альтернативы';
  typographyContainer.appendChild(header);

  const grid = document.createElement('div');
  grid.className = 'features-grid';
  const added = new Set();

  features.forEach(feature => {
    if (!feature || !feature.tag) return;
    if (added.has(feature.tag)) return;

    added.add(feature.tag);
    const btn = document.createElement('button');
    btn.className = 'feature-btn';
    btn.dataset.feature = feature.tag;
    btn.title = feature.name || feature.tag;

    btn.textContent = (feature.name && feature.name.length > 14) ? 
      (feature.tag.toUpperCase()) : 
      (feature.name || feature.tag);

    btn.addEventListener('click', () => {
      btn.classList.toggle('active');
      const state = getActiveViewportState();
      state.typography[feature.tag] = btn.classList.contains('active');
      renderPreview();
    });

    grid.appendChild(btn);
  });

  typographyContainer.appendChild(grid);
}


// Загрузка и применение шрифта
async function loadAndApplyFontFace(studioId, fontId) {
    try {
        // Получаем части шрифта
        const partsResponse = await fetch(`/api/font-parts/${encodeURIComponent(studioId)}/${encodeURIComponent(fontId)}`);
        if (!partsResponse.ok) {
            throw new Error('Failed to load font parts');
        }

        const partsData = await partsResponse.json();
        
        // Декодируем части из base64 и объединяем
        const combinedBuffer = new Uint8Array(partsData.total_size);
        let offset = 0;
        
        for (const part of partsData.parts) {
            const decodedPart = Uint8Array.from(atob(part), c => c.charCodeAt(0));
            combinedBuffer.set(decodedPart, offset);
            offset += decodedPart.length;
        }

        const familyName = `Font_${studioId}_${fontId}`.replace(/\//g, '_');
        const fontFace = new FontFace(familyName, combinedBuffer);
        
        document.fonts.add(fontFace);
        await fontFace.load();

        const state = getActiveViewportState();
        const activeContent = document.querySelector('.viewport.active .viewport-content');
        if (activeContent) {
            activeContent.style.fontFamily = `"${familyName}", sans-serif`;
        }
        
    } catch (error) {
        console.error('Font loading error:', error);
        const activeContent = document.querySelector('.viewport.active .viewport-content');
        if (activeContent) {
            activeContent.textContent = 'Ошибка загрузки шрифта: ' + error.message;
        }
    }
	combinedBuffer = null;
}

// Создание слайдеров
function createSliders(axes) {
  if (!slidersContainer) return;
  slidersContainer.innerHTML = '';

  const state = getActiveViewportState();
  state.axes = {};
  state.variations = {};

  if (!Array.isArray(axes) || !axes.length) {
    if (variationsContainer) variationsContainer.style.display = 'none';
    return;
  }

  if (variationsContainer) variationsContainer.style.display = 'block';

  axes.forEach(axis => {
    state.axes[axis.tag] = axis;
    state.variations[axis.tag] = axis.defaultValue || 0;

    const div = document.createElement('div');
    div.className = 'slider-container';
    const step = ((axis.max - axis.min) / 100) || 1;

    // Новый HTML для слайдера с подписями
    div.innerHTML = `
      <div class="slider-header">
        <span class="slider-label">${axis.name}</span>
        <span class="slider-value" id="value-${axis.tag}">${(axis.defaultValue||0).toFixed(1)}</span>
      </div>
      <div class="slider-wrapper">
        <span class="axis-min">${axis.min}</span>
        <input type="range" class="axis-slider" min="${axis.min}" max="${axis.max}" step="${step}" value="${axis.defaultValue||0}" data-axis="${axis.tag}">
        <span class="axis-max">${axis.max}</span>
      </div>
    `;

    slidersContainer.appendChild(div);
	scheduleRenderPreview();
  });

  slidersContainer.oninput = e => {
    if (!e.target.classList || !e.target.classList.contains('axis-slider')) return;

    const tag = e.target.dataset.axis;
    const val = parseFloat(e.target.value);
    const state = getActiveViewportState();
    state.variations[tag] = val;

    const el = document.getElementById(`value-${tag}`);
    if (el) el.textContent = val.toFixed(1);

    scheduleRenderPreview();
  };
}

// Управление рендерингом
function scheduleRenderPreview() {
  if (fontRendering) return;

  fontRendering = requestAnimationFrame(() => {
    renderPreview();
    fontRendering = null;
  });
}

function renderPreview() {
  const state = getActiveViewportState();
  if (!state || !state.font) return;

  const activeViewport = document.querySelector('.viewport.active .viewport-content');
  if (!activeViewport || !activeViewport.isConnected) return;

  activeViewport.style.fontSize = `${state.fontSize}px`;
  activeViewport.style.textAlign = state.textAlign || 'left';

  const variationSettings = Object.entries(state.variations || {})
    .map(([tag, value]) => `"${tag}" ${value}`)
    .join(', ');

  activeViewport.style.fontVariationSettings = variationSettings || 'normal';

  const activeFeatures = Object.entries(state.typography || {})
    .filter(([_, enabled]) => enabled)
    .map(([tag]) => `"${tag}"`)
    .join(', ');

  activeViewport.style.fontFeatureSettings = activeFeatures || 'normal';
  
  activeViewport.style.color = state.textColor || '';
  activeViewport.style.backgroundColor = state.backgroundColor || '';
  
}

// Функции преобразования цвета
function hexToRgb(hex) {
    hex = hex.replace('#', '');
    const r = parseInt(hex.substring(0, 2), 16);
    const g = parseInt(hex.substring(2, 4), 16);
    const b = parseInt(hex.substring(4, 6), 16);
    return `rgb(${r}, ${g}, ${b})`;
}

function rgbToCmyk(rgb) {
    const match = rgb.match(/rgb\((\d+),\s*(\d+),\s*(\d+)\)/);
    if (!match) return "cmyk(0, 0, 0, 100)";
    
    const r = parseInt(match[1]) / 255;
    const g = parseInt(match[2]) / 255;
    const b = parseInt(match[3]) / 255;
    
    const k = 1 - Math.max(r, g, b);
    const c = (1 - r - k) / (1 - k) || 0;
    const m = (1 - g - k) / (1 - k) || 0;
    const y = (1 - b - k) / (1 - k) || 0;
    
    return `cmyk(${Math.round(c * 100)}%, ${Math.round(m * 100)}%, ${Math.round(y * 100)}%, ${Math.round(k * 100)}%)`;
}

// Инициализация палитры цветов
function initColorPicker() {
    const canvas = document.getElementById('color-canvas');
    const ctx = canvas.getContext('2d');
    const cursor = document.getElementById('color-cursor');
    const hueSlider = document.getElementById('hue-slider');
    const currentColorEl = document.getElementById('current-color');
    const newColorEl = document.getElementById('new-color');
    
    // Отрисовка палитры цветов
    function drawColorPalette(hue) {
        const width = canvas.width;
        const height = canvas.height;
        
        // Очистка canvas
        ctx.clearRect(0, 0, width, height);
        
        // Создание градиента для насыщенности и яркости
        const saturationGradient = ctx.createLinearGradient(0, 0, width, 0);
        saturationGradient.addColorStop(0, 'hsl(' + hue + ', 0%, 50%)');
        saturationGradient.addColorStop(1, 'hsl(' + hue + ', 100%, 50%)');
        
        const lightnessGradient = ctx.createLinearGradient(0, 0, 0, height);
        lightnessGradient.addColorStop(0, 'rgba(255, 255, 255, 1)');
        lightnessGradient.addColorStop(0.5, 'rgba(255, 255, 255, 0)');
        lightnessGradient.addColorStop(0.5, 'rgba(0, 0, 0, 0)');
        lightnessGradient.addColorStop(1, 'rgba(0, 0, 0, 1)');
        
        // Заполнение canvas
        ctx.fillStyle = saturationGradient;
        ctx.fillRect(0, 0, width, height);
        
        ctx.fillStyle = lightnessGradient;
        ctx.fillRect(0, 0, width, height);
    }
    
    // Обновление позиции курсора
    function updateCursorPosition(x, y) {
        const rect = canvas.getBoundingClientRect();
        const posX = Math.max(0, Math.min(x - rect.left, canvas.width));
        const posY = Math.max(0, Math.min(y - rect.top, canvas.height));
        
        selectedSaturation = Math.round((posX / canvas.width) * 100);
        selectedLightness = 100 - Math.round((posY / canvas.height) * 100);
        
        cursor.style.left = posX + 'px';
        cursor.style.top = posY + 'px';
        
        updateSelectedColor();
    }
    
    // Обновление выбранного цвета
	function updateSelectedColor() {
		selectedColor = hslToHex(selectedHue, selectedSaturation, selectedLightness);
		updateColorValues(selectedColor);
		updateSelectedColorPreview();
	}
    
    // Обработчики событий для canvas
    canvas.addEventListener('mousedown', (e) => {
        updateCursorPosition(e.clientX, e.clientY);
        
        const mouseMoveHandler = (e) => {
            updateCursorPosition(e.clientX, e.clientY);
        };
        
        const mouseUpHandler = () => {
            document.removeEventListener('mousemove', mouseMoveHandler);
            document.removeEventListener('mouseup', mouseUpHandler);
        };
        
        document.addEventListener('mousemove', mouseMoveHandler);
        document.addEventListener('mouseup', mouseUpHandler);
    });
    
    // Обработчик для ползунка оттенка
    hueSlider.addEventListener('input', (e) => {
        selectedHue = parseInt(e.target.value);
        drawColorPalette(selectedHue);
        updateSelectedColor();
    });

	function updateCursorFromHsl() {
		const canvas = document.getElementById('color-canvas');
		const cursor = document.getElementById('color-cursor');
		
		if (!canvas || !cursor) return;
		
		const x = (selectedSaturation / 100) * canvas.width;
		const y = ((100 - selectedLightness) / 100) * canvas.height;
		
		cursor.style.left = x + 'px';
		cursor.style.top = y + 'px';
	}

	
	// Обновление цвета из HEX
	function updateColorFromHex() {
		let hex = hexValue.value;
		if (!hex.startsWith('#')) {
			hex = '#' + hex;
		}
		
		if (/^#([0-9A-F]{6})$/i.test(hex)) {
			selectedColor = hex;
			const hsl = hexToHsl(hex);
			selectedHue = hsl.h;
			selectedSaturation = hsl.s;
			selectedLightness = hsl.l;
			
			hueSlider.value = selectedHue;
			drawColorPalette(selectedHue);
			updateCursorFromHsl(); // Обновляем позицию кружка
			updateColorValues(hex);
			updateSelectedColorPreview();
		}
	}

	// Обновление цвета из RGB
	function updateColorFromRgb() {
		const rgbMatch = rgbValue.value.match(/rgb\((\d+),\s*(\d+),\s*(\d+)\)/);
		if (rgbMatch) {
			const r = parseInt(rgbMatch[1]);
			const g = parseInt(rgbMatch[2]);
			const b = parseInt(rgbMatch[3]);
			const hex = `#${r.toString(16).padStart(2, '0')}${g.toString(16).padStart(2, '0')}${b.toString(16).padStart(2, '0')}`;
			
			selectedColor = hex;
			const hsl = hexToHsl(hex);
			selectedHue = hsl.h;
			selectedSaturation = hsl.s;
			selectedLightness = hsl.l;
			
			hueSlider.value = selectedHue;
			drawColorPalette(selectedHue);
			updateCursorFromHsl(); // Обновляем позицию кружка
			updateColorValues(hex);
			updateSelectedColorPreview();
		}
	}
	
    hexValue.addEventListener('input', updateColorFromHex);
    rgbValue.addEventListener('input', updateColorFromRgb);
    
    // Инициализация - используем текущие значения
    drawColorPalette(selectedHue);
    updateCursorFromHsl();
}

// Вспомогательные функции для преобразования цветов
function hslToHex(h, s, l) {
    l /= 100;
    const a = s * Math.min(l, 1 - l) / 100;
    const f = n => {
        const k = (n + h / 30) % 12;
        const color = l - a * Math.max(Math.min(k - 3, 9 - k, 1), -1);
        return Math.round(255 * color).toString(16).padStart(2, '0');
    };
    return `#${f(0)}${f(8)}${f(4)}`;
}

function hexToHsl(hex) {
    // Упрощенная реализация преобразования HEX в HSL
    // В реальном приложении нужно реализовать полное преобразование
    const result = /^#?([a-f\d]{2})([a-f\d]{2})([a-f\d]{2})$/i.exec(hex);
    
    if (!result) return { h: 0, s: 0, l: 0 };
    
    const r = parseInt(result[1], 16) / 255;
    const g = parseInt(result[2], 16) / 255;
    const b = parseInt(result[3], 16) / 255;

    const max = Math.max(r, g, b);
    const min = Math.min(r, g, b);
    let h, s, l = (max + min) / 2;

    if (max === min) {
        h = s = 0; // оттенок серого
    } else {
        const d = max - min;
        s = l > 0.5 ? d / (2 - max - min) : d / (max + min);
        
        switch (max) {
            case r: h = (g - b) / d + (g < b ? 6 : 0); break;
            case g: h = (b - r) / d + 2; break;
            case b: h = (r - g) / d + 4; break;
        }
        
        h /= 6;
    }

    return {
        h: Math.round(h * 360),
        s: Math.round(s * 100),
        l: Math.round(l * 100)
    };
}

function openColorPicker(target, currentColor) {
    currentColorTarget = target;
    
    // Устанавливаем текущий цвет по умолчанию
    const defaultColor = target === 'text' ? '#000000' : '#ffffff';
    selectedColor = currentColor || defaultColor;
    
    // Преобразуем текущий цвет в HSL для инициализации палитры
    const hsl = hexToHsl(selectedColor);
    selectedHue = hsl.h;
    selectedSaturation = hsl.s;
    selectedLightness = hsl.l;
    
    // Инициализируем палитру
    initColorPicker();
    
    // Устанавливаем текущий цвет в превью
    document.getElementById('current-color').style.backgroundColor = selectedColor;
    updateSelectedColorPreview();
    
    colorPickerModal.classList.remove('hidden');
}

function updateColorValues(color) {
    hexValue.value = color;
    rgbValue.value = hexToRgb(color);
}

function updateSelectedColorPreview() {
    const newColorEl = document.getElementById('new-color');
    if (newColorEl) {
        newColorEl.style.backgroundColor = selectedColor;
    }
}

// Обработчики событий
textColorPreview.addEventListener('click', () => {
    const state = getActiveViewportState();
    openColorPicker('text', state.textColor || '#000000');
});

bgColorPreview.addEventListener('click', () => {
    const state = getActiveViewportState();
    openColorPicker('bg', state.backgroundColor || '#ffffff');
});




// Обработчики событий для полей ввода цвета
hexValue.addEventListener('input', () => {
    let hex = hexValue.value;
    if (!hex.startsWith('#')) {
        hex = '#' + hex;
    }
    if (/^#([0-9A-F]{6})$/i.test(hex)) {
        colorInput.value = hex;
        updateColorValues(hex);
		updateSelectedColorPreview();
    }
});

rgbValue.addEventListener('input', () => {
    const rgbMatch = rgbValue.value.match(/rgb\((\d+),\s*(\d+),\s*(\d+)\)/);
    if (rgbMatch) {
        const r = parseInt(rgbMatch[1]);
        const g = parseInt(rgbMatch[2]);
        const b = parseInt(rgbMatch[3]);
        const hex = `#${r.toString(16).padStart(2, '0')}${g.toString(16).padStart(2, '0')}${b.toString(16).padStart(2, '0')}`;
        selectedColor = hex;
        updateColorValues(hex);
        updateSelectedColorPreview();
    }
});


applyColorBtn.addEventListener('click', () => {
    const color = selectedColor; // Используем selectedColor вместо colorInput.value
    const state = getActiveViewportState();
    
    if (currentColorTarget === 'text') {
        state.textColor = color;
        textColorPreview.style.backgroundColor = color;
    } else {
        state.backgroundColor = color;
        bgColorPreview.style.backgroundColor = color;
    }
    
    colorPickerModal.classList.add('hidden');
    renderPreview();
});

closeColorPicker.addEventListener('click', () => {
    colorPickerModal.classList.add('hidden');
});


// Режим глифов
function exitGlyphsMode() {
  const state = getActiveViewportState();
  if (state.glyphsMode) {
    state.glyphsMode = false;
	state.glyphsPage = 1;
  }  

  // Снимаем активность с кнопки "Набор знаков"
  document.querySelectorAll('.preset-btn').forEach(btn => {
    if (btn.dataset.preset === 'glyphs') btn.classList.remove('active');
  });

  const activeViewport = document.querySelector('.viewport.active .viewport-content');
  if (activeViewport) {
    // Полностью сбрасываем стили и содержимое
    activeViewport.contentEditable = true;
    activeViewport.classList.remove('glyphs-grid');
    activeViewport.style.fontFamily = '';
    activeViewport.style.fontSize = '';
    activeViewport.style.textAlign = '';
    activeViewport.style.display = 'flex';
    activeViewport.style.alignItems = 'flex-start';
    activeViewport.style.justifyContent = 'center';
    activeViewport.style.whiteSpace = 'pre-wrap';
    activeViewport.textContent = 'Съешь ещё этих мягких французских булочек, да выпей же чаю. 01: 23! 45? 67& 89$ Quick brown fox jumps over the lazy dog. AaGgHhKk ЁёЖжДдЙйКк';
  }

  // Скрываем навигацию по страницам
  const nav = document.getElementById('glyphs-navigation');
  if (nav) nav.classList.add('hidden');

  // Показываем кнопки выравнивания
  const alignBtns = document.querySelector('.align-buttons');
  if (alignBtns) alignBtns.classList.remove('hidden');

  // Восстанавливаем стандартный текст, если нужно
  if (state.font) {
    // Перезагружаем шрифт, чтобы восстановить нормальное отображение
    loadFontMetadata(state.font);
  }
}

// Сброс настроек (preview)
function resetPreview() {
  const state = getActiveViewportState();
  const activeViewport = document.querySelector('.viewport.active .viewport-content');

  if (activeViewport) {
    activeViewport.textContent = 'Съешь ещё этих мягких французских булочек, да выпей же чаю. 01: 23! 45? 67& 89$ Quick brown fox jumps over the lazy dog. AaGgHhKk ЁёЖжДдЙйКк';
    activeViewport.style.fontFamily = 'Inter, sans-serif';
  }

  exitGlyphsMode();
}

// Полный сброс настроек управления
function resetSettings() {
  const state = getActiveViewportState();
  exitGlyphsMode();
  
  // Сбрасываем состояние глифов
  state.glyphsMode = false;
  state.glyphsPage = 1;  

  const activeViewport = document.querySelector('.viewport.active .viewport-content');
  if (activeViewport) activeViewport.textContent = 'Съешь ещё этих мягких французских булочек, да выпей же чаю. 01: 23! 45? 67& 89$ Quick brown fox jumps over the lazy dog. AaGgHhKk ЁёЖжДдЙйКк';

  if (fontSizeSlider) {
    fontSizeSlider.value = 50;
    if (fontSizeValue) fontSizeValue.textContent = '50';
    state.fontSize = 50;
  }

  for (const tag in state.axes) {
    state.variations[tag] = state.axes[tag].defaultValue || 0;
    const slider = document.querySelector(`[data-axis="${tag}"]`);
    const valEl = document.getElementById(`value-${tag}`);

    if (slider) slider.value = state.axes[tag].defaultValue || 0;
    if (valEl) valEl.textContent = (state.axes[tag].defaultValue || 0).toFixed(1);
  }

  document.querySelectorAll('.feature-btn.active').forEach(btn => btn.classList.remove('active'));
  state.typography = {};
  state.textAlign = 'left';

  document.querySelectorAll('.align-btn').forEach(btn => {
    btn.classList.remove('active');
    if (btn.dataset.align === 'left') btn.classList.add('active');
  });

  if (bgSelect) {
    bgSelect.value = 'solid';
    state.background = 'solid';
    updatePreviewBackground();
  }

  document.querySelectorAll('.preset-btn.active').forEach(btn => btn.classList.remove('active'));
  if (studioBtnText) studioBtnText.textContent = "Каталог авторов";

  state.textColor = '';
  state.backgroundColor = '';

  // Обновляем только превью цветов, без форматов
  textColorPreview.style.backgroundColor = 'var(--text)';
  bgColorPreview.style.backgroundColor = 'var(--card)';

  renderPreview();
}

// Переключение темы
function toggleTheme() {
  document.body.classList.toggle('dark-theme');
  const isDark = document.body.classList.contains('dark-theme');
  localStorage.setItem('darkTheme', isDark);
}

// Обработчики событий
document.addEventListener('DOMContentLoaded', async () => {
  // Инициализируем безопасность
  
  const initialContentTemplate = document.getElementById('initial-content-template');
  const initialContent = initialContentTemplate ? initialContentTemplate.content.querySelector('.preview-content') : null;
  initViewports('single', initialContent);

  currentStudioElement = document.getElementById('current-studio');
  
  // Инициализируем ссылку на кнопку "Набор знаков"
  glyphsPresetBtn = document.querySelector('.preset-btn[data-preset="glyphs"]');

  const fontSelectLabel = document.getElementById('font-select-label');
  if (fontSelectLabel) {
    fontSelectLabel.addEventListener('click', function (e) {
      e.stopPropagation();
      const customSelect = document.querySelector('.custom-select');
      if (!customSelect) return;

      const isOpen = customSelect.classList.contains('open');
      document.querySelectorAll('.custom-select.open').forEach(el => { 
        if (el !== customSelect) el.classList.remove('open'); 
      });

      customSelect.classList.toggle('open', !isOpen);

      if (!isOpen) {
        const rect = this.getBoundingClientRect();
        const options = document.getElementById('font-select-options');
        if (options) {
          options.style.top = `${rect.bottom}px`;
          options.style.left = `${rect.left}px`;
          options.style.width = `${Math.min(window.innerWidth - 20, rect.width * 2)}px`;
          // Lazy populate options if empty
          try {
            const hasMeaningfulChild = Array.from(options.children).some(ch => !ch.classList.contains('no-selection') && !ch.classList.contains('font-family-header') && ch.classList.contains('select-option'));
            if (!hasMeaningfulChild) {
              // Try infer studio id from hidden input value "studio/font"
              let studioId = null;
              if (fontSelect && fontSelect.value && fontSelect.value.indexOf('/') !== -1) {
                studioId = fontSelect.value.split('/')[0];
              }
              if (!studioId && currentStudioElement && currentStudioElement.textContent && currentStudioElement.textContent.trim()) {
                studioId = currentStudioElement.textContent.trim();
              }
              if (studioId) {
                loadStudioFonts(studioId).catch(err => {
                  console.warn('Lazy loadStudioFonts failed', err);
                  options.innerHTML = '<div class="no-selection">Ошибка загрузки шрифтов</div>';
                });
              } else {
                options.innerHTML = '<div class="no-selection">Откройте каталог и выберите студию</div>';
              }
            }
          } catch (e) {
            console.warn('Lazy populate error', e);
          }

        }
      }
    });
  }

  // Закрытие кастомных селектов
  document.addEventListener('click', function (e) {
    const select = document.querySelector('.custom-select');
    if (select && !select.contains(e.target)) select.classList.remove('open');
  });

  if (fontSelect) {
    fontSelect.addEventListener('change', async () => {
      if (!fontSelect.value) return;
      await loadFontMetadata(fontSelect.value);
    });
  }

  if (fontSizeSlider) {
    fontSizeSlider.addEventListener('input', () => {
      const state = getActiveViewportState();
      state.fontSize = parseInt(fontSizeSlider.value, 10);
      if (fontSizeValue) fontSizeValue.textContent = String(fontSizeSlider.value);
      scheduleRenderPreview();
    });
  }

  if (resetSettingsBtn) resetSettingsBtn.addEventListener('click', resetSettings);
  if (bgSelect) bgSelect.addEventListener('change', () => {
    getActiveViewportState().background = bgSelect.value;
    updatePreviewBackground();
  });

  if (compareModeSelect) compareModeSelect.addEventListener('change', function () {
    const mode = this.value;
    exitGlyphsMode();
	const currentFont = fontSelect ? fontSelect.value : null;
	initViewports(mode, initialContent);
	if (currentFont) {
        setTimeout(() => {
            applyCurrentFontToAllViewports();
        }, 10);
    }    
	
    // Скрываем кнопку "Набор знаков" для всех режимов кроме single
    if (glyphsPresetBtn) {
      if (mode === 'single') {
        glyphsPresetBtn.classList.remove('hidden');
      } else {
        glyphsPresetBtn.classList.add('hidden');
      }
    }
    
    // При переключении в режим "single" восстанавливаем шрифт
    if (mode === 'single' && fontSelect && fontSelect.value) {
      // Сохраняем текущий активный вьюпорт
      const prevActiveIndex = activeViewportIndex;
      
      initViewports(mode, initialContent);
      
      // Восстанавливаем активный вьюпорт
      setActiveViewport(prevActiveIndex);
      
      // Загружаем текущий выбранный шрифт
      setTimeout(() => {
        if (fontSelect.value) {
          loadFontMetadata(fontSelect.value);
        }
      }, 10);
    } else {
      initViewports(mode, initialContent);
    }
  });

  if (themeToggle) themeToggle.addEventListener('click', toggleTheme);

  document.querySelectorAll('.preset-btn[data-preset]').forEach(btn =>
    btn.addEventListener('click', () => {
      // Выходим из режима глифов при выборе любого пресета, кроме "glyphs"
      if (btn.dataset.preset !== 'glyphs') {
        exitGlyphsMode();
      }
      
      if (btn.dataset.preset === 'glyphs') {
        applyGlyphsPreset();
        btn.classList.add('active');
      } else {
        applyTextPreset(btn.dataset.preset);
        document.querySelectorAll('.preset-btn').forEach(b => b.classList.remove('active'));
        btn.classList.add('active');
      }
    })
  );

  document.querySelectorAll('.align-btn').forEach(btn =>
    btn.addEventListener('click', function () {
      const align = this.dataset.align;
      const state = getActiveViewportState();
      state.textAlign = align;

      document.querySelectorAll('.align-btn').forEach(b => b.classList.remove('active'));
      this.classList.add('active');
      renderPreview();
    })
  );

  if (glyphsPrevBtn) glyphsPrevBtn.addEventListener('click', () => {
    const s = getActiveViewportState();
    if (s.glyphsPage > 1) loadGlyphsPage(s.glyphsPage - 1);
  });

  if (glyphsNextBtn) glyphsNextBtn.addEventListener('click', () => {
    const s = getActiveViewportState();
    if (s.glyphsPage < s.totalGlyphsPages) loadGlyphsPage(s.glyphsPage + 1);
  });

  // Загрузка темы
  const savedTheme = localStorage.getItem('darkTheme');
  if (savedTheme === 'true') document.body.classList.add('dark-theme');

  // Обработчик выбора студии
  document.addEventListener('studioSelected', function(e) {
      const { studioId, studioName } = e.detail;
      showControls();
      const state = getActiveViewportState();
      state.studio = studioId;
  
      if (studioBtnText) {
          studioBtnText.textContent = studioName;
      }
  
      loadStudioFonts(studioId).then(() => {
          const firstOption = document.querySelector('.select-option');
          if (firstOption) {
              firstOption.click();
          }
      });
      resetPreview();
  });
  updatePreviewBackground();

  document.addEventListener('fontSelected', function(e) {
      const { studioId, fontId, studioName, fontName } = e.detail || {};

      // Обновляем текст кнопки с названием студии
      if (studioBtnText && studioName) {
          studioBtnText.textContent = studioName;
      }

      // Обновляем скрытый элемент с ID студии
      if (currentStudioElement && studioId) {
          currentStudioElement.textContent = studioId;
      }

      showControls();

      // Populate font options for studio but do not auto-click option
      loadStudioFonts(studioId).then(() => {
          const fontValue = `${studioId}/${fontId}`;

          if (fontSelect) {
              fontSelect.value = fontValue;
          }

          // mark option as selected if exists
          const option = document.querySelector(`.select-option[data-value="${fontValue}"], .select-option[data-studio-id="${studioId}"][data-font-id="${fontId}"]`);
          if (option) {
              // visually select it
              document.querySelectorAll('.select-option').forEach(o => o.classList.remove('selected'));
              option.classList.add('selected');
              // update header preview
              const selectedPreviewImg = document.getElementById('selected-font-preview');
              if (selectedPreviewImg) {
                  selectedPreviewImg.src = `/api/font-preview/${encodeURIComponent(studioId)}/${encodeURIComponent(fontId)}`;
                  selectedPreviewImg.alt = fontName || option.title || '';
              }
              // directly load the font (don't trigger click to avoid loops)
              if (typeof loadAndApplyFontFace === 'function') {
                  loadAndApplyFontFace(studioId, fontId).catch(err => console.error('loadAndApplyFontFace failed:', err));
              } else if (typeof loadFontMetadata === 'function') {
                  loadFontMetadata(fontValue);
              }
          } else {
              // option not found — fallback to loading by value
              if (typeof loadAndApplyFontFace === 'function') {
                  loadAndApplyFontFace(studioId, fontId).catch(err => console.error('loadAndApplyFontFace failed:', err));
              } else if (typeof loadFontMetadata === 'function') {
                  loadFontMetadata(fontValue);
              }
          }
      }).catch(err => {
          console.warn('Failed to load studio fonts for fontSelected handler', err);
          // fallback try to load font directly
          if (typeof loadAndApplyFontFace === 'function') {
              loadAndApplyFontFace(studioId, fontId).catch(e => console.error('loadAndApplyFontFace failed fallback:', e));
          } else if (typeof loadFontMetadata === 'function') {
              loadFontMetadata(`${studioId}/${fontId}`);
          }
      });
  });
  });

    initColorPicker();

function resetViewportStyles() {
  const activeViewport = document.querySelector('.viewport.active .viewport-content');
  if (!activeViewport) return;
  
  // Сбрасываем все стили, которые могли быть изменены в режиме глифов
  activeViewport.style.display = '';
  activeViewport.style.flexDirection = '';
  activeViewport.style.flexWrap = '';
  activeViewport.style.alignContent = '';
  activeViewport.style.justifyItems = '';
  activeViewport.style.gridTemplateColumns = '';
  activeViewport.style.gap = '';
  activeViewport.style.padding = '';
  activeViewport.style.boxSizing = '';
  
  // Удаляем все дочерние элементы (глифы)
  while (activeViewport.firstChild) {
    activeViewport.removeChild(activeViewport.firstChild);
  }
}

// Применение текстовых пресетов
function applyTextPreset(preset) {
  const state = getActiveViewportState();
  state.text = textPresets[preset] || '';
  const activeViewport = document.querySelector('.viewport.active .viewport-content');

  if (activeViewport) {
    // Полностью сбрасываем стили перед применением пресета
    resetViewportStyles();
    activeViewport.textContent = state.text;
  }
}

// Загрузка глифов — исправленная версия (inline fontFamily для каждой ячейки)
async function loadGlyphsPage(page) {
  const state = getActiveViewportState();
  if (!state || !state.font) return;

  const activeContent = document.querySelector('.viewport.active .viewport-content');
  if (!activeContent) return;

  // Снимаем glyphs-grid со всех превью — чтобы только активное окно было в этом режиме
  document.querySelectorAll('.viewport .viewport-content').forEach(c => {
    c.classList.remove('glyphs-grid');
    c.contentEditable = 'true';
  });

  // Подготовка активного окна
  activeContent.classList.remove('welcome-message');
  activeContent.innerHTML = '';
  activeContent.classList.add('glyphs-grid');
  activeContent.contentEditable = 'false';

  const parts = String(state.font).split('/');
  const studio = parts[0];
  const fontName = parts.slice(1).join('/');
  if (!studio || !fontName) return;

  try {
    setLoading(true, 'Загрузка списка глифов...');

    const res = await fetch(
      `/api/font/${encodeURIComponent(studio)}/${encodeURIComponent(fontName)}/glyphs?page=${page}&perPage=${GLYPHS_PER_PAGE}`
    );

    if (!res.ok) throw new Error('glyphs fetch failed: ' + res.status);
    const data = await res.json();

    const symbols = Array.isArray(data.symbols) ? data.symbols : [];
    if (symbols.length === 0) {
      activeContent.textContent = 'В шрифте не найдено символов';
      document.getElementById('glyphs-navigation')?.classList.add('hidden');
      return;
    }

    state.glyphsMode = true;
    state.glyphsPage = data.page || page || 1;
    state.totalGlyphsPages = data.totalPages || Math.max(1, Math.ceil((data.total || symbols.length) / GLYPHS_PER_PAGE));

    const familyName = `SecuredFont_${studio}_${fontName}`.replace(/\//g, '_');

    // Устанавливаем семейство шрифта для activeContent (на всякий случай),
    // и также задаём inline font-family для каждой ячейки, чтобы перебить CSS-фолбэки.
    activeContent.style.fontFamily = `"${familyName}", sans-serif`;

    // Добавляем символы
    symbols.forEach(sym => {
      const charEl = document.createElement('div');
      charEl.className = 'glyph';
      charEl.textContent = sym;
      charEl.style.fontFamily = `"${familyName}", sans-serif`;
      activeContent.appendChild(charEl);
    });

    // Дополняем заглушками до GLYPHS_PER_PAGE
    const missing = GLYPHS_PER_PAGE - symbols.length;
    for (let i = 0; i < missing; i++) {
      const ph = document.createElement('div');
      ph.className = 'glyph placeholder';
      ph.textContent = '';
      ph.style.fontFamily = `"${familyName}", sans-serif`;
      activeContent.appendChild(ph);
    }

    document.getElementById('glyphs-navigation')?.classList.remove('hidden');
    const pageInfo = document.getElementById('glyphs-page-info');
    if (pageInfo) pageInfo.textContent = `${state.glyphsPage} из ${state.totalGlyphsPages}`;

    renderPreview();
  } catch (err) {
    console.error('Ошибка загрузки глифов:', err);
    activeContent.textContent = 'Ошибка загрузки символов';
    document.getElementById('glyphs-navigation')?.classList.add('hidden');
  } finally {
    // обязательно убираем overlay, он не должен оставаться поверх сетки
    setLoading(false);
  }
}

// Применение пресета "Набор знаков" — надёжная версия
async function applyGlyphsPreset() {
  const state = getActiveViewportState();
  if (!state) return;

  // Найдём текущий шрифт
  let fontVal = state.font || (fontSelect ? fontSelect.value : '');

  if (!fontVal) {
    const firstOption = document.querySelector('.select-option');
    if (firstOption && firstOption.dataset && firstOption.dataset.value) {
      fontVal = firstOption.dataset.value;
      if (fontSelect) fontSelect.value = fontVal;
    }
  }

  if (!fontVal) {
    const customSelect = document.querySelector('.custom-select');
    if (customSelect) customSelect.classList.add('open');
    alert('Сначала выберите шрифт в панели (кликните на селект шрифтов).');
    return;
  }

  if (fontVal !== state.font) state.font = fontVal;

  try {
    // Загружаем метаданные и шрифт (loadFontMetadata выполнит loadAndApplyFontFace)
    await loadFontMetadata(fontVal);

    // Скрываем кнопки выравнивания в режиме глифов
    document.querySelector('.align-buttons')?.classList.add('hidden');

    // Помечаем пресет как активный визуально
    document.querySelectorAll('.preset-btn').forEach(b => b.classList.remove('active'));
    const glyphBtn = document.querySelector('.preset-btn[data-preset="glyphs"]');
    if (glyphBtn) glyphBtn.classList.add('active');

    // Загружаем первую страницу глифов
    state.glyphsPage = 1;
    await loadGlyphsPage(1);
  } catch (err) {
    console.error('applyGlyphsPreset error:', err);
    alert('Не удалось загрузить шрифт. Посмотрите консоль для деталей.');
  }
}