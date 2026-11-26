// Funciones puras del módulo de seguimiento (sin React). Se prueban con `npm test`
// (tests/seguimiento.test.mjs).

/** Categorías de la cola de prioridad, de la más a la menos urgente. */
export const CATEGORIAS = [
  { clave: 'vencido', etiqueta: 'Vencidos', clases: 'bg-rose-100 text-rose-800' },
  { clave: 'hoy', etiqueta: 'Para hoy', clases: 'bg-amber-100 text-amber-800' },
  { clave: 'semana', etiqueta: 'Esta semana', clases: 'bg-sky-100 text-sky-800' },
  { clave: 'proximo', etiqueta: 'Próximos', clases: 'bg-slate-100 text-slate-700' },
];

export const claseCategoria = (clave) => CATEGORIAS.find((c) => c.clave === clave)?.clases ?? 'bg-slate-100 text-slate-700';
export const etiquetaCategoria = (clave) => CATEGORIAS.find((c) => c.clave === clave)?.etiqueta ?? '';

/** Texto corto del plazo: "Vencido hace 5 días", "Hoy", "En 3 días". */
export const textoPlazo = (categoria, dias) => {
  const n = Math.abs(dias);
  const unidad = n === 1 ? 'día' : 'días';
  if (categoria === 'vencido') return `Vencido hace ${n} ${unidad}`;
  if (categoria === 'hoy') return 'Hoy';
  return `En ${n} ${unidad}`;
};

/** Tendencia entre las dos últimas evaluaciones. */
export const TENDENCIAS = {
  mejora: { etiqueta: 'Mejora', clases: 'bg-emerald-50 border-emerald-200 text-emerald-900', color: '#2f855a' },
  estable: { etiqueta: 'Estable', clases: 'bg-sky-50 border-sky-200 text-sky-900', color: '#2b6cb0' },
  empeora: { etiqueta: 'Empeora', clases: 'bg-rose-50 border-rose-200 text-rose-900', color: '#c53030' },
  sin_datos: { etiqueta: 'Sin tendencia', clases: 'bg-slate-50 border-slate-200 text-slate-700', color: '#536577' },
};

export const tendenciaInfo = (clave) => TENDENCIAS[clave] ?? TENDENCIAS.sin_datos;

/** "2026-11-05" (o "2026-11-05T10:00:00") → "05/11/2026". Sin pasar por Date para no cambiar el día por la zona horaria. */
export const fechaLarga = (valor) => {
  const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(valor ?? '');
  return m ? `${m[3]}/${m[2]}/${m[1]}` : '';
};

/** Fecha de hoy en hora local como "YYYY-MM-DD" (para el atributo min de los <input type="date">). */
export const hoyIso = (ahora = new Date()) => {
  const p = (n) => String(n).padStart(2, '0');
  return `${ahora.getFullYear()}-${p(ahora.getMonth() + 1)}-${p(ahora.getDate())}`;
};

/** Suma días a una fecha "YYYY-MM-DD" y devuelve otra "YYYY-MM-DD". */
export const sumarDias = (iso, dias) => {
  const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(iso ?? '');
  if (!m) return '';
  const d = new Date(Number(m[1]), Number(m[2]) - 1, Number(m[3]) + dias);
  return hoyIso(d);
};

/** Signo explícito: 5 → "+5", -3.5 → "−3.5", 0 → "0". */
export const conSigno = (n) => {
  if (!Number.isFinite(n) || n === 0) return '0';
  return `${n > 0 ? '+' : '−'}${Math.abs(n)}`;
};

/** Porcentaje de cumplimiento listo para mostrar; "—" si no había controles exigibles. */
export const textoCumplimiento = (indicadores) =>
  !indicadores || !indicadores.programados_en_periodo ? '—' : `${indicadores.cumplimiento} %`;

// ── Geometría del gráfico de evolución ────────────────────────────────────
// Eje Y fijo de 0 a 100 (índice del modelo) para que las bandas siempre queden en el mismo lugar.
export const LIMITES_BANDAS = { moderado: 30, alto: 60 };

/**
 * Coordenadas de cada punto dentro del área del gráfico.
 * Con un solo punto se centra; con varios se reparten por orden de evaluación (no por fecha),
 * así evaluaciones muy juntas no se amontonan.
 */
export const coordenadasEvolucion = (puntos, ancho, alto, margen) => {
  const areaW = ancho - margen.izquierda - margen.derecha;
  const areaH = alto - margen.arriba - margen.abajo;
  return puntos.map((p, i) => ({
    ...p,
    x: margen.izquierda + (puntos.length === 1 ? areaW / 2 : (areaW * i) / (puntos.length - 1)),
    y: margen.arriba + areaH - (Math.min(Math.max(p.indice, 0), 100) / 100) * areaH,
  }));
};

/** Texto del tooltip y del texto alternativo de un punto. */
export const descripcionPunto = (p) => `${fechaLarga(p.fecha)}: índice ${p.indice}, banda ${p.banda}`;
