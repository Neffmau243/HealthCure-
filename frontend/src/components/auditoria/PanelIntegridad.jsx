import { useState } from 'react';
import { Loader2, ShieldAlert, ShieldCheck, ShieldQuestion } from 'lucide-react';
import { auditoriaService } from '../../services/auditoria';
import { mensajeError } from '../../services/api';
import { resumenIntegridad } from '../../utils/auditoria';

const ESTILOS = {
  ok: { caja: 'bg-emerald-50 border-emerald-200', icono: 'text-emerald-700', Icono: ShieldCheck },
  error: { caja: 'bg-rose-50 border-rose-300', icono: 'text-rose-700', Icono: ShieldAlert },
  pendiente: { caja: 'bg-slate-50 border-slate-200', icono: 'text-slate-500', Icono: ShieldQuestion },
};

/** Comprueba la cadena de hashes. El resultado se anuncia con role="status"/"alert". */
export default function PanelIntegridad({ onVerificado }) {
  const [resultado, setResultado] = useState(null);
  const [verificando, setVerificando] = useState(false);
  const [error, setError] = useState(null);

  const verificar = async () => {
    setVerificando(true); setError(null);
    try {
      const r = await auditoriaService.verificar();
      setResultado(r);
      onVerificado?.(r);
    } catch (e) {
      setError(mensajeError(e, 'No se pudo verificar la bitácora'));
    } finally { setVerificando(false); }
  };

  const info = resumenIntegridad(resultado);
  const { caja, icono, Icono } = ESTILOS[info.tono];

  return (
    <section aria-labelledby="t-integridad" className={`rounded-2xl border p-5 flex flex-wrap items-center gap-4 ${caja}`}>
      <Icono className={`w-9 h-9 shrink-0 ${icono}`} aria-hidden="true" />
      <div className="flex-1 min-w-[220px]" role={info.tono === 'error' ? 'alert' : 'status'}>
        <h2 id="t-integridad" className="font-semibold text-slate-800">{info.titulo}</h2>
        <p className="text-sm text-slate-600 mt-0.5">{error ?? info.detalle}</p>
        {info.tono === 'error' && resultado?.primer_error_id && (
          <p className="text-xs text-rose-800 mt-1">Primer registro afectado: #{resultado.primer_error_id}. Revisa quién tiene acceso directo a la base de datos.</p>
        )}
      </div>
      <button type="button" className="report-btn report-btn-primario" onClick={verificar} disabled={verificando}>
        {verificando ? <Loader2 className="w-4 h-4 animate-spin" aria-hidden="true" /> : <ShieldCheck className="w-4 h-4" aria-hidden="true" />}
        {verificando ? 'Verificando…' : 'Verificar integridad'}
      </button>
    </section>
  );
}
