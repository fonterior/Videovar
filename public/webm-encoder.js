// webm-encoder.js - Легковесный кодировщик WebM
class WebMEncoder {
    constructor(options = {}) {
        this.width = options.width || 800;
        this.height = options.height || 600;
        this.fps = options.fps || 30;
        this.bitrate = options.bitrate || 1000000;
        this.duration = options.duration || 5;
        
        this.encoder = null;
        this.chunks = [];
        this.frameNumber = 0;
    }

    async init() {
        if (!window.VideoEncoder) {
            throw new Error('WebCodecs API не поддерживается в вашем браузере');
        }

        const config = {
            codec: 'vp09.00.10.08',
            width: this.width,
            height: this.height,
            bitrate: this.bitrate,
            framerate: this.fps,
        };

        const supported = await VideoEncoder.isConfigSupported(config);
        if (!supported) {
            throw new Error('Кодек VP9 не поддерживается');
        }

        this.encoder = new VideoEncoder({
            output: (chunk, metadata) => this.handleChunk(chunk, metadata),
            error: (e) => console.error('Ошибка кодирования:', e)
        });

        this.encoder.configure(config);
    }

    handleChunk(chunk, metadata) {
        // Конвертируем EncodedVideoChunk в ArrayBuffer
        const buffer = new ArrayBuffer(chunk.byteLength);
        chunk.copyTo(buffer);
        this.chunks.push({
            type: chunk.type,
            timestamp: chunk.timestamp,
            duration: chunk.duration,
            buffer: buffer
        });
    }

    async encodeFrame(canvas) {
        const frame = new VideoFrame(canvas, {
            timestamp: (this.frameNumber * 1000000) / this.fps
        });
        this.encoder.encode(frame);
        frame.close();
        this.frameNumber++;
    }

    async finish() {
        await this.encoder.flush();
        
        // Создаем WebM файл вручную
        const webMBlob = this.createWebMBlob();
        return webMBlob;
    }

    createWebMBlob() {
        // Простой muxer для WebM
        const ebmlHeader = this.createEBMLHeader();
        const segment = this.createSegment();
        
        const blobParts = [ebmlHeader, segment];
        return new Blob(blobParts, { type: 'video/webm' });
    }

    createEBMLHeader() {
        // EBML header
        const ebml = [
            0x1A, 0x45, 0xDF, 0xA3, // EBML ID
            0x84, // Size
            0x42, 0x86, 0x81, 0x01, // EBMLVersion
            0x42, 0xF7, 0x81, 0x01, // EBMLReadVersion
            0x42, 0xF2, 0x81, 0x04, // EBMLMaxIDLength
            0x42, 0xF3, 0x81, 0x08, // EBMLMaxSizeLength
            0x42, 0x82, 0x84, 0x77, 0x65, 0x62, 0x6D, // DocType (webm)
            0x42, 0x87, 0x81, 0x04, // DocTypeVersion
            0x42, 0x85, 0x81, 0x02  // DocTypeReadVersion
        ];
        return new Uint8Array(ebml);
    }

    createSegment() {
        // Создаем сегмент с видео данными
        const segment = [];
        
        // Segment ID
        segment.push(0x18, 0x53, 0x80, 0x67);
        
        // TODO: Добавить кластеры с видео данными из this.chunks
        // Это упрощенная реализация - в реальности нужно правильно
        // упаковывать все кластеры и добавлять временные метки
        
        return new Uint8Array(segment);
    }

    async cancel() {
        if (this.encoder) {
            await this.encoder.close();
        }
        this.chunks = [];
        this.frameNumber = 0;
    }
}