// Lógica pura del simulador de neurogastronomía (sin gráficos): ¿combinan estos ingredientes?
// Es la misma regla que fichas/flavordb.py (combine, _level, verdict); test_neuro.py comprueba que dan igual.
// Fuente de los datos: FlavorDB2 (moléculas de aroma) y la base propia de maridaje (gustos, familias, clásicos).

export const MAX_BOWL = 6;
export const TASTES = [['dulce', 'Dulce'], ['acido', 'Ácido'], ['amargo', 'Amargo'], ['salado', 'Salado'], ['graso', 'Graso'], ['picante', 'Picante'], ['fresco', 'Fresco']];
// Modelo sencillo de «sabor = suma de sentidos» (Shepherd): lo que la base sí distingue, agrupado por vía.
export const SENSES = [
  ['Gusto (lengua)', ['dulce', 'acido', 'amargo', 'salado']],
  ['Trigémino (picor, frescor)', ['picante', 'fresco']],
  ['Boca (grasa, textura)', ['graso']],
];

export function prepare(data) {
  const classic = new Map();
  for (const [a, b, principio, texto] of data.clasicos) classic.set(a < b ? a + '|' + b : b + '|' + a, { principio, texto });
  const sets = data.ingredientes.map((it) => (it.m.length ? new Set(it.m) : null));
  return { data, classic, sets, items: data.ingredientes, mols: data.moleculas, families: new Map(data.familias.map((f) => [f.id, f])) };
}

export function level(shared, a, b) {
  const overlap = shared / Math.max(1, Math.min(a, b));
  if (shared >= 20 || overlap >= 0.35) return ['alta', 'Alta afinidad aromática'];
  if (shared >= 8 || overlap >= 0.15) return ['media', 'Afinidad aromática media'];
  if (shared > 0) return ['baja', 'Poca afinidad aromática'];
  return ['nula', 'Sin moléculas en común'];
}

function describeWords(words, limit) { return words.slice(0, limit); }

export function verdict(pair) {
  const principle = pair.principio, lvl = pair.nivel;
  if (pair.clasico) {
    const extra = pair.compartidas ? ` Además comparten ${pair.compartidas} moléculas de aroma.` : '';
    return ['si', `Sí: combinación conocida. ${pair.principio_texto || ''}${extra}`.trim()];
  }
  const labels = { tradicion: 'combinación clásica', contraste: 'contraste de gustos', similitud: 'notas que se refuerzan', modulacion: 'un ingrediente modula al otro' };
  if (['tradicion', 'similitud', 'modulacion'].includes(principle) || (principle === 'contraste' && (lvl === 'alta' || lvl === 'media'))) {
    const extra = pair.compartidas ? ` y comparten ${pair.compartidas} moléculas de aroma` : '';
    return ['si', `Sí: ${labels[principle] || principle}${extra}. ${pair.principio_texto || ''}`.trim()];
  }
  if (lvl === 'alta') return ['probable', `Muy probable: comparten ${pair.compartidas} moléculas de aroma (${(pair.notas_comunes || []).slice(0, 3).join(', ')}). Buen puente aromático.`];
  if (principle === 'contraste') return ['probable', `Probable por contraste: ${pair.principio_texto || ''}`];
  if (lvl === 'media') return ['posible', `Posible: comparten ${pair.compartidas} moléculas (${(pair.notas_comunes || []).slice(0, 3).join(', ')}). Prueba proporciones en pequeño.`];
  if (lvl === 'baja' || lvl === 'nula') return ['arriesgado', 'Arriesgado: poca relación aromática y sin precedente conocido. Si te apetece, cata pequeña antes de fijar la fórmula.'];
  return ['desconocido', 'Sin datos suficientes: el ingrediente no está en FlavorDB2 ni en la base propia.'];
}

