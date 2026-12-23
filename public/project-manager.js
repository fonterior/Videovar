class ProjectManager {
    constructor() {
        this.dbName = 'VideoVarProjects';
        this.dbVersion = 4;
        this.storeName = 'projects';
        this.db = null;
        this.getAppState = null;
        this.setAppState = null;
        this.autoSaveInterval = null;
        this.autoSaveDelay = 3000;
        this.defaultFontCache = null;
        this.initialized = false; // Добавляем флаг инициализации
    }

    // Инициализация IndexedDB
    async init() {
        return new Promise((resolve, reject) => {
            const request = indexedDB.open(this.dbName, this.dbVersion);
            
            request.onerror = () => {
                console.error('IndexedDB error:', request.error);
                reject(request.error);
            };
            
            request.onsuccess = () => {
                this.db = request.result;
                this.initialized = true;
                console.log('IndexedDB initialized');
                resolve();
            };
            
            request.onupgradeneeded = (event) => {
                const db = event.target.result;
                
                if (db.objectStoreNames.contains(this.storeName)) {
                    db.deleteObjectStore(this.storeName);
                }
                
                const store = db.createObjectStore(this.storeName, { keyPath: 'name' });
                store.createIndex('timestamp', 'timestamp', { unique: false });
            };
        });
    }

    // Загрузка шрифта Onest по умолчанию
    async loadDefaultFont() {
        if (this.defaultFontCache) {
            return this.defaultFontCache;
        }

        try {
            const response = await fetch('public/fonts/Onest-VariableFont_wght.ttf');
            if (!response.ok) throw new Error('Не удалось загрузить шрифт Onest');
            
            const buffer = await response.arrayBuffer();
            let fkFont = null;
            
            if (window.fontkit) {
                fkFont = window.fontkit.create(buffer);
            }
            
            this.defaultFontCache = { buffer, fkFont };
            return this.defaultFontCache;
        } catch (error) {
            console.error('Error loading default font:', error);
            return { buffer: null, fkFont: null };
        }
    }

    // Создание уникального имени шрифта для слоя
    generateUniqueFontName(layerId) {
        return `VideoVarFont_${layerId}_${Date.now()}`;
    }


    async unloadDefaultFont(layerId) {
      const fontName = this.generateUniqueFontName(layerId);
      // Очистка кэша Onest
      this.defaultFontCache = null;
      // Очистка fkFont и fontBuffer в слое
      const state = this.getAppState();
      const layer = state.layers.find(l => l.id === layerId);
      if (layer) {
        layer.fkFont = null;
        layer.fontBuffer = null;
        layer.isDefaultFont = false;
        this.setAppState(state);
      }
      // Ждём готовности шрифтов
      await document.fonts.ready;
    }

    // Регистрация шрифта в системе
    async registerFont(fontBuffer, fontName) {
        return new Promise((resolve) => {
            try {
                const blob = new Blob([fontBuffer], { type: 'font/ttf' });
                const url = URL.createObjectURL(blob);
                const fontFace = new FontFace(fontName, `url(${url})`);
                
                fontFace.load().then((loadedFace) => {
                    document.fonts.add(loadedFace);
                    URL.revokeObjectURL(url);
                    resolve(true);
                }).catch(error => {
                    console.error('Error loading font face:', error);
                    URL.revokeObjectURL(url);
                    resolve(false);
                });
            } catch (error) {
                console.error('Error registering font:', error);
                resolve(false);
            }
        });
    }

    // Установка функций доступа к состоянию
    setStateAccessors(getState, setState) {
        this.getAppState = getState;
        this.setAppState = setState;
    }

    // Сохранение проекта
    async saveProject(projectName = 'AutoSave') {
        if (!this.db || !this.getAppState) {
            console.error('DB or state accessors not initialized');
            return false;
        }
    
        try {
            const state = this.getAppState();
            const project = {
                name: projectName,
                timestamp: new Date().toISOString(),
                data: this.serializeState(state)
            };
    
            const transaction = this.db.transaction([this.storeName], 'readwrite');
            const store = transaction.objectStore(this.storeName);
            const putRequest = store.put(project);
    
            return new Promise((resolve) => {
                putRequest.onsuccess = () => {
                    console.log('Project saved:', projectName);
                    resolve(true);
                };
                
                putRequest.onerror = () => {
                    console.error('Save project error:', putRequest.error);
                    resolve(false);
                };
            });
        } catch (error) {
            console.error('Error saving project:', error);
            return false;
        }
    }

    // Загрузка проекта
    async loadProject(projectName = 'AutoSave') {
        if (!this.db) {
            console.error('DB not initialized');
            return null;
        }
    
        try {
            const transaction = this.db.transaction([this.storeName], 'readonly');
            const store = transaction.objectStore(this.storeName);
            const request = store.get(projectName);
    
            return new Promise((resolve) => {
                request.onsuccess = () => {
                    const project = request.result;
                    if (project) {
                        console.log('Project loaded:', projectName);
                        resolve(project);
                    } else {
                        console.log('Project not found:', projectName);
                        resolve(null);
                    }
                };
                
                request.onerror = () => {
                    console.error('Load project error:', request.error);
                    resolve(null);
                };
            });
        } catch (error) {
            console.error('Error loading project:', error);
            return null;
        }
    }

    // Сериализация состояния
    serializeState(state) {
        const serialized = {
            layers: state.layers.map(layer => ({
                id: layer.id,
                name: layer.name,
                text: layer.text,
                align: layer.align,
                position: layer.position,
                visible: layer.visible,
                fontSizeCurvePoints: layer.fontSizeCurvePoints,
                colorCurvePoints: layer.colorCurvePoints,
                horizontalOffsetCurvePoints: layer.horizontalOffsetCurvePoints,
                verticalOffsetCurvePoints: layer.verticalOffsetCurvePoints,
                alphaCurvePoints: layer.alphaCurvePoints,
                axes: layer.axes,
                axisCurves: layer.axisCurves,
                fontData: layer.fontBuffer ? this.arrayBufferToBase64(layer.fontBuffer) : null,
                fontName: layer.fontName || null,
            })),
            activeLayerIndex: state.activeLayerIndex,
            recordingWidth: state.recordingWidth,
            recordingHeight: state.recordingHeight,
            fps: state.fps,
            duration: state.duration,
            bgColor: state.bgColor,
            bgImage: state.bgImage ? this.imageToDataURL(state.bgImage) : null
        };

        return serialized;
    }

    // Десериализация состояния
    async deserializeState(serialized) {
        const state = {
            layers: [],
            activeLayerIndex: serialized.activeLayerIndex || 0,
            recordingWidth: serialized.recordingWidth || 800,
            recordingHeight: serialized.recordingHeight || 600,
            fps: serialized.fps || 30,
            duration: serialized.duration || 5,
            bgColor: serialized.bgColor || '#ffffff',
            bgImage: null
        };
    
        // Восстанавливаем слои
        for (const layerData of serialized.layers) {
            const layer = await this.createLayerFromData(layerData);
            state.layers.push(layer);
        }
    
        // Восстанавливаем фоновое изображение
        if (serialized.bgImage) {
            try {
                const img = new Image();
                img.onload = () => {
                    state.bgImage = img;
                };
                img.src = serialized.bgImage;
            } catch (error) {
                console.error('Error restoring background image:', error);
            }
        }
    
        return state;
    }

    // Создание слоя из данных
    async createLayerFromData(layerData) {
        const layerId = layerData.id || Date.now();
        const fontName = this.generateUniqueFontName(layerId);
        
        let fontBuffer = null;
        let fkFont = null;
        let isDefaultFont = false;

        // Восстанавливаем шрифт если есть данные
        if (layerData.fontData) {
            try {
                fontBuffer = this.base64ToArrayBuffer(layerData.fontData);
                if (window.fontkit) {
                    fkFont = window.fontkit.create(fontBuffer);
                }
                // Регистрируем пользовательский шрифт
                await this.registerFont(fontBuffer, fontName);
            } catch (error) {
                console.error('Error restoring custom font:', error);
                // В случае ошибки используем шрифт по умолчанию
                isDefaultFont = true;
            }
        } else {
            // Используем шрифт по умолчанию
            isDefaultFont = true;
        }

        // Если нужен шрифт по умолчанию
        if (isDefaultFont) {
            const defaultFont = await this.loadDefaultFont();
            fontBuffer = defaultFont.buffer;
            fkFont = defaultFont.fkFont;
            // Регистрируем шрифт по умолчанию под уникальным именем
            await this.registerFont(fontBuffer, fontName);
        }

        return {
            id: layerId,
            name: layerData.name || `Слой`,
            text: layerData.text || 'Наберите свой текст.',
            align: layerData.align || 'center',
            position: layerData.position || { x: 400, y: 300 },
            visible: layerData.visible !== undefined ? layerData.visible : true,
            fontSizeCurvePoints: layerData.fontSizeCurvePoints || [{t: 0, v: 50}, {t: 1, v: 50}],
            colorCurvePoints: layerData.colorCurvePoints || [{t: 0, color: '#000000'}, {t: 1, color: '#000000'}],
            horizontalOffsetCurvePoints: layerData.horizontalOffsetCurvePoints || [{t: 0, v: 0}, {t: 1, v: 0}],
            verticalOffsetCurvePoints: layerData.verticalOffsetCurvePoints || [{t: 0, v: 0}, {t: 1, v: 0}],
            alphaCurvePoints: layerData.alphaCurvePoints || [{t: 0, v: 1}, {t: 1, v: 1}],
            axes: layerData.axes || [],
            axisCurves: layerData.axisCurves || {},
            fontBuffer: fontBuffer,
            fkFont: fkFont,
            fontName: fontName,
            isDefaultFont: isDefaultFont
        };
    }

    // Создание нового слоя
    async createNewLayer() {
        const layerId = Date.now();
        const fontName = this.generateUniqueFontName(layerId);
        
        // Загружаем шрифт по умолчанию
        const defaultFont = await this.loadDefaultFont();
        
        // Регистрируем шрифт по умолчанию под уникальным именем
        await this.registerFont(defaultFont.buffer, fontName);

        return {
            id: layerId,
            name: `Слой`,
            text: 'Наберите свой текст.',
            align: 'center',
            position: { x: 400, y: 300 },
            visible: true,
            fontSizeCurvePoints: [{t: 0, v: 50}, {t: 1, v: 50}],
            colorCurvePoints: [{t: 0, color: '#000000'}, {t: 1, color: '#000000'}],
            horizontalOffsetCurvePoints: [{t: 0, v: 0}, {t: 1, v: 0}],
            verticalOffsetCurvePoints: [{t: 0, v: 0}, {t: 1, v: 0}],
            alphaCurvePoints: [{t: 0, v: 1}, {t: 1, v: 1}],
            axes: [],
            axisCurves: {},
            fontBuffer: defaultFont.buffer,
            fkFont: defaultFont.fkFont,
            fontName: fontName,
            isDefaultFont: true
        };
    }

    // Удаление проекта из IndexedDB
    async deleteProject(projectName) {
        if (!this.db) {
            console.error('DB not initialized');
            return false;
        }
    
        try {
            const transaction = this.db.transaction([this.storeName], 'readwrite');
            const store = transaction.objectStore(this.storeName);
            const deleteRequest = store.delete(projectName);
    
            return new Promise((resolve) => {
                deleteRequest.onsuccess = () => {
                    console.log('Project deleted:', projectName);
                    resolve(true);
                };
                
                deleteRequest.onerror = () => {
                    console.error('Delete project error:', deleteRequest.error);
                    resolve(false);
                };
            });
        } catch (error) {
            console.error('Error deleting project:', error);
            return false;
        }
    }

    // Получение списка всех проектов
    async getProjectList() {
        if (!this.db) {
            console.error('DB not initialized');
            return [];
        }

        try {
            const transaction = this.db.transaction([this.storeName], 'readonly');
            const store = transaction.objectStore(this.storeName);
            const request = store.getAll();

            return new Promise((resolve) => {
                request.onsuccess = () => {
                    const projects = request.result.map(proj => ({
                        name: proj.name,
                        timestamp: proj.timestamp
                    })).sort((a, b) => new Date(b.timestamp) - new Date(a.timestamp));
                    
                    resolve(projects);
                };
                
                request.onerror = () => {
                    console.error('Get project list error:', request.error);
                    resolve([]);
                };
            });
        } catch (error) {
            console.error('Error getting project list:', error);
            return [];
        }
    }

    // Экспорт проекта в файл
    async exportProject() {
        if (!this.getAppState) {
            console.error('State accessors not initialized');
            return false;
        }

        try {
            const state = this.getAppState();
            const projectData = this.serializeState(state);
            
            const projectName = prompt('Введите название проекта:', `VideoVar_Project_${new Date().toISOString().slice(0, 10)}`);
            if (!projectName) return false;
            
            const project = {
                version: '1.0',
                timestamp: new Date().toISOString(),
                name: projectName,
                data: projectData
            };

            const blob = new Blob([JSON.stringify(project, null, 2)], { 
                type: 'application/json' 
            });
            
            const url = URL.createObjectURL(blob);
            const a = document.createElement('a');
            a.href = url;
            a.download = `${projectName}.json`;
            document.body.appendChild(a);
            a.click();
            document.body.removeChild(a);
            URL.revokeObjectURL(url);
            
            console.log('Project exported');
            return true;
        } catch (error) {
            console.error('Error exporting project:', error);
            return false;
        }
    }

    // Импорт проекта из файла
    async importProject(file) {
        return new Promise((resolve) => {
            const reader = new FileReader();
            
            reader.onload = async (e) => {
                try {
                    const project = JSON.parse(e.target.result);
                    
                    if (!project.data || !project.version) {
                        alert('Неверный формат файла проекта');
                        resolve(false);
                        return;
                    }
    
                    if (project.version !== '1.0') {
                        alert(`Версия проекта (${project.version}) не поддерживается`);
                        resolve(false);
                        return;
                    }
    
                    const state = await this.deserializeState(project.data);
                    
                    if (this.setAppState) {
                        this.setAppState(state);
                        console.log('Project imported successfully');
                        
                        // ДОБАВЬТЕ ЭТУ СТРОКУ - вызов processFontAxes
                        if (typeof processFontAxes === 'function') {
                            processFontAxes();
                        }
                        
                        resolve(true);
                    } else {
                        resolve(false);
                    }
                } catch (error) {
                    console.error('Error importing project:', error);
                    alert('Ошибка загрузки проекта: ' + error.message);
                    resolve(false);
                }
            };
            
            reader.onerror = () => {
                console.error('File reading error:', reader.error);
                resolve(false);
            };
            
            reader.readAsText(file);
        });
    }

    // Автосохранение
    autoSave() {
        if (!this.initialized) {
            console.warn('ProjectManager not initialized, skipping auto-save');
            return;
        }
        
        if (this.autoSaveInterval) {
            clearTimeout(this.autoSaveInterval);
        }
        
        this.autoSaveInterval = setTimeout(() => {
            this.saveProject('AutoSave').catch(error => {
                console.error('Auto-save failed:', error);
            });
        }, this.autoSaveDelay);
    }

    // Загрузка автосохраненного проекта
    async loadAutoSave() {
        const project = await this.loadProject('AutoSave');
        if (project && this.setAppState) {
            const state = await this.deserializeState(project.data);
            this.setAppState(state);
            
            if (typeof processFontAxes === 'function') {
                processFontAxes();
            }
            
            return true;
        }
        return false;
    }

    // Создание нового проекта
    async newProject() {
        if (!this.initialized) { 
            console.error('ProjectManager not initialized yet');
            return;
        }

        if (confirm('Создать новый проект? Несохраненные изменения будут потеряны.')) {
            const defaultLayer = await this.createNewLayer(); // Исправлено: createNewLayer вместо createDefaultLayer
            const initialState = {
                layers: [defaultLayer],
                activeLayerIndex: 0,
                recordingWidth: 800,
                recordingHeight: 600,
                fps: 30,
                duration: 5,
                bgColor: '#ffffff',
                bgImage: null
            };
            
            if (this.setAppState) {
                this.setAppState(initialState);
            }
            await this.deleteProject('AutoSave');
            console.log('New project created');
            
			// Ждем полной загрузки шрифтов и инициализации UI
            await document.fonts.ready;
            
            // Дополнительная задержка для полной прогрузки элементов интерфейса
            setTimeout(() => {
                console.log('Reloading page for complete UI initialization');
                location.reload();
            }, 400); // 500ms задержка для завершения всех операций

        }
    }

    // Утилиты для работы с данными
    arrayBufferToBase64(buffer) {
        let binary = '';
        const bytes = new Uint8Array(buffer);
        for (let i = 0; i < bytes.byteLength; i++) {
            binary += String.fromCharCode(bytes[i]);
        }
        return btoa(binary);
    }

    base64ToArrayBuffer(base64) {
        const binary = atob(base64);
        const bytes = new Uint8Array(binary.length);
        for (let i = 0; i < binary.length; i++) {
            bytes[i] = binary.charCodeAt(i);
        }
        return bytes.buffer;
    }

    imageToDataURL(img) {
        try {
            const canvas = document.createElement('canvas');
            canvas.width = img.width;
            canvas.height = img.height;
            const ctx = canvas.getContext('2d');
            ctx.drawImage(img, 0, 0);
            return canvas.toDataURL();
        } catch (error) {
            console.error('Error converting image to DataURL:', error);
            return null;
        }
    }
}
// Создаем глобальный экземпляр
const projectManager = new ProjectManager();