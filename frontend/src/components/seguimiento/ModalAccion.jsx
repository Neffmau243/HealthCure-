import { useState } from 'react';
import { Loader2 } from 'lucide-react';
import { Alerta } from '../ui/Feedback';
import { useDialogoAccesible } from '../../hooks/useDialogoAccesible';
import { seguimientoService } from '../../services/seguimiento';
import { mensajeError } from '../../services/api';
import { fechaLarga, hoyIso } from '../../utils/seguimiento';

const inputClass = 'w-full p-2.5 bg-slate-50 border border-slate-200 rounded-xl text-sm focus:ring-2 focus:ring-sky-400 focus:outline-none';
const labelClass = 'block text-xs font-medium text-slate-700 mb-1';

const TEXTOS = {
  completar: { titulo: 'Marcar control como realizado', boton: 'Marcar realizado', estilo: 'report-btn-primario' },
  cancelar: { titulo: 'Cancelar control', boton: 'Cancelar control', estilo: 'report-btn-peligro' },
  reprogramar: { titulo: 'Reprogramar control', boton: 'Reprogramar', estilo: 'report-btn-primario' },
};

/**
 * Cierra un control pendiente: completar (nota opcional), cancelar (motivo obligatorio)
 * o reprogramar (nueva fecha). `control` necesita { control_id | id, paciente, fecha_programada, motivo }.
 */
export default function ModalAccion({ accion, control, onClose, onHecho }) {
  if (!accion || !control) return null;
  // Al montarse de nuevo en cada apertura, el formulario siempre parte limpio.
  return <Formulario accion={accion} control={control} onClose={onClose} onHecho={onHecho} />;
}

function Formulario({ accion, control, onClose, onHecho }) {
  const [texto, setTexto] = useState('');
  const [fecha, setFecha] = useState(control.fecha_programada ?? '');
  const [guardando, setGuardando] = useState(false);
  const [error, setError] = useState(null);
  const { propsContenedor, alClicFondo } = useDialogoAccesible({ abierto: true, onClose, ocupado: guardando });

  const t = TEXTOS[accion];
  const id = control.control_id ?? control.id;
  const invalido = (accion === 'cancelar' && texto.trim().length < 3) || (accion === 'reprogramar' && !fecha);

  const enviar = async (e) => {
    e.preventDefault();
    setGuardando(true); setError(null);
    try {
      if (accion === 'completar') await seguimientoService.completar(id, texto.trim());
      else if (accion === 'cancelar') await seguimientoService.cancelar(id, texto.trim());
      else await seguimientoService.reprogramar(id, { fecha_programada: fecha });
      onHecho?.(accion);
    } catch (err) {
      setError(mensajeError(err, 'No se pudo actualizar el control'));
    } finally { setGuardando(false); }
  };

  return (
    <div className="fixed inset-0 bg-slate-900/50 backdrop-blur-xs flex items-center justify-center p-4 z-[60]" onClick={alClicFondo}>
      <div {...propsContenedor} aria-labelledby="titulo-modal-accion" onClick={(e) => e.stopPropagation()}
        className="bg-white rounded-2xl w-full max-w-md shadow-2xl border border-slate-100">
        <form onSubmit={enviar} className="p-6 space-y-4">
          <div>
            <h2 id="titulo-modal-accion" className="text-lg font-bold text-slate-800">{t.titulo}</h2>
            <p className="text-sm text-slate-600 mt-1">{control.paciente} · {control.motivo}</p>
            <p className="text-xs text-slate-400">Programado para el {fechaLarga(control.fecha_programada)}</p>
          </div>
          {error && <Alerta>{error}</Alerta>}

          {accion === 'reprogramar' ? (
            <div>
              <label className={labelClass} htmlFor="acc-fecha">Nueva fecha *</label>
              <input id="acc-fecha" type="date" required min={hoyIso()} value={fecha} onChange={(e) => setFecha(e.target.value)} className={inputClass} autoFocus />
            </div>
          ) : (
            <div>
              <label className={labelClass} htmlFor="acc-texto">{accion === 'cancelar' ? 'Motivo de la cancelación *' : 'Nota del control (opcional)'}</label>
              <textarea id="acc-texto" rows={3} maxLength={accion === 'cancelar' ? 500 : 2000} value={texto} onChange={(e) => setTexto(e.target.value)}
                required={accion === 'cancelar'} className={inputClass} autoFocus
                placeholder={accion === 'cancelar' ? 'Ej. El paciente se mudó de distrito' : 'Ej. Presión controlada, continúa tratamiento'} />
            </div>
          )}

          <div className="flex justify-end gap-3 pt-1">
            <button type="button" onClick={onClose} disabled={guardando} className="report-btn">Volver</button>
            <button type="submit" disabled={guardando || invalido} className={`report-btn ${t.estilo}`}>
              {guardando && <Loader2 className="w-4 h-4 animate-spin" aria-hidden="true" />}{t.boton}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
