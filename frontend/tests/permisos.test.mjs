import test from 'node:test'
import assert from 'node:assert/strict'
import { PERMISSIONS, ROLES, puedeVer } from '../src/constants/roles.js'
import { resumenUsuarios } from '../src/utils/inicioAdmin.js'

const CLINICAS = ['pacientes', 'triaje', 'historiales', 'consultorio', 'atenciones', 'seguimiento'].map((r) => `/dashboard/${r}`)
const ADMIN = ['usuarios', 'auditoria'].map((r) => `/dashboard/${r}`)

test('el admin no entra a ninguna pantalla clínica', () => {
  for (const ruta of CLINICAS) {
    assert.equal(puedeVer(ruta, ROLES.ADMIN), false, ruta)
    assert.equal(puedeVer(ruta, ROLES.USUARIO), true, ruta)
  }
})

test('el personal de salud no entra a pantallas de administración', () => {
  for (const ruta of ADMIN) {
    assert.equal(puedeVer(ruta, ROLES.USUARIO), false, ruta)
    assert.equal(puedeVer(ruta, ROLES.ADMIN), true, ruta)
  }
})

test('inicio y reportes son compartidos (cada rol ve su versión)', () => {
  for (const ruta of ['/dashboard', '/dashboard/reportes']) {
    assert.equal(puedeVer(ruta, ROLES.ADMIN), true)
    assert.equal(puedeVer(ruta, ROLES.USUARIO), true)
  }
})

test('toda ruta tiene al menos un rol y solo roles conocidos', () => {
  const roles = new Set(Object.values(ROLES))
  for (const [ruta, permitidos] of Object.entries(PERMISSIONS)) {
    assert.ok(permitidos.length > 0, ruta)
    assert.ok(permitidos.every((r) => roles.has(r)), ruta)
  }
  assert.equal(puedeVer('/dashboard/pacientes', 'otro'), false)
})

test('resumenUsuarios cuenta por tipo y avisa si falta un admin activo', () => {
  const lista = [
    { rol: 'admin', activo: true }, { rol: 'usuario', activo: true }, { rol: 'usuario', activo: true },
    { rol: 'usuario', activo: false },
  ]
  assert.deepEqual(resumenUsuarios(lista), { saludActivos: 2, administradores: 1, inactivos: 1, sinAdminActivo: false })
  assert.equal(resumenUsuarios([{ rol: 'admin', activo: false }]).sinAdminActivo, true)
  assert.deepEqual(resumenUsuarios(null), { saludActivos: 0, administradores: 0, inactivos: 0, sinAdminActivo: false })
})
