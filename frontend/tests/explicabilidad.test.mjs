import test from 'node:test'
import assert from 'node:assert/strict'
import {
  formatoPuntos, maximoPuntos, anchoBarra, infoEfecto, descripcionFactor, avisoVersion, cantidadContraintuitivos,
} from '../src/utils/explicabilidad.js'

const f = (over = {}) => ({ etiqueta: 'Diabetes', valor_texto: 'Sí', puntos: 4.9, efecto: 'sube', contraintuitivo: false, ...over })

test('formatoPuntos usa signo y un decimal', () => {
  assert.equal(formatoPuntos(12.24), '+12.2')
  assert.equal(formatoPuntos(-5.48), '−5.5')
  assert.equal(formatoPuntos(0.02), '0.0')
  assert.equal(formatoPuntos(NaN), '—')
})

test('maximoPuntos nunca es 0 y anchoBarra queda entre 0 y 40', () => {
  assert.equal(maximoPuntos([]), 0.1)
  assert.equal(maximoPuntos([f({ puntos: -12 }), f({ puntos: 5 })]), 12)
  assert.equal(anchoBarra(12, 12), 40)
  assert.equal(anchoBarra(-6, 12), 20)
  assert.equal(anchoBarra(0, 12), 0)
  assert.equal(anchoBarra(99, 12), 40)
  assert.equal(anchoBarra(3, 0), 40)
})

test('infoEfecto tiene respaldo para valores desconocidos', () => {
  assert.match(infoEfecto('sube').barra, /rose/)
  assert.match(infoEfecto('baja').barra, /emerald/)
  assert.equal(infoEfecto('otro').texto, 'Sin efecto relevante')
})

test('descripcionFactor es legible para lector de pantalla', () => {
  assert.equal(descripcionFactor(f()), 'Diabetes (Sí): sube el índice 4.9 puntos')
  assert.equal(descripcionFactor(f({ puntos: 0, efecto: 'neutro' })), 'Diabetes (Sí): sin efecto relevante')
  assert.match(descripcionFactor(f({ contraintuitivo: true })), /contrario a lo esperado/)
})

test('avisoVersion solo avisa cuando el modelo cambió', () => {
  assert.equal(avisoVersion(null), null)
  assert.equal(avisoVersion({ coincide_con_guardado: true }), null)
  assert.match(avisoVersion({ coincide_con_guardado: false, modelo_version_guardada: '1.0.0', modelo_version_actual: '2.0.0' }), /v1\.0\.0.*v2\.0\.0/)
  assert.match(avisoVersion({ coincide_con_guardado: false }), /desconocida/)
})

test('cantidadContraintuitivos', () => {
  assert.equal(cantidadContraintuitivos([f(), f({ contraintuitivo: true })]), 1)
  assert.equal(cantidadContraintuitivos(), 0)
})
