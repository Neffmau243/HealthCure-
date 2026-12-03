import { useEffect, useState } from 'react';
import { Loader2, Search, Sparkles } from 'lucide-react';
import { Alerta } from '../ui/Feedback';
import { useDialogoAccesible } from '../../hooks/useDialogoAccesible';
import { pacientesService } from '../../services/pacientes';
import { seguimientoService } from '../../services/seguimiento';
import { mensajeError } from '../../services/api';
import { fechaLarga, hoyIso, sumarDias } from '../../utils/seguimiento';
import { nombreCompleto } from '../../utils/triaje';

const inputClass = 'w-full p-2.5 bg-slate-50 border border-slate-200 rounded-xl text-sm focus:ring-2 focus:ring-sky-400 focus:outline-none disabled:opacity-60';
const labelClass = 'block text-xs font-medium text-slate-700 mb-1';

/**
 * Programar un control. Si llega `paciente` ya viene elegido; si no, se busca por documento.
 * Al elegir paciente se pide al servidor la fecha y el motivo sugeridos según su última banda,
 * y el profesional puede cambiarlos.
 */
export default function ModalControl({ abierto, paciente = null, onClose, onCreado }) {
  if (!abierto) return null;
  // Se monta de nuevo en cada apertura: el formulario siempre parte limpio.
  return <Formulario pacienteInicial={paciente} onClose={onClose} onCreado={onCreado} />;
}

