// Funciones puras del módulo de auditoría (sin React). Se prueban con `npm test`
// (tests/auditoria.test.mjs).

/** Acciones que registra el backend, con el color de su insignia. */
export const ACCIONES = [
  { clave: 'login', etiqueta: 'Inicio de sesión', clases: 'bg-sky-100 text-sky-800' },
  { clave: 'login_fallido', etiqueta: 'Acceso rechazado', clases: 'bg-rose-100 text-rose-800' },
  { clave: 'crear', etiqueta: 'Creación', clases: 'bg-emerald-100 text-emerald-800' },
  { clave: 'editar', etiqueta: 'Edición', clases: 'bg-amber-100 text-amber-800' },
  { clave: 'activar', etiqueta: 'Activación', clases: 'bg-emerald-100 text-emerald-800' },
  { clave: 'desactivar', etiqueta: 'Desactivación', clases: 'bg-orange-100 text-orange-800' },
  { clave: 'consultar', etiqueta: 'Consulta', clases: 'bg-slate-100 text-slate-700' },
  { clave: 'descargar', etiqueta: 'Descarga', clases: 'bg-indigo-100 text-indigo-800' },
  { clave: 'exportar', etiqueta: 'Exportación', clases: 'bg-indigo-100 text-indigo-800' },
  { clave: 'verificar', etiqueta: 'Verificación', clases: 'bg-teal-100 text-teal-800' },
]

export const MODULOS = [
  { clave: 'auth', etiqueta: 'Acceso' },
  { clave: 'pacientes', etiqueta: 'Pacientes' },
  { clave: 'evaluaciones', etiqueta: 'Evaluaciones' },
  { clave: 'atenciones', etiqueta: 'Atenciones' },
  { clave: 'seguimiento', etiqueta: 'Seguimiento' },
  { clave: 'reportes', etiqueta: 'Reportes' },
  { clave: 'administracion', etiqueta: 'Administración' },
  { clave: 'auditoria', etiqueta: 'Auditoría' },
]

const ENTIDADES = {
  paciente: 'Paciente', evaluacion: 'Evaluación', atencion: 'Atención',
  usuario: 'Usuario', distrito: 'Distrito', localidad: 'Localidad', control: 'Control',
}

export const FILTROS_VACIOS = { q: '', desde: '', hasta: '', accion: '', modulo: '', exito: '' }

const buscar = (lista, clave) => lista.find((i) => i.clave === clave)

/** Texto legible de una acción; si el backend agrega una nueva, se muestra tal cual. */
export const etiquetaAccion = (clave) => buscar(ACCIONES, clave)?.etiqueta ?? clave ?? ''
export const claseAccion = (clave) => buscar(ACCIONES, clave)?.clases ?? 'bg-slate-100 text-slate-700'
export const etiquetaModulo = (clave) => buscar(MODULOS, clave)?.etiqueta ?? clave ?? ''
export const etiquetaEntidad = (clave) => ENTIDADES[clave] ?? clave ?? ''

/** "Paciente #12" o "—" si el evento no apunta a un registro concreto. */
export const objetoEvento = (e) => {
  if (!e?.entidad) return '—'
  return e.entidad_id ? `${etiquetaEntidad(e.entidad)} #${e.entidad_id}` : etiquetaEntidad(e.entidad)
}

/** Hash abreviado para mostrarlo en tabla (el completo va en el detalle). */
export const abreviarHash = (hash, largo = 10) => (hash ? `${hash.slice(0, largo)}…` : '—')

/** Resume el user-agent: "Chrome · Windows". Si no reconoce nada devuelve "Desconocido". */
export const navegadorLegible = (ua) => {
  if (!ua) return 'Desconocido'
  const navegador = /Edg\//.test(ua) ? 'Edge' : /OPR\/|Opera/.test(ua) ? 'Opera'
    : /Firefox\//.test(ua) ? 'Firefox' : /Chrome\//.test(ua) ? 'Chrome'
      : /Safari\//.test(ua) ? 'Safari' : /python-requests|axios|curl/i.test(ua) ? 'Script / API' : null
  const sistema = /Windows/.test(ua) ? 'Windows' : /Android/.test(ua) ? 'Android'
    : /iPhone|iPad/.test(ua) ? 'iOS' : /Mac OS X/.test(ua) ? 'macOS' : /Linux/.test(ua) ? 'Linux' : null
  return [navegador, sistema].filter(Boolean).join(' · ') || 'Desconocido'
}

const ESTADOS = { 200: 'OK', 201: 'Creado', 204: 'Sin contenido', 400: 'Solicitud inválida', 401: 'No autenticado',
  403: 'Sin permiso', 404: 'No encontrado', 409: 'Conflicto', 422: 'Datos inválidos', 500: 'Error del servidor' }

/** "403 · Sin permiso". */
export const estadoLegible = (codigo) => (ESTADOS[codigo] ? `${codigo} · ${ESTADOS[codigo]}` : String(codigo ?? ''))

/** Filtros del formulario → parámetros del API ('' se omite; 'ok'/'error' → exito true/false). */
export const parametrosAuditoria = (filtros = {}) => {
  const { exito, ...resto } = filtros
  const params = Object.fromEntries(Object.entries(resto).filter(([, v]) => v !== '' && v != null))
  if (exito === 'ok') params.exito = true
  else if (exito === 'error') params.exito = false
  return params
}

export const hayFiltros = (filtros = {}) => Object.keys(parametrosAuditoria(filtros)).length > 0

/** Mensaje y tono del panel de integridad a partir de la respuesta de /auditoria/verificar. */
export const resumenIntegridad = (v) => {
  if (!v) return { tono: 'pendiente', titulo: 'Sin verificar', detalle: 'Pulsa «Verificar» para comprobar que nadie alteró la bitácora.' }
  if (v.valido) {
    return {
      tono: 'ok',
      titulo: 'Bitácora íntegra',
      detalle: v.total === 0 ? 'Aún no hay registros que verificar.' : `${v.verificados} de ${v.total} registros verificados sin alteraciones.`,
    }
  }
  return { tono: 'error', titulo: 'Se detectó una alteración', detalle: v.mensaje }
}

/** Altura relativa de una serie para escalar columnas: máximo de `total`, nunca 0. */
export const maximoSerie = (serie = []) => Math.max(1, ...serie.map((p) => p.total))

/** Porcentaje de eventos rechazados del total (1 decimal). */
export const tasaRechazo = (rechazadas, total) => {
  const t = Number(total)
  return t > 0 ? Math.round((Number(rechazadas) / t) * 1000) / 10 : 0
}

export { fechaHora } from './reportes.js'