export function pairOf(P, ia, ib) {
  const A = P.items[ia], B = P.items[ib], sa = P.sets[ia], sb = P.sets[ib];
  const pair = { a: A.n, b: B.n, ia, ib };
  if (sa && sb) {
    const common = [...sa].filter((k) => sb.has(k));
    const [lvl, label] = level(common.length, sa.size, sb.size);
    const ranked = common.slice().sort((x, y) => (P.mols[y].p - P.mols[x].p) || (P.mols[x].n < P.mols[y].n ? -1 : P.mols[x].n > P.mols[y].n ? 1 : 0));
    const notes = new Map();
    for (const k of common) for (const w of describeWords(P.mols[k].w, 4)) notes.set(w, (notes.get(w) || 0) + 1);
    Object.assign(pair, {
      compartidas: common.length, nivel: lvl, nivel_texto: label, ids: ranked,
      ejemplos: ranked.slice(0, 6).map((k) => ({ nombre: P.mols[k].n, notas: P.mols[k].w.slice(0, 3) })),
      notas_comunes: [...notes.entries()].sort((x, y) => (y[1] - x[1]) || (x[0] < y[0] ? -1 : 1)).slice(0, 5).map(([w]) => w),
    });
  } else Object.assign(pair, { compartidas: null, nivel: 'desconocido', nivel_texto: 'Sin datos de FlavorDB2', ids: [] });
  const la = A.l, lb = B.l;
  if (la && lb && la !== lb) {
    const hit = P.classic.get(la < lb ? la + '|' + lb : lb + '|' + la);
    if (hit) Object.assign(pair, { principio: hit.principio, principio_texto: hit.texto, clasico: true });
    else {
      for (const [si, busca, texto] of P.data.contrastes) {
        if ((A.g.includes(si) && B.g.includes(busca)) || (B.g.includes(si) && A.g.includes(busca))) { pair.principio = 'contraste'; pair.principio_texto = texto; break; }
      }
    }
    if (pair.compartidas === null) {
      const local = A.k.filter((x) => B.k.includes(x)).sort();
      if (local.length) Object.assign(pair, { compartidas: local.length, nivel: local.length >= 2 ? 'media' : 'baja', nivel_texto: 'Afinidad aromática según la base propia', notas_comunes: local });
    }
  }
  [pair.veredicto, pair.veredicto_texto] = verdict(pair);
  return pair;
}

const SCORE = { si: 3, probable: 2, posible: 1, arriesgado: 0 };

export function combine(P, indices) {
  const ids = [...new Set(indices)].slice(0, 8);
  const out = { ingredientes: ids.map((i) => P.items[i]), parejas: [], puentes: [], conjunto: null, eslabon_debil: null };
  for (let i = 0; i < ids.length; i++) for (let j = i + 1; j < ids.length; j++) out.parejas.push(pairOf(P, ids[i], ids[j]));
  const valid = ids.map((i) => P.sets[i]).filter(Boolean);
  if (valid.length >= 3 && valid.length === ids.length) {
    const all = [...valid[0]].filter((k) => valid.every((s) => s.has(k)));
    out.puentes = all.sort((x, y) => (P.mols[y].p - P.mols[x].p) || (P.mols[x].n < P.mols[y].n ? -1 : 1)).slice(0, 6)
      .map((k) => ({ nombre: P.mols[k].n, notas: P.mols[k].w.slice(0, 3) }));
    out.puentes_total = all.length;
  }
  const known = out.parejas.filter((p) => p.veredicto in SCORE);
  if (known.length) {
    const avg = known.reduce((s, p) => s + SCORE[p.veredicto], 0) / known.length;
    const weakest = out.parejas.reduce((m, p) => ((SCORE[p.veredicto] ?? 1) < (SCORE[m.veredicto] ?? 1) ? p : m), out.parejas[0]);
    out.conjunto = avg >= 2.3 ? 'si' : avg >= 1.5 ? 'probable' : avg >= 0.8 ? 'posible' : 'arriesgado';
    out.eslabon_debil = (SCORE[weakest.veredicto] ?? 1) <= 1 ? { a: weakest.a, b: weakest.b, texto: weakest.veredicto_texto } : null;
  }
  return out;
}

// Huella aromática de un ingrediente: las notas que más se repiten entre sus moléculas.
export function aromaNotes(P, index, limit = 4) {
  const counts = new Map();
  for (const k of P.items[index].m) for (const w of P.mols[k].w.slice(0, 3)) if (w !== 'odorless') counts.set(w, (counts.get(w) || 0) + 1);
  return [...counts.entries()].sort((x, y) => (y[1] - x[1]) || (x[0] < y[0] ? -1 : 1)).slice(0, limit).map(([w]) => w);
}

// Gustos y familias de aroma del cuenco, según la base propia (solo cuenta los ingredientes que la base conoce).
export function profile(P, indices) {
  const known = indices.filter((i) => P.items[i].l);
  const tastes = Object.fromEntries(TASTES.map(([k]) => [k, 0]));
  const fam = {};
  for (const i of known) {
    for (const g of P.items[i].g) if (g in tastes) tastes[g] += 1;
    for (const f of P.items[i].f) fam[f] = (fam[f] || 0) + 1;
  }
  const n = Math.max(1, known.length);
  const senses = SENSES.map(([name, keys]) => [name, keys.map((k) => [k, tastes[k] / n])]);
  // Avisos de equilibrio: las reglas de contraste de la base propia (si hay «graso» y nada «ácido», etc.)
  const missing = [];
  if (known.length >= 2) {
    for (const [si, busca, texto] of P.data.contrastes) {
      if (tastes[si] > 0 && !tastes[busca] && missing.length < 2) missing.push(`Hay «${si}» y falta «${busca}». ${texto}`);
    }
  }
  return { conocidos: known.length, total: indices.length, tastes, senses, familias: fam, avisos: missing };
}