function Formulario({ pacienteInicial, onClose, onCreado }) {
  const [paciente, setPaciente] = useState(pacienteInicial);
  const [documento, setDocumento] = useState('');
  const [resultados, setResultados] = useState([]);
  const [buscando, setBuscando] = useState(false);
  const [sugerencia, setSugerencia] = useState(null);
  const [fecha, setFecha] = useState('');
  const [motivo, setMotivo] = useState('');
  const [guardando, setGuardando] = useState(false);
  const [error, setError] = useState(null);

  const { propsContenedor, alClicFondo } = useDialogoAccesible({ abierto: true, onClose, ocupado: guardando });

  // Sugerencia de plazo al elegir paciente.
  const pacienteId = paciente?.id ?? paciente?.paciente_id ?? null;
  useEffect(() => {
    if (!pacienteId) return undefined;
    const controlador = new AbortController();
    seguimientoService.sugerencia(pacienteId, { signal: controlador.signal })
      .then((s) => { setSugerencia(s); setFecha(s.fecha_sugerida); setMotivo(s.motivo_sugerido); })
      .catch((e) => { if (e.code !== 'ERR_CANCELED') { setSugerencia(null); setFecha(sumarDias(hoyIso(), 30)); } });
    return () => controlador.abort();
  }, [pacienteId]);

  const buscar = async (e) => {
    e.preventDefault();
    if (documento.trim().length < 3) return;
    setBuscando(true); setError(null);
    try { setResultados(await pacientesService.buscar(documento.trim())); }
    catch (err) { setError(mensajeError(err, 'No se pudo buscar al paciente')); }
    finally { setBuscando(false); }
  };

  const guardar = async (e) => {
    e.preventDefault();
    setGuardando(true); setError(null);
    try {
      const creado = await seguimientoService.crearControl({
        paciente_id: pacienteId, fecha_programada: fecha, motivo: motivo.trim(),
        evaluacion_id: sugerencia?.evaluacion_id ?? undefined,
      });
      onCreado?.(creado);
    } catch (err) {
      setError(mensajeError(err, 'No se pudo programar el control'));
    } finally { setGuardando(false); }
  };

  const nombre = paciente ? (paciente.paciente ?? nombreCompleto(paciente)) : '';

  return (
    <div className="fixed inset-0 bg-slate-900/50 backdrop-blur-xs flex items-center justify-center p-4 z-[60]" onClick={alClicFondo}>
      <div {...propsContenedor} aria-labelledby="titulo-modal-control" onClick={(e) => e.stopPropagation()}
        className="bg-white rounded-2xl w-full max-w-lg max-h-[90vh] shadow-2xl border border-slate-100 flex flex-col">
        <div className="flex justify-between items-center p-6 pb-4 border-b border-slate-100">
          <div>
            <h2 id="titulo-modal-control" className="text-xl font-bold text-slate-800">Programar control</h2>
            <p className="text-xs text-slate-500">Fecha y motivo de la próxima revisión del paciente.</p>
          </div>
          <button type="button" onClick={onClose} aria-label="Cerrar"
            className="text-slate-400 hover:text-slate-600 text-xl font-bold cursor-pointer w-11 h-11 flex items-center justify-center rounded-lg hover:bg-slate-100">✕</button>
        </div>

        <form onSubmit={guardar} className="flex flex-col min-h-0 flex-1">
          <div className="overflow-y-auto p-6 space-y-4 flex-1">
            {error && <Alerta>{error}</Alerta>}

            {!paciente ? (
              <div>
                <label className={labelClass} htmlFor="ctl-doc">Buscar paciente por documento</label>
                <div className="flex gap-2">
                  <input id="ctl-doc" value={documento} onChange={(e) => setDocumento(e.target.value)} inputMode="numeric"
                    maxLength={30} placeholder="Ej. 72345634" className={inputClass} autoFocus />
                  <button type="button" onClick={buscar} disabled={buscando || documento.trim().length < 3} className="report-btn" aria-label="Buscar">
                    {buscando ? <Loader2 className="w-4 h-4 animate-spin" /> : <Search className="w-4 h-4" />}
                  </button>
                </div>
                {resultados.length > 0 && (
                  <ul className="mt-2 border border-slate-200 rounded-xl divide-y divide-slate-100 overflow-hidden">
                    {resultados.map((p) => (
                      <li key={p.id}>
                        <button type="button" onClick={() => setPaciente(p)} className="w-full text-left px-3.5 py-2.5 hover:bg-sky-50 cursor-pointer text-sm">
                          <span className="font-medium text-slate-800">{nombreCompleto(p)}</span>
                          <span className="block text-xs text-slate-500">DNI {p.documento_identidad}</span>
                        </button>
                      </li>
                    ))}
                  </ul>
                )}
                {resultados.length === 0 && documento.trim().length >= 3 && !buscando && (
                  <p className="text-xs text-slate-500 mt-2">Pulsa buscar para ver coincidencias.</p>
                )}
              </div>
            ) : (
              <div className="flex items-center justify-between gap-3 p-3 bg-slate-50 rounded-xl border border-slate-200">
                <div className="min-w-0">
                  <p className="text-sm font-semibold text-slate-800 truncate">{nombre}</p>
                  <p className="text-xs text-slate-500">DNI {paciente.documento_identidad ?? paciente.documento}</p>
                </div>
                {!pacienteInicial && (
                  <button type="button" onClick={() => { setPaciente(null); setSugerencia(null); }} className="text-xs text-sky-700 hover:underline cursor-pointer">Cambiar</button>
                )}
              </div>
            )}

            {paciente && sugerencia && (
              <div className="flex gap-2.5 p-3 rounded-xl bg-sky-50 border border-sky-200 text-xs text-sky-900">
                <Sparkles className="w-4 h-4 shrink-0 mt-0.5" aria-hidden="true" />
                <p>{sugerencia.justificacion} <strong>Sugerido: {fechaLarga(sugerencia.fecha_sugerida)}.</strong></p>
              </div>
            )}

            {paciente && (
              <>
                <div>
                  <label className={labelClass} htmlFor="ctl-fecha">Fecha del control *</label>
                  <input id="ctl-fecha" type="date" required min={hoyIso()} value={fecha} onChange={(e) => setFecha(e.target.value)} className={inputClass} />
                </div>
                <div>
                  <label className={labelClass} htmlFor="ctl-motivo">Motivo *</label>
                  <input id="ctl-motivo" required minLength={3} maxLength={200} value={motivo} onChange={(e) => setMotivo(e.target.value)}
                    placeholder="Ej. Control de presión arterial" className={inputClass} />
                </div>
              </>
            )}
          </div>

          <div className="p-6 pt-4 border-t border-slate-100 flex justify-end gap-3">
            <button type="button" onClick={onClose} disabled={guardando} className="report-btn">Cancelar</button>
            <button type="submit" disabled={guardando || !paciente || !fecha || motivo.trim().length < 3} className="report-btn report-btn-primario">
              {guardando && <Loader2 className="w-4 h-4 animate-spin" aria-hidden="true" />}Programar
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
