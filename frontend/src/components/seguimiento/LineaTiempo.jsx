import { Activity, CalendarCheck, Stethoscope } from 'lucide-react';
import { fechaLarga } from '../../utils/seguimiento';

const TIPOS = {
  evaluacion: { icono: Activity, clases: 'bg-sky-50 text-sky-700' },
  atencion: { icono: Stethoscope, clases: 'bg-indigo-50 text-indigo-700' },
  control: { icono: CalendarCheck, clases: 'bg-emerald-50 text-emerald-700' },
};
const CLASES_ESTADO = { vencido: 'bg-rose-100 text-rose-800', realizado: 'bg-emerald-100 text-emerald-800', cancelado: 'bg-slate-100 text-slate-600', pendiente: 'bg-sky-100 text-sky-800' };

/** Evaluaciones, atenciones y controles del paciente, del más reciente al más antiguo. */
export default function LineaTiempo({ eventos }) {
  if (!eventos.length) return <p className="text-sm text-slate-500">Todavía no hay movimientos registrados.</p>;
  return (
    <ol className="seg-linea">
      {eventos.map((e) => {
        const { icono: Icono, clases } = TIPOS[e.tipo] ?? TIPOS.evaluacion;
        return (
          <li key={`${e.tipo}-${e.referencia_id}`} className="seg-linea-item">
            <span className={`seg-linea-icono ${clases}`}><Icono className="w-4 h-4" aria-hidden="true" /></span>
            <div className="min-w-0">
              <p className="text-sm font-medium text-slate-800">
                {e.titulo}
                {e.estado && <span className={`ml-2 px-2 py-0.5 rounded-full text-[11px] font-semibold capitalize ${CLASES_ESTADO[e.estado] ?? ''}`}>{e.estado}</span>}
              </p>
              {e.detalle && <p className="text-xs text-slate-600 mt-0.5 break-words">{e.detalle}</p>}
              <p className="text-xs text-slate-400 mt-0.5 tabular-nums">{fechaLarga(e.fecha)}</p>
            </div>
          </li>
        );
      })}
    </ol>
  );
}
