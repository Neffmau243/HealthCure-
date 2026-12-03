// Roles reales del backend (app/models/usuario.py → Enum('admin', 'usuario')).
// No existen medico/enfermero en la API: ambos son "usuario".
export const ROLES = {
  ADMIN: 'admin',
  USUARIO: 'usuario',
}

// Matriz de permisos por ruta y rol — SEPARACIÓN DE FUNCIONES (espejo de app/api/deps.py).
//   · Personal de salud (usuario): todo lo clínico (pacientes, triaje, consultorio,
//     seguimiento, historias clínicas, atenciones) y los reportes con detalle.
//   · Administrador (admin): gestión de usuarios, auditoría y reportes agregados.
//     NO registra ni consulta actos clínicos individuales (mínimo privilegio).
// El backend es quien manda: si esta tabla se desincroniza, la API igual responde 403.
const SOLO_SALUD = [ROLES.USUARIO]
const SOLO_ADMIN = [ROLES.ADMIN]
const AMBOS = [ROLES.ADMIN, ROLES.USUARIO]

export const PERMISSIONS = {
  '/dashboard': AMBOS, // cada rol ve su propio inicio (pages/InicioPage.jsx)
  '/dashboard/pacientes': SOLO_SALUD,
  '/dashboard/triaje': SOLO_SALUD,
  '/dashboard/historiales': SOLO_SALUD,
  '/dashboard/consultorio': SOLO_SALUD,
  '/dashboard/atenciones': SOLO_SALUD,
  '/dashboard/seguimiento': SOLO_SALUD,
  '/dashboard/reportes': AMBOS, // el admin ve agregados y exporta; el personal de salud ve además el detalle
  '/dashboard/usuarios': SOLO_ADMIN,
  '/dashboard/auditoria': SOLO_ADMIN,
}

/** ¿El rol puede ver esta ruta? Rutas sin entrada en PERMISSIONS se permiten. */
export const puedeVer = (path, rol) => {
  const permitidos = PERMISSIONS[path]
  return !permitidos || permitidos.includes(rol)
}

/** Nombre legible del rol para mostrar en la interfaz. */
export const etiquetaRol = (rol) =>
  rol === ROLES.ADMIN ? 'Administrador' : 'Personal de salud'
