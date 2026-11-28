/* Pastelería 2.0 · idiomas (es, en, zh, fr) y unidades (métrico / anglosajón).
   Traduce el texto visible sin tocar el código de cada página: guarda el texto original de
   cada nodo, busca su traducción en /i18n/<idioma>.json y convierte las unidades al mostrarlo.
   Se elige en la barra superior del catálogo (o en el vestíbulo VR) y se recuerda en este
   navegador; todas las pestañas e iframes se actualizan solos. */
(function () {
  'use strict';
  if (window.bobI18n) return;
  var LANGS = { es: 'Español', en: 'English', zh: '中文', fr: 'Français', ko: '한국어', ja: '日本語' };
  var UNITS = { metric: 'Métrico (g, °C)', imperial: 'Anglosajón (oz, °F)' };
  var store = {
    get: function (k, d) { try { return localStorage.getItem(k) || d; } catch (e) { return d; } },
    set: function (k, v) { try { localStorage.setItem(k, v); } catch (e) { /* sin almacenamiento: sólo esta página */ } }
  };
  var qs = (function () { try { return new URLSearchParams(location.search); } catch (e) { return null; } })();
  var lang = (qs && qs.get('lang')) || store.get('bobmoulds.lang', 'es');
  var units = (qs && qs.get('unidades')) || store.get('bobmoulds.units', 'metric');
  if (!LANGS[lang]) lang = 'es';
  if (!UNITS[units]) units = 'metric';

  var exact = Object.create(null), lower = Object.create(null), templates = [], loaded = { es: true };
  var cache = new Map(), listeners = [];
  var NUM = /\d+(?:[.,]\d+)?/g;
  var LETTER = /[A-Za-zÀ-ÿĀ-ɏ]/;

  function norm(s) { return String(s).replace(/\s+/g, ' ').trim(); }
  function skeleton(s) { var nums = [], i = 0; var k = s.replace(NUM, function (m) { nums.push(m); return '{' + (i++) + '}'; }); return [k, nums]; }
  function esc(s) { return s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'); }

  function setDict(d) {
    exact = Object.create(null); lower = Object.create(null); templates = [];
    Object.keys(d || {}).forEach(function (k) {
      var v = d[k]; if (typeof v !== 'string' || !v) return;
      exact[k] = v;
      var lk = k.toLowerCase(); if (!(lk in lower) && v !== k) lower[lk] = v;
      if (k.indexOf('{x}') >= 0 || k.indexOf('{y}') >= 0) {
        // {x} repetidos: cada aparición es un hueco distinto, en el mismo orden en la traducción
        var nk = 0, nv = 0;
        var key = k.replace(/\{(x|y)\}/g, function (_, n) { return '{' + n + (nk++) + '}'; });
        var out = v.replace(/\{(x|y)\}/g, function (_, n) { return '{' + n + (nv++) + '}'; });
        var slots = [];
        var src = '^' + esc(key).replace(/\\\{((?:x|y)\d+|\d+)\\\}/g, function (_, name) { slots.push(name); return /^\d/.test(name) ? '(\\d+(?:[.,]\\d+)?)' : '(.+?)'; }) + '$';
        try { templates.push({ re: new RegExp(src), slots: slots, out: out }); } catch (e) { /* plantilla no válida */ }
      }
    });
    templates.sort(function (a, b) { return b.re.source.length - a.re.source.length; });
    cache.clear();
  }

  function fill(out, values) { return out.replace(/\{((?:x|y)\d*|\d+)\}/g, function (m, name) { return name in values ? values[name] : m; }); }

  // Traducción (sin unidades). depth limita la recursión de plantillas y troceado.
  function tr(s, depth) {
    depth = depth || 0;
    var key = norm(s);
    if (!key || lang === 'es' || !LETTER.test(key) && !/[一-鿿]/.test(key)) return key;
    if (key in exact) return exact[key];
    var up = key === key.toUpperCase() && key !== key.toLowerCase();
    if (up && key.toLowerCase() in lower) return lower[key.toLowerCase()].toUpperCase();
    if (!up && key.toLowerCase() in lower) {
      var lv = lower[key.toLowerCase()];
      return /^[a-záéíóúñ]/.test(key) && lang !== 'zh' && lang !== 'ko' && lang !== 'ja' ? lv.charAt(0).toLowerCase() + lv.slice(1) : lv.charAt(0).toUpperCase() + lv.slice(1);
    }
    var sk = skeleton(key);
    if (sk[1].length) {
      var hit = exact[sk[0]] || (up ? (lower[sk[0].toLowerCase()] || '').toUpperCase() : lower[sk[0].toLowerCase()]);
      if (hit) { var vals = {}; sk[1].forEach(function (n, i) { vals[i] = n; }); return fill(hit, vals); }
    }
    if (depth > 3) return key;
    for (var t = 0; t < templates.length; t++) {
      var m = templates[t].re.exec(key);
      if (m) {
        var values = {};
        templates[t].slots.forEach(function (name, i) { values[name] = /^\d/.test(name) ? m[i + 1] : tr(m[i + 1], depth + 1); });
        return fill(templates[t].out, values);
      }
    }
    // Prefijos y finales que no son texto (★, 01, ✗, «…», puntuación)
    var pm = /^([^A-Za-zÀ-ÿ¿¡]*)(.*?)([\s.:;,!?…)»"]*)$/.exec(key);
    if (pm && (pm[1] || pm[3]) && pm[2] && pm[2] !== key) {
      var core = tr(pm[2], depth + 1);
      if (core !== pm[2]) return pm[1] + core + pm[3];
    }
    // Trocear por separadores y traducir cada parte
    var seps = [' · ', ' — ', ' – ', ': ', '. ', ' / ', '; ', ' | ', ', '];
    for (var i = 0; i < seps.length; i++) {
      if (key.indexOf(seps[i]) < 0) continue;
      var parts = key.split(seps[i]), changed = false;
      var outParts = parts.map(function (p) { var r = tr(p, depth + 1); if (r !== norm(p)) changed = true; return r; });
      if (changed) return outParts.join((lang === 'zh' || lang === 'ja') && seps[i] === ', ' ? (lang === 'ja' ? '、' : '，') : seps[i]);
    }
    return key;
  }

  // ---- unidades ---------------------------------------------------------------------
  var DEC = function () { return lang === 'en' || lang === 'zh' || lang === 'ko' || lang === 'ja' ? '.' : ','; };
  function fmt(x, digits) {
    var s = (Math.round(x * Math.pow(10, digits)) / Math.pow(10, digits)).toFixed(digits);
    if (s.indexOf('.') >= 0) s = s.replace(/0+$/, '').replace(/\.$/, '');
    if (s === '-0') s = '0';
    return s.replace('.', DEC());
  }
  function num(s) { return parseFloat(String(s).replace(/\s/g, '').replace(',', '.').replace('−', '-')); }
  function weight(g, forceOz) {
    var oz = g / 28.3495;
    if (!forceOz && oz >= 16) return [fmt(oz / 16, 2), 'lb'];
    return [fmt(oz, oz < 1 ? 2 : oz < 10 ? 2 : 1), 'oz'];
  }
  var UNIT_RE = /(±|−|-(?=\d))?(\d+(?:[.,]\d+)?)(?:\s?([–—-]|a|to|à|至|×|x)\s?([−-]?\d+(?:[.,]\d+)?))?\s?(kg|g|mg|ml|cl|dl|l|mm|cm|°C|ºC|° C)(?![A-Za-zÀ-ÿ])/g;
  function convertOne(sign, a, b, unit, joiner) {
    var delta = /±/.test(sign);
    var neg = /[−-]/.test(sign) && !delta;
    var va = num(a) * (neg ? -1 : 1), vb = b == null ? null : num(b);
    var u = unit.replace(/\s/g, '').replace('º', '°');
    var conv, outUnit, digits = 1;
    if (u === '°C') { outUnit = '°F'; digits = 0; conv = function (c) { return delta ? c * 1.8 : c * 1.8 + 32; }; }
    else if (u === 'kg' || u === 'g' || u === 'mg') {
      var f = u === 'kg' ? 1000 : u === 'mg' ? 0.001 : 1;
      var grams = (vb != null ? vb : va) * f;
      var w = weight(grams);
      outUnit = w[1];
      conv = function (x) { var oz = x * f / 28.3495; return outUnit === 'lb' ? oz / 16 : oz; };
      digits = outUnit === 'lb' ? 2 : (grams / 28.3495 < 10 ? 2 : 1);
    } else if (u === 'ml' || u === 'cl' || u === 'dl' || u === 'l') {
      var mf = { ml: 1, cl: 10, dl: 100, l: 1000 }[u];
      var ml = (vb != null ? vb : va) * mf;
      outUnit = ml >= 946 ? 'qt' : 'fl oz';
      conv = function (x) { return outUnit === 'qt' ? x * mf / 946.353 : x * mf / 29.5735; };
      digits = ml / 29.5735 < 10 ? 2 : 1;
    } else if (u === 'mm' || u === 'cm') {
      var lf = u === 'cm' ? 10 : 1; outUnit = 'in';
      conv = function (x) { return x * lf / 25.4; }; digits = 2;
    } else return null;
    var out = (delta ? '±' : '') + fmt(conv(va), digits);
    if (vb != null) out += (joiner === 'a' || joiner === 'to' || joiner === 'à' || joiner === '至' || joiner === '×' || joiner === 'x' ? ' ' + joiner + ' ' : '–') + fmt(conv(vb), digits);
    return out + ' ' + outUnit;
  }
  function convert(s) {
    if (units !== 'imperial') return s;
    return s.replace(UNIT_RE, function (m, sign, a, joiner, b, unit) {
      var r = convertOne(sign || '', a, b, unit, joiner);
      return r == null ? m : r;
    });
  }
  function decimals(s) { return DEC() === '.' ? s.replace(/(\d),(\d{1,2})(?!\d)/g, '$1.$2') : s; }

  function render(s) {
    var k = lang + '|' + units + '|' + s;
    var hit = cache.get(k); if (hit !== undefined) return hit;
    var m = /^(\s*)([\s\S]*?)(\s*)$/.exec(String(s));
    var out = m[2] ? m[1] + convert(decimals(tr(m[2]))) + m[3] : String(s);
    if (cache.size > 20000) cache.clear();
    cache.set(k, out);
    return out;
  }

  // ---- DOM ---------------------------------------------------------------------------
  var orig = new WeakMap(), applied = new WeakMap(), attrOrig = new WeakMap(), attrApplied = new WeakMap();
  var ATTRS = ['placeholder', 'title', 'aria-label', 'alt'];
  var SKIP = { SCRIPT: 1, STYLE: 1, TEXTAREA: 1, CODE: 1, PRE: 1, NOSCRIPT: 1, svg: 0 };
  var UNIT_ONLY = /^(\s*)(kg|g|mg|ml|cl|l|mm|cm|°C|ºC)(?![A-Za-zÀ-ÿ])/;

  function skipped(node) {
    for (var p = node.parentNode; p && p.nodeType === 1; p = p.parentNode) {
      if (SKIP[p.nodeName] || p.isContentEditable || (p.hasAttribute && p.hasAttribute('data-i18n-skip'))) return true;
    }
    return false;
  }
  // «<span>90</span> g»: el número y la unidad van en nodos distintos.
  function unitAfter(node) {
    var el = node.parentNode; if (!el || el.nodeType !== 1) return null;
    if (el.childNodes.length !== 1) return null;
    var next = el.nextSibling;
    if (!next || next.nodeType !== 3) return null;
    var nv = orig.has(next) && applied.get(next) === next.nodeValue ? orig.get(next) : next.nodeValue;
    var m = UNIT_ONLY.exec(nv); return m ? m[2] : null;
  }
  function unitBefore(node) {
    var prev = node.previousSibling;
    if (!prev || prev.nodeType !== 1 || prev.childNodes.length !== 1 || prev.firstChild.nodeType !== 3) return false;
    var pv = orig.has(prev.firstChild) && applied.get(prev.firstChild) === prev.firstChild.nodeValue ? orig.get(prev.firstChild) : prev.firstChild.nodeValue;
    return /^\s*[−-]?\d+(?:[.,]\d+)?\s*$/.test(pv);
  }
  function textFor(node, o) {
    if (units === 'imperial') {
      if (/^\s*[−-]?\d+(?:[.,]\d+)?\s*$/.test(o)) {
        var u = unitAfter(node);
        if (u) {
          var r = convertOne('', o.trim(), null, u, null);
          if (r) { var val = r.split(' ')[0]; if (/^(kg|g|mg)$/.test(u)) { var g = num(o) * (u === 'kg' ? 1000 : u === 'mg' ? 0.001 : 1); val = fmt(g / 28.3495, g / 28.3495 < 10 ? 2 : 1); } return o.replace(/\S+/, val); }
        }
      }
      var m = UNIT_ONLY.exec(o);
      if (m && unitBefore(node)) {
        var map = { kg: 'oz', g: 'oz', mg: 'oz', ml: 'fl oz', cl: 'fl oz', l: 'fl oz', mm: 'in', cm: 'in', '°C': '°F', 'ºC': '°F' };
        var whole = render(o), lead = UNIT_ONLY.exec(whole);
        return lead ? lead[1] + map[m[2]] + whole.slice(lead[0].length) : m[1] + map[m[2]] + render(o.slice(m[0].length));
      }
    }
    return render(o);
  }
  function doText(node) {
    if (skipped(node)) return;
    var cur = node.nodeValue;
    var o = orig.get(node);
    if (o === undefined || applied.get(node) !== cur) { o = cur; orig.set(node, o); }
    if (!o || !/\S/.test(o)) return;
    var out = (lang === 'es' && units === 'metric') ? o : textFor(node, o);
    if (out !== cur) node.nodeValue = out;
    applied.set(node, out);
  }
  function doAttrs(el) {
    if (el.nodeType !== 1 || el.hasAttribute('data-i18n-skip')) return;
    var o = attrOrig.get(el), a = attrApplied.get(el);
    if (!o) { o = {}; a = {}; attrOrig.set(el, o); attrApplied.set(el, a); }
    for (var i = 0; i < ATTRS.length; i++) {
      var name = ATTRS[i]; if (!el.hasAttribute(name)) continue;
      var cur = el.getAttribute(name);
      if (!(name in o) || a[name] !== cur) o[name] = cur;
      var out = (lang === 'es' && units === 'metric') ? o[name] : render(o[name]);
      if (out !== cur) el.setAttribute(name, out);
      a[name] = out;
    }
    if ((el.nodeName === 'INPUT') && /^(button|submit|reset)$/i.test(el.type) && el.value) {
      if (!('value' in o) || a.value !== el.value) o.value = el.value;
      var v = (lang === 'es' && units === 'metric') ? o.value : render(o.value);
      if (v !== el.value) el.value = v; a.value = v;
    }
  }
  function walk(root) {
    if (!root) return;
    if (root.nodeType === 3) { doText(root); return; }
    if (root.nodeType !== 1 && root.nodeType !== 9 && root.nodeType !== 11) return;
    if (root.nodeType === 1) { if (SKIP[root.nodeName]) return; doAttrs(root); }
    var w = document.createTreeWalker(root, NodeFilter.SHOW_TEXT | NodeFilter.SHOW_ELEMENT, {
      acceptNode: function (n) { return n.nodeType === 1 && SKIP[n.nodeName] ? NodeFilter.FILTER_REJECT : NodeFilter.FILTER_ACCEPT; }
    });
    var n; while ((n = w.nextNode())) { if (n.nodeType === 3) doText(n); else doAttrs(n); }
  }
  var titleOrig = null;
  function apply() {
    if (!document.body) return;
    observer && observer.disconnect();
    walk(document.body);
    if (titleOrig == null) titleOrig = document.title;
    document.title = (lang === 'es' && units === 'metric') ? titleOrig : render(titleOrig);
    document.documentElement.setAttribute('lang', lang === 'zh' ? 'zh-Hans' : lang);
    observe();
  }
  var observer = null, pending = [], scheduled = false;
  function flush() {
    scheduled = false; var batch = pending; pending = [];
    observer.disconnect();
    batch.forEach(function (n) { if (n.isConnected !== false) walk(n); });
    observe();
  }
  function observe() {
    if (!window.MutationObserver || !document.body) return;
    if (!observer) observer = new MutationObserver(function (list) {
      list.forEach(function (m) {
        if (m.type === 'childList') m.addedNodes.forEach(function (n) { pending.push(n); });
        else if (m.type === 'characterData') pending.push(m.target);
        else if (m.type === 'attributes') pending.push(m.target);
        // Si cambia el número de una celda, la unidad de al lado también se recalcula
        if (m.type === 'characterData' && m.target.parentNode && m.target.parentNode.nextSibling) pending.push(m.target.parentNode.nextSibling);
      });
      if (!scheduled) { scheduled = true; (window.requestAnimationFrame || setTimeout)(flush); }
    });
    observer.observe(document.body, { subtree: true, childList: true, characterData: true, attributes: true, attributeFilter: ATTRS });
  }

  function load(l) {
    if (loaded[l]) return Promise.resolve(loaded[l]);
    return fetch('/i18n/' + l + '.json', { cache: 'no-cache' }).then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); })
      .then(function (d) { loaded[l] = d; return d; });
  }
  function activate(changed) {
    var p = lang === 'es' ? Promise.resolve({}) : load(lang);
    var notify = function () { if (changed) listeners.forEach(function (f) { try { f(lang, units); } catch (e) { /* */ } }); };
    return p.then(function (d) { setDict(d); apply(); notify(); })
      .catch(function () { setDict({}); apply(); notify(); });
  }
  function set(newLang, newUnits) {
    if (newLang && LANGS[newLang]) { lang = newLang; store.set('bobmoulds.lang', lang); }
    if (newUnits && UNITS[newUnits]) { units = newUnits; store.set('bobmoulds.units', units); }
    cache.clear();
    return activate(true);
  }
  window.addEventListener('storage', function (e) {
    if (e.key === 'bobmoulds.lang' && e.newValue && e.newValue !== lang && LANGS[e.newValue]) { lang = e.newValue; activate(true); }
    if (e.key === 'bobmoulds.units' && e.newValue && e.newValue !== units && UNITS[e.newValue]) { units = e.newValue; cache.clear(); activate(true); }
  });

  window.bobI18n = {
    langs: LANGS, unitsList: UNITS,
    get lang() { return lang; }, get units() { return units; },
    t: function (s) {
      if (window.__i18nSeen && s != null) window.__i18nSeen.add(String(s));
      return (lang === 'es' && units === 'metric') || s == null ? s : render(String(s));
    },
    tr: function (s) { return tr(s); }, convert: function (s) { return convert(s); },
    set: set, ready: null, onChange: function (f) { listeners.push(f); },
    apply: apply
  };
  window.bobI18n.ready = (document.readyState === 'loading'
    ? new Promise(function (res) { document.addEventListener('DOMContentLoaded', res); })
    : Promise.resolve()).then(function () { return activate(false); });
})();

