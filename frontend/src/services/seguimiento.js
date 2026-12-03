import { api } from './api'

const base = '/seguimiento'

/** Parámetros sin valores vacíos (para no mandar `q=` ni `categoria=` en blanco). */
const limpiar = (obj) =>
  Object.fromEntries(Object.entries(obj).filter(([, v]) => v !== '' && v !== null && v !== undefined))

export const seguimientoService = {
  /** GET /seguimiento/sugerencia?paciente_id= → fecha y motivo propuestos según la banda. */
  async sugerencia(pacienteId, { signal } = {}) {
    const { data } = await api.get(`${base}/sugerencia`, { params: { paciente_id: pacienteId }, signal })
    return data
  },

  /** POST /seguimiento/controles */
  async crearControl(payload) {
    const { data } = await api.post(`${base}/controles`, payload)
    return data
  },

  /** PATCH /seguimiento/controles/{id}/completar */
  async completar(id, nota) {
    const { data } = await api.patch(`${base}/controles/${id}/completar`, { nota: nota || null })
    return data
  },

  /** PATCH /seguimiento/controles/{id}/cancelar */
  async cancelar(id, motivo) {
    const { data } = await api.patch(`${base}/controles/${id}/cancelar`, { motivo })
    return data
  },

  /** PATCH /seguimiento/controles/{id}/reprogramar */
  async reprogramar(id, payload) {
    const { data } = await api.patch(`${base}/controles/${id}/reprogramar`, payload)
    return data
  },

  /** GET /seguimiento/cola → controles pendientes por urgencia (categoria, q, limit, offset). */
  async cola(filtros = {}, { limit = 10, offset = 0, signal } = {}) {
    const { data } = await api.get(`${base}/cola`, { params: limpiar({ ...filtros, limit, offset }), signal })
    return data
  },

  /** GET /seguimiento/brechas → banda alta sin control pendiente. */
  async brechas(filtros = {}, { signal } = {}) {
    const { data } = await api.get(`${base}/brechas`, { params: limpiar(filtros), signal })
    return data
  },

  /** GET /seguimiento/deterioro?dias= */
  async deterioro(dias = 30, { signal } = {}) {
    const { data } = await api.get(`${base}/deterioro`, { params: { dias }, signal })
    return data
  },

  /** GET /seguimiento/pacientes/{id}/evolucion */
  async evolucion(pacienteId, { signal } = {}) {
    const { data } = await api.get(`${base}/pacientes/${pacienteId}/evolucion`, { signal })
    return data
  },

  /** GET /seguimiento/indicadores?dias= */
  async indicadores(dias = 90, { signal } = {}) {
    const { data } = await api.get(`${base}/indicadores`, { params: { dias }, signal })
    return data
  },
}
