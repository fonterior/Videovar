const CATALOG_STORAGE_KEY = 'font_catalog_data';
const CATALOG_HASH_KEY = 'font_catalog_hash';
let catalogPanel = null;
let studioList = null;
let studioDetails = null;
let studioFontsContainer = null;
let studioSearchInput = null;
let closeCatalogBtn = null;
let fontsGridContainer = null;
window.fontSelect = null;
const catalogBtn = document.getElementById('catalog-btn');
const catalogInitialBtn = document.getElementById('catalog-initial-btn');
let isLogoVisible = true;
let catalogOpenAt = 0;
const CATALOG_OPEN_GUARD_MS = 300;
let currentStudios = [];
let currentStudioId = null;
let selectedStudioRowId = null;
let searchDebounceTimer = null;
let clickGuard = false;
let currentSelectedFontId = null;

// Функция для загрузки и кэширования catalog
async function loadCatalog() {
    try {
        // Проверяем актуальность локальной версии
        const catalogInfo = await fetch('/api/catalog-info').then(r => r.json());
        const localHash = localStorage.getItem(CATALOG_HASH_KEY);
        
        // Если у нас есть актуальная версия, используем ее
        if (localHash === catalogInfo.hash) {
            const localData = localStorage.getItem(CATALOG_STORAGE_KEY);
            if (localData) {
                return JSON.parse(localData);
            }
        }
        
        // Загружаем новую версию
        const response = await fetch('/api/catalog.gz');
        const compressedData = await response.arrayBuffer();
        
        // Декомпрессия gzip
        const decompressedData = pako.inflate(new Uint8Array(compressedData), { to: 'string' });
        const catalogData = JSON.parse(decompressedData);
        
        // Сохраняем в localStorage
        localStorage.setItem(CATALOG_STORAGE_KEY, decompressedData);
        localStorage.setItem(CATALOG_HASH_KEY, catalogInfo.hash);
        
        return catalogData;
    } catch (error) {
        console.error('Ошибка загрузки каталога:', error);
        
        // Пытаемся использовать локальную версию как fallback
        const localData = localStorage.getItem(CATALOG_STORAGE_KEY);
        if (localData) {
            return JSON.parse(localData);
        }
        
        throw new Error('Не удалось загрузить каталог');
    }
}

async function getStudioFonts() {
    try {
        const catalog = await loadCatalog();
        return catalog.authors;
    } catch (error) {
        console.error('Ошибка получения списка студий:', error);
        return [];
    }
}

async function getStudioFont(studio_id, font_id) {
    try {
        const catalog = await loadCatalog();
        for (const author of catalog.authors) {
            if (author.id === studio_id) {
                for (const font of author.fonts) {
                    if (font.id === font_id) return font;
                    if (font.type === 'family' && font.fonts) {
                        for (const subFont of font.fonts) {
                            if (subFont.id === font_id) return subFont;
                        }
                    }
                }
            }
        }
        return null;
    } catch (error) {
        console.error('Ошибка поиска шрифта:', error);
        return null;
    }
}

async function getStudio(studio_id) {
    try {
        const catalog = await loadCatalog();
        return catalog.authors.find(author => author.id === studio_id) || null;
    } catch (error) {
        console.error('Ошибка поиска студии:', error);
        return null;
    }
}

function createFontItem(font, studio, isChild = false) {
    const fontItem = document.createElement('div');
    fontItem.className = `font-item ${isChild ? 'font-child' : ''}`;
    fontItem.dataset.studioId = studio.id;
    fontItem.dataset.fontId = font.id;
    fontItem.tabIndex = 0;

    const preview = document.createElement('img');
    preview.src = `/api/font-preview/${encodeURIComponent(studio.id)}/${encodeURIComponent(font.id)}`;
    preview.alt = font.name || '';
    preview.className = 'font-preview';

    const description = document.createElement('div');
    description.className = 'font-description';
    description.textContent = font.description || '';

    const keywords = document.createElement('div');
    keywords.className = 'font-keywords';
    keywords.textContent = Array.isArray(font.keywords) ? font.keywords.join(', ') : '';

    fontItem.appendChild(preview);
    fontItem.appendChild(description);
    fontItem.appendChild(keywords);

    // Удаляем существующие обработчики перед добавлением нового
    fontItem.replaceWith(fontItem.cloneNode(true));
    const newFontItem = fontItem.cloneNode(true);
    
	newFontItem.addEventListener('click', function(e) {
		e.preventDefault();
		const studioId = this.dataset.studioId;
		const fontId = this.dataset.fontId;
		currentSelectedFontId = fontId;

		// Прямой вызов вместо события
		if (window.mainApp && window.mainApp.handleFontSelection) {
			const nameToPass = (typeof studio !== 'undefined' && studio && studio.name) ? studio.name : studioId;
			window.mainApp.handleFontSelection(studioId, fontId, nameToPass);
		}

		// Обновляем селектор шрифтов после handleFontSelection
		setTimeout(() => {
			if (window.updateFontSelector) {
				window.updateFontSelector(studioId, fontId);
			}
			
			// Используем syncFontState вместо прямого изменения
			if (window.mainApp && window.mainApp.syncFontState) {
				window.mainApp.syncFontState(`${studioId}/${fontId}`);
			}
		}, 100);

		setTimeout(() => closeCatalog(), 300);
	});
    
    return newFontItem;
}