/* Botón «Inicio» en todas las páginas de Pastelería 2.0: dentro del catálogo vuelve a la portada de áreas;
   abierta sola, lleva a /catalogo. La propia portada (que ya tiene el área Inicio) no lo muestra. */
(function () {
  'use strict';
  function add() {
    if (document.getElementById('view-inicio') || document.getElementById('bob-home')) return;
    var b = document.createElement('button');
    b.id = 'bob-home'; b.type = 'button'; b.textContent = '⌂ Inicio';
    b.setAttribute('aria-label', 'Volver al inicio');
    b.style.cssText = 'position:fixed;left:14px;bottom:14px;z-index:2147483000;border:1px solid #D9A36C;border-radius:999px;' +
      'background:rgba(18,16,14,.92);color:#F3ECE4;font:600 14px/1 "Segoe UI","Helvetica Neue",Arial,sans-serif;padding:10px 16px;' +
      'cursor:pointer;box-shadow:0 6px 18px rgba(0,0,0,.35)';
    b.addEventListener('click', function () {
      if (window.top !== window) { try { window.parent.postMessage({ type: 'bobmoulds-go-home' }, location.origin); return; } catch (e) { /* sigue */ } }
      location.href = '/catalogo';
    });
    var st = document.createElement('style'); st.textContent = '@media(pointer:coarse){#bob-home{min-height:44px}}@media print{#bob-home{display:none!important}}#bob-home:focus-visible{outline:3px solid #D9A36C;outline-offset:2px}';
    document.head.appendChild(st); document.body.appendChild(b);
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', add); else add();
})();
