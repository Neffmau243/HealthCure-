// Funciones puras de la explicación del modelo (sin React). Se prueban con `npm test`.

/** "+12.2", "−5.5" (signo menos tipográfico) o "0.0". */
export const formatoPuntos = (puntos) => {
  const n = Number(puntos)
  if (!Number.isFinite(n)) return '—'
  const t = Math.abs(n).toFixed(1)
  if (Math.abs(n) < 0.05) return '0.0'
  return n > 0 ? `+${t}` : `−${t}`
}

/** Mayor |puntos| de la lista; nunca 0 para poder dividir. */
export const maximoPuntos = (factores = []) => Math.max(0.1, ...factores.map((f) => Math.abs(f.puntos)))

/** Largo de la barra como % de MEDIO ancho (0–40): el eje 0 está en el centro y queda margen para el número. */
export const anchoBarra = (puntos, maximo) => {
  const m = Number(maximo) > 0 ? Number(maximo) : 1
  return Math.min(40, Math.round((Math.abs(puntos) / m) * 400) / 10)
}

const EFECTOS = {
  sube: { texto: 'Sube el índice', barra: 'bg-rose-600', numero: 'text-rose-700' },
  baja: { texto: 'Baja el índice', barra: 'bg-emerald-600', numero: 'text-emerald-700' },
  neutro: { texto: 'Sin efecto relevante', barra: 'bg-slate-400', numero: 'text-slate-500' },
}
export const infoEfecto = (efecto) => EFECTOS[efecto] ?? EFECTOS.neutro

/** Texto accesible de una fila: "Diabetes (Sí): sube el índice 4.9 puntos". */
export const descripcionFactor = (f) => {
  const base = `${f.etiqueta} (${f.valor_texto}): ${infoEfecto(f.efecto).texto.toLowerCase()}`
  const con = f.efecto === 'neutro' ? base : `${base} ${Math.abs(f.puntos).toFixed(1)} puntos`
  return f.contraintuitivo ? `${con}. Va en sentido contrario a lo esperado clínicamente.` : con
}

/** Aviso si la evaluación se guardó con otro modelo; null si todo coincide. */
export const avisoVersion = (explicacion) => {
  if (!explicacion || explicacion.coincide_con_guardado) return null
  const g = explicacion.modelo_version_guardada ?? 'desconocida'
  const a = explicacion.modelo_version_actual ?? 'desconocida'
  return `Esta evaluación se guardó con el modelo v${g} y hoy está cargado el v${a}: el desglose corresponde al modelo actual y puede no coincidir con el índice guardado.`
}

/** Cuántos factores van en contra de lo esperado clínicamente. */
export const cantidadContraintuitivos = (factores = []) => factores.filter((f) => f.contraintuitivo).length