function clearCatalogFields() {
  if (studioSearchInput) studioSearchInput.value = "";
  if (studioList) studioList.innerHTML = "";
  if (studioDetails) studioDetails.innerHTML = `<div class="no-selection">Выберите студию или автора в списке. Или воспользуйтесь поиском по названию и имени.</div>`;
  if (fontsGridContainer) fontsGridContainer.innerHTML = `<div class="no-selection">Выберите студию или автора в списке. Или воспользуйтесь поиском по названию и имени.</div>`;
  currentStudioId = null;
  selectedStudioRowId = null;
}

function closeCatalog() {
  if (!catalogPanel) return;
  catalogPanel.classList.remove("active");
  catalogPanel.setAttribute("aria-hidden", "true");
  clearCatalogFields();
  if (!currentStudioId) {
    if (typeof window.showLogo === 'function') {
      window.showLogo();  // Прямой вызов
    }
  }
}


async function openCatalog() {
  if (!catalogPanel) return;

  if (typeof window.hideLogo === 'function') {
    window.hideLogo();  // Прямой вызов
  }

  catalogPanel.classList.add("active");
  catalogPanel.setAttribute("aria-hidden", "false");
  catalogOpenAt = Date.now();

  studioList.innerHTML = "<div class='no-selection'>Загрузка...</div>";
  studioDetails.innerHTML = `<div class="no-selection"> Выберите студию или автора в списке. Или воспользуйтесь поиском по названию и имени.</div>`;
  fontsGridContainer.innerHTML = `<div class="no-selection">Понравившиеся шрифты можно протестировать.</div>`;

  try {
    currentStudios = await getStudioFonts();

    studioList.innerHTML = "";
    if (!Array.isArray(currentStudios) || currentStudios.length === 0) {
      studioList.innerHTML = "<div class='no-selection'>Студии не найдены</div>";
      return;
    }

    studioList.removeEventListener("click", handleStudioClick);
    studioList.removeEventListener("keydown", handleStudioKeydown);

    for (const studio of currentStudios) {
      const row = document.createElement("div");
      row.className = "studio-row";
      row.tabIndex = 0;
      row.dataset.studioId = studio.id;
      row.textContent = studio.name;

      if (selectedStudioRowId && selectedStudioRowId === studio.id) {
        row.classList.add('active');
      }

      studioList.appendChild(row);
    }

    studioList.addEventListener("click", handleStudioClick);
    studioList.addEventListener("keydown", handleStudioKeydown);

    if (selectedStudioRowId) {
      const pre = studioList.querySelector(`.studio-row[data-studio-id="${selectedStudioRowId}"]`);
      if (pre) handleStudioSelection(selectedStudioRowId);
    } else {
      if (studioSearchInput) studioSearchInput.focus();
    }

  } catch (err) {
    console.error("[openCatalog] failed:", err);
    if (studioList) studioList.innerHTML = "<div class='no-selection'>Ошибка загрузки</div>";
  }
}

