import test from 'node:test';
import assert from 'node:assert/strict';
import {
  CATEGORIAS, claseCategoria, etiquetaCategoria, textoPlazo, tendenciaInfo, fechaLarga, hoyIso, sumarDias,
  conSigno, textoCumplimiento, coordenadasEvolucion, descripcionPunto,
} from '../src/utils/seguimiento.js';

test('las categorías van de la más urgente a la menos urgente', () => {
  assert.deepEqual(CATEGORIAS.map((c) => c.clave), ['vencido', 'hoy', 'semana', 'proximo']);
  assert.equal(etiquetaCategoria('hoy'), 'Para hoy');
  assert.match(claseCategoria('vencido'), /rose/);
  assert.match(claseCategoria('desconocida'), /slate/);
  assert.equal(etiquetaCategoria('x'), '');
});

test('textoPlazo usa singular, plural y los tres casos', () => {
  assert.equal(textoPlazo('vencido', 1), 'Vencido hace 1 día');
  assert.equal(textoPlazo('vencido', 5), 'Vencido hace 5 días');
  assert.equal(textoPlazo('hoy', 0), 'Hoy');
  assert.equal(textoPlazo('semana', -3), 'En 3 días');
  assert.equal(textoPlazo('proximo', -1), 'En 1 día');
});

test('tendenciaInfo devuelve un valor por defecto para claves desconocidas', () => {
  assert.equal(tendenciaInfo('empeora').etiqueta, 'Empeora');
  assert.equal(tendenciaInfo('mejora').etiqueta, 'Mejora');
  assert.equal(tendenciaInfo('rara').etiqueta, 'Sin tendencia');
  assert.equal(tendenciaInfo().etiqueta, 'Sin tendencia');
});

test('fechaLarga no cambia el día por la zona horaria', () => {
  assert.equal(fechaLarga('2026-11-05'), '05/11/2026');
  assert.equal(fechaLarga('2026-01-31T23:59:00'), '31/01/2026');
  assert.equal(fechaLarga(''), '');
  assert.equal(fechaLarga(null), '');
  assert.equal(fechaLarga('basura'), '');
});

test('hoyIso y sumarDias trabajan en hora local y cruzan meses y años', () => {
  assert.equal(hoyIso(new Date(2026, 10, 5, 23, 30)), '2026-11-05');
  assert.equal(sumarDias('2026-11-25', 7), '2026-12-02');
  assert.equal(sumarDias('2026-12-28', 7), '2027-01-04');
  assert.equal(sumarDias('2026-03-01', -1), '2026-02-28');
  assert.equal(sumarDias('x', 3), '');
});

test('conSigno muestra el signo explícito', () => {
  assert.equal(conSigno(5), '+5');
  assert.equal(conSigno(-3.5), '−3.5');
  assert.equal(conSigno(0), '0');
  assert.equal(conSigno(NaN), '0');
});

test('textoCumplimiento muestra raya si no había controles exigibles', () => {
  assert.equal(textoCumplimiento(null), '—');
  assert.equal(textoCumplimiento({ programados_en_periodo: 0, cumplimiento: 0 }), '—');
  assert.equal(textoCumplimiento({ programados_en_periodo: 4, cumplimiento: 50 }), '50 %');
});

test('coordenadasEvolucion reparte los puntos y respeta el eje 0-100', () => {
  const margen = { arriba: 10, derecha: 10, abajo: 10, izquierda: 10 };
  const pts = coordenadasEvolucion([{ indice: 0 }, { indice: 50 }, { indice: 100 }], 120, 120, margen);
  assert.deepEqual(pts.map((p) => p.x), [10, 60, 110]);
  assert.deepEqual(pts.map((p) => p.y), [110, 60, 10]);
  const uno = coordenadasEvolucion([{ indice: 150 }], 120, 120, margen)[0];
  assert.equal(uno.x, 60);
  assert.equal(uno.y, 10);                      // 150 se recorta a 100
  assert.deepEqual(coordenadasEvolucion([], 100, 100, margen), []);
});

test('descripcionPunto resume fecha, índice y banda', () => {
  assert.equal(descripcionPunto({ fecha: '2026-11-05T10:00:00', indice: 75, banda: 'alto' }), '05/11/2026: índice 75, banda alto');
});
