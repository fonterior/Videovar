
// kern.js — tiny wrapper around opentype.js that exposes a small, cached API
// for retrieving kerning values (font units) between glyphs or characters.

(function(global){
  // KernFont: wrapper around an opentype.Font instance
  function KernFont(font){
    this.font = font;
    this._cache = new Map(); // cache keyed by "left,right"
  }

  // Load from an ArrayBuffer containing a font file (TTF/OTF/WOFF).
  KernFont.loadFromArrayBuffer = function(arrayBuffer){
    if (!global.opentype) throw new Error('opentype.js must be loaded first (opentype global)');
    var font = global.opentype.parse(arrayBuffer);
    return new KernFont(font);
  };

  // Helper: normalize argument into a glyph object accepted by opentype.js
  KernFont.prototype._glyphFrom = function(arg){
    if (!arg) return null;
    if (typeof arg === 'object' && (arg.index !== undefined)) return arg;
    if (typeof arg === 'number') {
      if (this.font.glyphs && Array.isArray(this.font.glyphs.glyphs) && this.font.glyphs.glyphs[arg]) {
        return this.font.glyphs.glyphs[arg];
      }
      if (this.font.glyphs && typeof this.font.glyphs.get === 'function') return this.font.glyphs.get(arg);
      return null;
    }
    if (typeof arg === 'string') return this.font.charToGlyph(arg);
    return null;
  };

  // Get kerning value in font units between left and right (accepts glyph obj, index or single-character string)
  KernFont.prototype.getKerningValue = function(left, right){
    var leftKey = (typeof left === 'string' ? left : (left && left.index !== undefined ? left.index : left));
    var rightKey = (typeof right === 'string' ? right : (right && right.index !== undefined ? right.index : right));
    var key = leftKey + ',' + rightKey;
    if (this._cache.has(key)) return this._cache.get(key);

    var leftGlyph = this._glyphFrom(left);
    var rightGlyph = this._glyphFrom(right);
    var val = 0;

    if (this.font.getKerningValue) {
      try { val = this.font.getKerningValue(leftGlyph, rightGlyph) || 0; } catch(e){ val = 0; }
    } else if (this.font.kerningPairs) {
      var li = leftGlyph && leftGlyph.index !== undefined ? leftGlyph.index : 0;
      var ri = rightGlyph && rightGlyph.index !== undefined ? rightGlyph.index : 0;
      val = this.font.kerningPairs[li + ',' + ri] || 0;
    } else {
      val = 0;
    }

    this._cache.set(key, val);
    return val;
  };

  // Convenience: build kerning map for all adjacent pairs in a string (returns Map with keys 'i,i+1' indices)
  KernFont.prototype.buildKerningForString = function(text){
    var out = new Map();
    for (var i = 0; i < text.length - 1; i++){
      var a = text[i], b = text[i+1];
      var gA = this._glyphFrom(a), gB = this._glyphFrom(b);
      if (!gA || !gB) continue;
      var v = this.getKerningValue(gA, gB);
      out.set(i + ',' + (i+1), v);
    }
    return out;
  };

  global.KernLib = global.KernLib || {};
  global.KernLib.KernFont = KernFont;

})(this);