async function handleStudioSelection(studioId) {
  studioList.querySelectorAll(".studio-row").forEach(r => r.classList.remove("active"));
  const row = studioList.querySelector(`.studio-row[data-studio-id="${studioId}"]`);
  if (row) row.classList.add("active");

  currentStudioId = studioId;
  selectedStudioRowId = studioId;
  const studioData = await getStudio(studioId);
  hideLogo();

  if (!studioData) {
    studioDetails.innerHTML = `<div class="no-selection">Ошибка загрузки данных</div>`;
    if (fontsGridContainer) fontsGridContainer.innerHTML = `<div class="no-selection">Ошибка загрузки</div>`;
    return;
  }

  // Проверяем наличие шрифтов
  if (!studioData.fonts || studioData.fonts.length === 0) {
    studioDetails.innerHTML = `
      <h3>${studioData.name}</h3>
      <p>${studioData.description || ''}</p>
    `;
    if (fontsGridContainer) fontsGridContainer.innerHTML = `<div class="no-selection">Место для новых шрифтов.</div>`;
    return;
  }
  
  if (studioData && studioData.name) {
    // Обновляем текст кнопки на главной странице
    if (typeof setStudioButtonText === 'function') {
      setStudioButtonText(studioData.name);
    } else if (window.setStudioButtonText) {
      window.setStudioButtonText(studioData.name);
    }
	
    // Если есть параметр studio в URL, автоматически выбираем первый шрифт
    const urlParams = new URLSearchParams(window.location.search);
    if (urlParams.get('studio') === studioId) {
      const firstFont = studioData.fonts?.[0];
      if (firstFont) {
        let fontId = firstFont.id;
        // Если это семейство, берем первый шрифт из семейства
        if (firstFont.type === 'family' && firstFont.fonts && firstFont.fonts.length > 0) {
          fontId = firstFont.fonts[0].id;
        }
        
        // Используем syncFontState вместо прямого изменения
        if (window.mainApp && window.mainApp.syncFontState) {
          window.mainApp.syncFontState(`${studioId}/${fontId}`);
        }

        // Прямой вызов вместо события
        if (window.mainApp && window.mainApp.handleFontSelection) {
          window.mainApp.handleFontSelection(studioId, fontId, studioData.name);
        }
      }
    }	
  }  

  studioDetails.innerHTML = `
    <h3>${studioData.name}</h3>
    <p>${studioData.description || ''}</p>
    <div class="actions">
      <button id="share-btn">Поделиться</button>
    </div>
  `;

  const shareBtn = document.getElementById('share-btn');
  if (shareBtn) {
	shareBtn.addEventListener('click', () => {
		// Создаем URL с параметрами studio и font
		const url = new URL(window.location);
		url.searchParams.set('studio', studioId);
		
		// Добавляем font, если выбран конкретный шрифт
		if (currentSelectedFontId) {
			url.searchParams.set('font', currentSelectedFontId);
		}
		
		const urlString = url.toString();
		
		navigator.clipboard.writeText(urlString).then(() => {
			alert('Ссылка скопирована в буфер обмена: ' + urlString);

		}).catch(() => {
			alert('Не удалось скопировать ссылку');
		});
	});
  }

  if (fontsGridContainer) fontsGridContainer.innerHTML = '';
  const fontsGrid = document.createElement('div');
  fontsGrid.className = 'fonts-grid';
  if (fontsGridContainer) fontsGridContainer.appendChild(fontsGrid);

  for (const font of studioData.fonts || []) {
    if (font.type === 'family') {
      const familyContainer = document.createElement('div');
      familyContainer.className = 'font-family';
      
      const familyHeader = document.createElement('div');
      familyHeader.className = 'font-family-header';
      familyHeader.innerHTML = `
        <h4>${font.name}</h4>
        <div class="font-family-description">${font.description || ''}</div>
      `;
      
      const familyFonts = document.createElement('div');
      familyFonts.className = 'font-family-fonts';
      
      for (const subFont of font.fonts || []) {
        const fontItem = createFontItem(subFont, studioData, true);
        familyFonts.appendChild(fontItem);
      }
      
      familyContainer.appendChild(familyHeader);
      familyContainer.appendChild(familyFonts);
      fontsGrid.appendChild(familyContainer);
    } else {
      const fontItem = createFontItem(font, studioData);
      fontsGrid.appendChild(fontItem);
    }      
  }
}

async function handleStudioClick(e) {
  const row = e.target.closest('.studio-row');
  if (!row) return;

  if (clickGuard) return;
  clickGuard = true;
  setTimeout(() => clickGuard = false, 250);

  const studioId = row.dataset.studioId;
  handleStudioSelection(studioId);
}

function handleStudioKeydown(e) {
  const row = e.target.closest('.studio-row');
  if (!row) return;

  if (e.key === 'Enter' || e.key === ' ') {
    e.preventDefault();
    row.click();
  }
}

function handleStudioSearchDebounced() {
  if (searchDebounceTimer) clearTimeout(searchDebounceTimer);
  searchDebounceTimer = setTimeout(handleStudioSearch, 160);
}

function handleStudioSearch() {
  if (!studioSearchInput || !studioList) return;
  const q = studioSearchInput.value.trim().toLowerCase();
  const rows = studioList.querySelectorAll(".studio-row");

  if (q.length < 2) {
    rows.forEach(row => row.style.display = "block");
    return;
  }

  rows.forEach(row => {
    const sid = row.dataset.studioId;
    const studio = currentStudios.find(s => s.id === sid);
    let match = false;
    if (studio) {
      const hay = (studio.name + ' ' + (studio.description || '')).toLowerCase();
      match = hay.includes(q);
    }
    row.style.display = match ? "block" : "none";
  });
}

