import { api, descargarBlob } from './api'
import { parametrosAuditoria } from '../utils/auditoria'

// Todas las rutas son SOLO para administradores. La bitácora no se puede modificar desde la API.
export const auditoriaService = {
  /** GET /auditoria/resumen?dias= → KPIs, serie diaria y conteos por módulo, acción y usuario. */
  async resumen(dias = 30, { signal } = {}) {
    const { data } = await api.get('/auditoria/resumen', { params: { dias }, signal })
    return data
  },

  /** GET /auditoria/eventos → bitácora paginada (más recientes primero). */
  async eventos(filtros = {}, { limit = 15, offset = 0, signal } = {}) {
    const { data } = await api.get('/auditoria/eventos', {
      params: { ...parametrosAuditoria(filtros), limit, offset },
      signal,
    })
    return data
  },

  /** GET /auditoria/verificar → recorre la cadena de hashes y reporta si hubo alteraciones. */
  async verificar() {
    const { data } = await api.get('/auditoria/verificar')
    return data
  },

  /** GET /auditoria/export → CSV con los filtros aplicados (blob: la ruta exige Authorization). */
  async exportarCsv(filtros = {}) {
    const { data } = await api.get('/auditoria/export', { params: parametrosAuditoria(filtros), responseType: 'blob' })
    descargarBlob(data, `auditoria_${new Date().toISOString().slice(0, 10)}.csv`)
  },
}
