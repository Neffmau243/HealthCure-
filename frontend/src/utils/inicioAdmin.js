// Funciones puras del inicio del administrador (sin React).

/** Cuenta cuentas por tipo a partir de la lista de /admin/usuarios. */
export const resumenUsuarios = (usuarios = []) => {
  const lista = Array.isArray(usuarios) ? usuarios : []
  const admins = lista.filter((u) => u.rol === 'admin')
  return {
    saludActivos: lista.filter((u) => u.rol === 'usuario' && u.activo).length,
    administradores: admins.filter((u) => u.activo).length,
    inactivos: lista.filter((u) => !u.activo).length,
    sinAdminActivo: lista.length > 0 && !admins.some((u) => u.activo),
  }
}
