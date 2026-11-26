import { useEffect, useMemo, useState } from 'react';
import { CalendarPlus, TrendingDown, TrendingUp, Minus, HelpCircle } from 'lucide-react';
import { Alerta, Cargando } from '../ui/Feedback';
import { useDialogoAccesible } from '../../hooks/useDialogoAccesible';
import { seguimientoService } from '../../services/seguimiento';
import { mensajeError } from '../../services/api';
import { clasesClasificacion } from '../../utils/triaje';
import { fechaLarga, tendenciaInfo } from '../../utils/seguimiento';
import GraficoEvolucion from './GraficoEvolucion';
import LineaTiempo from './LineaTiempo';
import ModalControl from './ModalControl';

const ICONOS = { mejora: TrendingDown, empeora: TrendingUp, estable: Minus, sin_datos: HelpCircle };

/** Evolución de un paciente: tendencia, gráfico del índice y línea de tiempo. */
export default function ModalEvolucion({ pacienteId, onClose, onCambio }) {
  if (!pacienteId) return null;
  // key: al cambiar de paciente se reinicia todo el estado.
  return <Contenido key={pacienteId} pacienteId={pacienteId} onClose={onClose} onCambio={onCambio} />;
}

function Contenido({ pacienteId, onClose, onCambio }) {
  const [datos, setDatos] = useState(null);
  const [error, setError] = useState(null);
  const [programando, setProgramando] = useState(false);
  const [version, setVersion] = useState(0);
  const { propsContenedor, alClicFondo } = useDialogoAccesible({ abierto: !programando, onClose });

  useEffect(() => {
    const controlador = new AbortController();
    seguimientoService.evolucion(pacienteId, { signal: controlador.signal })
      .then((d) => { setDatos(d); setError(null); })
      .catch((e) => { if (e.code !== 'ERR_CANCELED') setError(mensajeError(e, 'No se pudo cargar la evolución')); });
    return () => controlador.abort();
  }, [pacienteId, version]);

  // Objeto estable: ModalControl reinicia su formulario si cambia la referencia.
  const pacienteControl = useMemo(
    () => (datos ? { id: datos.paciente_id, paciente: datos.paciente, documento: datos.documento } : null),
    [datos],
  );

  const tend = datos ? tendenciaInfo(datos.tendencia) : null;
  const Icono = datos ? ICONOS[datos.tendencia] ?? HelpCircle : null;

  return (
    <div className="fixed inset-0 bg-slate-900/50 backdrop-blur-xs flex items-center justify-center p-4 z-50" onClick={alClicFondo}>
      <div {...propsContenedor} aria-labelledby="titulo-evolucion" onClick={(e) => e.stopPropagation()}
        className="bg-white rounded-2xl w-full max-w-3xl max-h-[92vh] shadow-2xl border border-slate-100 flex flex-col">
        <div className="flex justify-between items-start gap-3 p-6 pb-4 border-b border-slate-100 shrink-0">
          <div className="min-w-0">
            <h2 id="titulo-evolucion" className="text-xl font-bold text-slate-800 truncate">{datos ? datos.paciente : 'Evolución del paciente'}</h2>
            {datos && (
              <p className="text-xs text-slate-500 mt-1">
                DNI {datos.documento}{datos.edad != null && ` · ${datos.edad} años`}{datos.distrito && ` · ${datos.distrito}`}
              </p>
            )}
          </div>
          <button type="button" onClick={onClose} aria-label="Cerrar"
            className="text-slate-400 hover:text-slate-600 text-xl font-bold cursor-pointer w-11 h-11 flex items-center justify-center rounded-lg hover:bg-slate-100 shrink-0">✕</button>
        </div>

        <div className="overflow-y-auto p-6 space-y-6">
          {error && <Alerta>{error}</Alerta>}
          {!datos && !error && <Cargando texto="Cargando evolución..." />}
          {datos && (
            <>
              <div className={`flex gap-3 p-4 rounded-xl border ${tend.clases}`}>
                <Icono className="w-5 h-5 shrink-0 mt-0.5" aria-hidden="true" />
                <div className="text-sm">
                  <p className="font-semibold">{tend.etiqueta}</p>
                  <p className="mt-0.5">{datos.resumen_tendencia}</p>
                </div>
              </div>

              <div className="flex flex-wrap items-center gap-x-6 gap-y-2 text-sm text-slate-700">
                {datos.banda_actual && (
                  <span className="flex items-center gap-2">Banda actual
                    <span className={`px-2.5 py-1 rounded-full text-xs font-semibold capitalize ${clasesClasificacion(datos.banda_actual)}`}>{datos.banda_actual}</span>
                  </span>
                )}
                {datos.indice_actual != null && <span>Índice <strong className="tabular-nums">{datos.indice_actual}</strong></span>}
                <span>Próximo control: <strong>{datos.proximo_control ? fechaLarga(datos.proximo_control) : 'sin programar'}</strong></span>
                <button type="button" onClick={() => setProgramando(true)} className="report-btn report-btn-primario ml-auto">
                  <CalendarPlus className="w-4 h-4" aria-hidden="true" />Programar control
                </button>
              </div>

              <section aria-labelledby="t-evo-grafico">
                <h3 id="t-evo-grafico" className="text-sm font-semibold text-slate-700 mb-2">Índice en cada evaluación</h3>
                {datos.puntos.length ? <GraficoEvolucion puntos={datos.puntos} tendencia={datos.tendencia} />
                  : <p className="text-sm text-slate-500">Aún no hay evaluaciones para graficar.</p>}
              </section>

              <section aria-labelledby="t-evo-linea">
                <h3 id="t-evo-linea" className="text-sm font-semibold text-slate-700 mb-3">Línea de tiempo</h3>
                <LineaTiempo eventos={datos.linea_tiempo} />
              </section>
            </>
          )}
        </div>
      </div>

      <ModalControl abierto={programando} paciente={pacienteControl}
        onClose={() => setProgramando(false)}
        onCreado={() => { setProgramando(false); setVersion((v) => v + 1); onCambio?.(); }} />
    </div>
  );
}