document.addEventListener("DOMContentLoaded", () => {
  catalogPanel = document.getElementById("catalog-panel");
  window.fontSelect = document.getElementById("font-select");
  studioList = document.createElement("div");
  studioList.className = "studio-list";

  studioDetails = document.createElement("div");
  studioDetails.className = "studio-details";
  studioDetails.innerHTML = `<div class="no-selection">Выберите студию или автора в списке. Или воспользуйтесь поиском по названию и имени.</div>`;

  studioFontsContainer = document.createElement("div");
  studioFontsContainer.className = "studio-fonts";

  const fontsHeader = document.createElement('div');
  fontsHeader.className = 'fonts-header';
  fontsHeader.innerHTML = `
    <h3>Шрифты</h3>
    <button class="try-btn" aria-label="Попробовать шрифты">Попробовать</button>
  `;

  fontsGridContainer = document.createElement('div');
  fontsGridContainer.id = 'fonts-grid-container';
  fontsGridContainer.innerHTML = `<div class="no-selection">Выберите студию или автора в списке. Или воспользуйтесь поиском по названию и имени.</div>`;

  studioFontsContainer.appendChild(fontsHeader);
  studioFontsContainer.appendChild(fontsGridContainer);

  const catalogContent = document.getElementById("catalog-content");
  if (catalogContent) {
    catalogContent.innerHTML = "";
    catalogContent.appendChild(studioList);
    catalogContent.appendChild(studioDetails);
    catalogContent.appendChild(studioFontsContainer);
  }

  studioSearchInput = document.getElementById("studio-search");
  if (studioSearchInput) studioSearchInput.addEventListener("input", handleStudioSearchDebounced);

  closeCatalogBtn = document.getElementById("close-catalog-btn");
  if (closeCatalogBtn) {
    closeCatalogBtn.addEventListener("click", e => {
      e.preventDefault();
      closeCatalog();
    });
  }

  const urlParams = new URLSearchParams(window.location.search);
  if (!urlParams.get('studio')) {
    showLogo();
  }

  if (catalogBtn) catalogBtn.addEventListener("click", e => { e.preventDefault(); openCatalog(); });
  if (catalogInitialBtn) catalogInitialBtn.addEventListener('click', openCatalog);

  document.addEventListener("click", e => {
    if (catalogOpenAt && (Date.now() - catalogOpenAt) < CATALOG_OPEN_GUARD_MS) return;
    if (catalogPanel && catalogPanel.classList.contains("active")) {
      if (!catalogPanel.contains(e.target) && !catalogBtn.contains(e.target) && !catalogInitialBtn.contains(e.target)) {
        closeCatalog();
      }
    }
  });

  const tryBtn = fontsHeader.querySelector('.try-btn');
  if (tryBtn) {
      tryBtn.addEventListener('click', () => {
          if (!selectedStudioRowId) return;
          const sid = selectedStudioRowId;
          const studio = currentStudios.find(s => s.id === sid);
          const studioName = studio ? studio.name : '';
          
          // Обновляем интерфейс
          if (studioBtnText) {
              studioBtnText.textContent = studioName;
          }

          if (typeof setStudioButtonText === 'function') {
              setStudioButtonText(studioName);
          } else if (window.setStudioButtonText) {
              window.setStudioButtonText(studioName);
          }
		  
          if (currentStudioElement) {
              currentStudioElement.textContent = sid;
          }
          showControls();
          
          // Загружаем шрифты студии
          loadStudioFonts(sid).then(() => {
              // Выбираем первый шрифт в списке
              const firstOption = document.querySelector('.select-option');
              if (firstOption && firstOption.dataset.studioId && firstOption.dataset.fontId) {
                  const studioId = firstOption.dataset.studioId;
                  const fontId = firstOption.dataset.fontId;
                  const fontValue = `${studioId}/${fontId}`;
  
                  if (window.fontSelect) {
                      window.fontSelect.value = fontValue;
                      const event = new Event('change', { bubbles: true });
                      window.fontSelect.dispatchEvent(event);
                  }
  
                  if (typeof loadFontMetadata === 'function') {
                      loadFontMetadata(fontValue);
                  }
              }
          });
          
          setTimeout(() => closeCatalog(), 10);
      });
  }
});

// Экспортируем функции для использования в других модулях
window.CatalogManager = {
  loadCatalog,
  getStudioFonts,
  getStudioFont,
  getStudio,
  openCatalog,
  closeCatalog,
  syncFontState: function(fontValue) {
      if (window.mainApp && window.mainApp.syncFontState) {
          window.mainApp.syncFontState(fontValue);
      }
  }  
};