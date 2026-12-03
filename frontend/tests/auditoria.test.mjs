import test from 'node:test'
import assert from 'node:assert/strict'
import {
  ACCIONES, MODULOS, etiquetaAccion, claseAccion, etiquetaModulo, objetoEvento, abreviarHash, navegadorLegible,
  estadoLegible, parametrosAuditoria, hayFiltros, resumenIntegridad, maximoSerie, tasaRechazo, FILTROS_VACIOS,
} from '../src/utils/auditoria.js'
import { PERMISSIONS, puedeVer, ROLES } from '../src/constants/roles.js'

test('etiquetas conocidas y valor de respaldo para acciones nuevas', () => {
  assert.equal(etiquetaAccion('login_fallido'), 'Acceso rechazado')
  assert.equal(etiquetaAccion('accion_nueva'), 'accion_nueva')
  assert.equal(etiquetaAccion(null), '')
  assert.match(claseAccion('login_fallido'), /rose/)
  assert.match(claseAccion('desconocida'), /slate/)
  assert.equal(etiquetaModulo('administracion'), 'Administración')
  assert.equal(new Set(ACCIONES.map((a) => a.clave)).size, ACCIONES.length)
  assert.equal(new Set(MODULOS.map((m) => m.clave)).size, MODULOS.length)
})

test('las acciones del frontend coinciden con las del backend', () => {
  const backend = ['login', 'login_fallido', 'crear', 'editar', 'activar', 'desactivar', 'consultar', 'descargar', 'exportar', 'verificar']
  assert.deepEqual(ACCIONES.map((a) => a.clave).sort(), [...backend].sort())
})

test('objetoEvento describe el registro afectado', () => {
  assert.equal(objetoEvento({ entidad: 'paciente', entidad_id: 12 }), 'Paciente #12')
  assert.equal(objetoEvento({ entidad: 'usuario', entidad_id: null }), 'Usuario')
  assert.equal(objetoEvento({ entidad: null }), '—')
  assert.equal(objetoEvento(null), '—')
})

test('abreviarHash recorta y tolera vacío', () => {
  assert.equal(abreviarHash('abcdef0123456789'), 'abcdef0123…')
  assert.equal(abreviarHash('abc', 2), 'ab…')
  assert.equal(abreviarHash(null), '—')
})

test('navegadorLegible reconoce navegador y sistema', () => {
  assert.equal(navegadorLegible('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36'), 'Chrome · Windows')
  assert.equal(navegadorLegible('Mozilla/5.0 (Windows NT 10.0) Chrome/120 Safari/537.36 Edg/120'), 'Edge · Windows')
  assert.equal(navegadorLegible('Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15) Version/17 Safari/605'), 'Safari · macOS')
  assert.equal(navegadorLegible('python-requests/2.31'), 'Script / API')
  assert.equal(navegadorLegible(''), 'Desconocido')
  assert.equal(navegadorLegible('algo raro'), 'Desconocido')
})

test('estadoLegible', () => {
  assert.equal(estadoLegible(403), '403 · Sin permiso')
  assert.equal(estadoLegible(418), '418')
})

test('parametrosAuditoria omite vacíos y convierte el resultado a booleano', () => {
  assert.deepEqual(parametrosAuditoria(FILTROS_VACIOS), {})
  assert.deepEqual(parametrosAuditoria({ ...FILTROS_VACIOS, accion: 'crear', exito: 'error' }), { accion: 'crear', exito: false })
  assert.deepEqual(parametrosAuditoria({ ...FILTROS_VACIOS, exito: 'ok', q: 'Ana' }), { q: 'Ana', exito: true })
  assert.equal(hayFiltros(FILTROS_VACIOS), false)
  assert.equal(hayFiltros({ ...FILTROS_VACIOS, desde: '2026-01-01' }), true)
})

test('resumenIntegridad cubre los tres estados', () => {
  assert.equal(resumenIntegridad(null).tono, 'pendiente')
  const ok = resumenIntegridad({ valido: true, verificados: 5, total: 5 })
  assert.equal(ok.tono, 'ok'); assert.match(ok.detalle, /5 de 5/)
  assert.match(resumenIntegridad({ valido: true, verificados: 0, total: 0 }).detalle, /Aún no hay/)
  const mal = resumenIntegridad({ valido: false, mensaje: 'El registro #3 fue modificado' })
  assert.equal(mal.tono, 'error'); assert.equal(mal.detalle, 'El registro #3 fue modificado')
})

test('maximoSerie y tasaRechazo nunca dan 0 ni NaN', () => {
  assert.equal(maximoSerie([]), 1)
  assert.equal(maximoSerie([{ total: 3 }, { total: 9 }]), 9)
  assert.equal(tasaRechazo(1, 3), 33.3)
  assert.equal(tasaRechazo(0, 0), 0)
})

test('la ruta de auditoría es solo para administradores', () => {
  assert.deepEqual(PERMISSIONS['/dashboard/auditoria'], [ROLES.ADMIN])
  assert.equal(puedeVer('/dashboard/auditoria', 'usuario'), false)
  assert.equal(puedeVer('/dashboard/auditoria', 'admin'), true)
})
