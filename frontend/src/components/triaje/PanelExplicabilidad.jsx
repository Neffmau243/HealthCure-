import { useState } from 'react';
import { AlertTriangle, ChevronDown, Info, Loader2, Sparkles } from 'lucide-react';
import { evaluacionesService } from '../../services/evaluaciones';
import { mensajeError } from '../../services/api';
import {
  anchoBarra, avisoVersion, cantidadContraintuitivos, descripcionFactor, formatoPuntos, infoEfecto, maximoPuntos,
} from '../../utils/explicabilidad';

/**
 * «¿Por qué este resultado?»: barras que muestran cuántos puntos del índice sumó (rojo) o
 * restó (verde) cada respuesta del paciente, calculadas con TreeSHAP exacto en el backend.
 * La explicación se pide solo al abrir el panel (no pesa en cada tarjeta del historial).
 */
export default function PanelExplicabilidad({ evaluacionId }) {
  const [abierto, setAbierto] = useState(false);
  const [datos, setDatos] = useState(null);
  const [cargando, setCargando] = useState(false);
  const [error, setError] = useState(null);

  const cargar = async () => {
    setCargando(true); setError(null);
    try {
      setDatos(await evaluacionesService.explicacion(evaluacionId));
    } catch (e) {
      setError(mensajeError(e, 'No se pudo calcular la explicación'));
    } finally { setCargando(false); }
  };

  const alternar = () => {
    const siguiente = !abierto;
    setAbierto(siguiente);
    if (siguiente && !datos && !cargando) cargar();
  };

  const idPanel = `explicacion-${evaluacionId}`;
  return (
    <section className="rounded-xl border border-slate-200 bg-white/70">
      <button type="button" onClick={alternar} aria-expanded={abierto} aria-controls={idPanel}
        className="w-full flex items-center justify-between gap-3 px-4 py-3 text-left">
        <span className="flex items-center gap-2 text-sm font-semibold text-slate-800">
          <Sparkles className="w-4 h-4 text-indigo-600" aria-hidden="true" />¿Por qué este resultado?
        </span>
        <ChevronDown className={`w-4 h-4 text-slate-500 transition-transform ${abierto ? 'rotate-180' : ''}`} aria-hidden="true" />
      </button>

      {abierto && (
        <div id={idPanel} className="px-4 pb-4 space-y-3" aria-live="polite">
          {cargando && <p className="flex items-center gap-2 text-xs text-slate-500"><Loader2 className="w-4 h-4 animate-spin" aria-hidden="true" />Calculando aportes del modelo…</p>}
          {error && (
            <p role="alert" className="text-xs text-rose-700">
              {error} <button type="button" onClick={cargar} className="underline font-medium">Reintentar</button>
            </p>
          )}
          {datos && <Detalle datos={datos} />}
        </div>
      )}
    </section>
  );
}

function Detalle({ datos }) {
  const max = maximoPuntos(datos.factores);
  const aviso = avisoVersion(datos);
  const raros = cantidadContraintuitivos(datos.factores);
  return (
    <>
      <p className="text-sm text-slate-700 leading-relaxed">{datos.resumen}</p>

      <div className="flex items-center gap-2 text-[11px] text-slate-500" aria-hidden="true">
        <span className="flex-1 text-right">← baja el índice</span><span className="w-px h-3 bg-slate-300" /><span className="flex-1">sube el índice →</span>
      </div>

      <ul className="space-y-2" aria-label="Aporte de cada respuesta al índice, de mayor a menor">
        {datos.factores.map((f) => {
          const ef = infoEfecto(f.efecto);
          const ancho = anchoBarra(f.puntos, max);
          const izquierda = f.puntos < 0;
          return (
            <li key={f.variable} className="grid grid-cols-[minmax(0,2fr)_minmax(0,3fr)] gap-3 items-center" aria-label={descripcionFactor(f)}>
              <div className="min-w-0">
                <p className="text-xs font-medium text-slate-800 break-words">
                  {f.etiqueta}
                  {f.contraintuitivo && <AlertTriangle className="inline w-3.5 h-3.5 ml-1 text-amber-600" aria-hidden="true" title="Va en sentido contrario a lo esperado clínicamente" />}
                </p>
                <p className="text-[11px] text-slate-500 break-words">{f.valor_texto}</p>
              </div>
              <div className="relative h-6" aria-hidden="true">
                <span className="absolute left-1/2 top-0 bottom-0 w-px bg-slate-300" />
                <span className={`absolute top-1 bottom-1 rounded-sm ${ef.barra}`}
                  style={izquierda ? { right: '50%', width: `${ancho}%` } : { left: '50%', width: `${ancho}%` }} />
                <span className={`absolute top-1/2 -translate-y-1/2 text-[11px] font-semibold tabular-nums ${ef.numero}`}
                  style={izquierda ? { right: `calc(50% + ${ancho}% + 4px)` } : { left: `calc(50% + ${ancho}% + 4px)` }}>
                  {formatoPuntos(f.puntos)}
                </span>
              </div>
            </li>
          );
        })}
      </ul>

      {raros > 0 && (
        <p className="flex gap-2 text-[11px] text-amber-900 bg-amber-50 border border-amber-200 rounded-lg p-2.5 leading-relaxed">
          <AlertTriangle className="w-4 h-4 shrink-0 text-amber-600" aria-hidden="true" />
          <span>El factor marcado con ⚠ empuja al revés de lo esperado clínicamente. Es un patrón aprendido de los datos de entrenamiento (encuesta BRFSS 2015), no una indicación médica: la decisión corresponde al profesional.</span>
        </p>
      )}
      {aviso && <p role="alert" className="text-[11px] text-rose-700">{aviso}</p>}

      <p className="flex gap-2 text-[11px] text-slate-500 leading-relaxed">
        <Info className="w-4 h-4 shrink-0 text-slate-400" aria-hidden="true" />
        <span>Puntos del índice (0–100) desde el punto de partida {datos.base.toFixed(1)}. {datos.advertencia}</span>
      </p>
    </>
  );
}
