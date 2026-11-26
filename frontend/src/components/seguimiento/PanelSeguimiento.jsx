import { useEffect, useState } from 'react';
import { AlertTriangle, ArrowRight, CalendarClock, UserX } from 'lucide-react';
import { Link } from 'react-router-dom';
import { seguimientoService } from '../../services/seguimiento';
import { miles } from '../../utils/reportes';

/** Resumen del seguimiento para la portada. Falla en silencio: no debe romper el inicio. */
export default function PanelSeguimiento() {
  const [datos, setDatos] = useState(null);
  const [fallo, setFallo] = useState(false);

  useEffect(() => {
    const controlador = new AbortController();
    seguimientoService.cola({}, { limit: 1, signal: controlador.signal })
      .then((c) => seguimientoService.indicadores(90, { signal: controlador.signal }).then((i) => setDatos({ resumen: c.resumen, sinControl: i.pacientes_alto_sin_control })))
      .catch((e) => { if (e.code !== 'ERR_CANCELED') setFallo(true); });
    return () => controlador.abort();
  }, []);

  if (fallo) return null;
  const items = [
    { icono: AlertTriangle, valor: datos?.resumen.vencidos, texto: 'controles vencidos', tono: 'text-rose-700 bg-rose-50' },
    { icono: CalendarClock, valor: datos?.resumen.hoy, texto: 'controles para hoy', tono: 'text-amber-700 bg-amber-50' },
    { icono: UserX, valor: datos?.sinControl, texto: 'de alto riesgo sin control', tono: 'text-rose-700 bg-rose-50' },
  ];
  return (
    <section className="clinical-panel p-5" aria-labelledby="seg-portada">
      <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
        <h2 id="seg-portada" className="font-semibold text-slate-800">Seguimiento de pacientes</h2>
        <Link to="/dashboard/seguimiento" className="inline-flex items-center gap-1.5 text-sm font-medium text-[var(--clinical-ink)] hover:underline">
          Ir a seguimiento<ArrowRight className="w-4 h-4" aria-hidden="true" />
        </Link>
      </div>
      <ul className="grid grid-cols-1 sm:grid-cols-3 gap-3">
        {items.map(({ icono: Icono, valor, texto, tono }) => (
          <li key={texto} className="flex items-center gap-3 p-3 rounded-xl border border-slate-100">
            <span className={`grid place-items-center w-10 h-10 rounded-lg ${tono}`}><Icono className="w-5 h-5" aria-hidden="true" /></span>
            <div>
              <p className="text-2xl font-medium text-slate-800 tabular-nums leading-tight">{valor == null ? '—' : miles(valor)}</p>
              <p className="text-xs text-slate-500">{texto}</p>
            </div>
          </li>
        ))}
      </ul>
    </section>
  );
}
