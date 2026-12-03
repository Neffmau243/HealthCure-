import { useState } from 'react';
import { Download, ShieldCheck } from 'lucide-react';
import { reportesService } from '../../services/reportes';
import { mensajeError } from '../../services/api';
import { Alerta } from '../ui/Feedback';
import { BANDAS } from '../../utils/reportes';

/**
 * Exportación CSV para el administrador. El archivo NO lleva nombres, documentos ni
 * teléfonos: solo variables clínicas y demográficas por evaluación (id anónimo).
 */
export default function PanelExportacion() {
  const [filtros, setFiltros] = useState({ desde: '', hasta: '', clasificacion: '' });
  const [exportando, setExportando] = useState(false);
  const [error, setError] = useState(null);
  const rangoInvalido = filtros.desde && filtros.hasta && filtros.desde > filtros.hasta;
  const cambiar = (campo) => (e) => setFiltros((f) => ({ ...f, [campo]: e.target.value }));

  const exportar = async (e) => {
    e.preventDefault();
    setExportando(true);
    try { await reportesService.exportarCsv(filtros); setError(null); }
    catch (err) { setError(mensajeError(err, 'No se pudo exportar el archivo')); }
    finally { setExportando(false); }
  };

  return (
    <section className="clinical-panel" aria-labelledby="t-exportacion">
      <div className="p-5 border-b border-slate-100">
        <h2 id="t-exportacion" className="font-semibold text-slate-800">Exportar datos para análisis</h2>
        <p className="text-xs text-slate-500 mt-1 flex items-start gap-1.5">
          <ShieldCheck className="w-4 h-4 shrink-0 text-emerald-700" aria-hidden="true" />
          <span>CSV anonimizado: sin nombres, documentos ni teléfonos. El detalle por paciente lo consulta el personal de salud.</span>
        </p>
      </div>
      <form onSubmit={exportar} className="report-filtros" aria-label="Filtros de exportación">
        <label className="report-campo"><span>Desde</span><input type="date" value={filtros.desde} onChange={cambiar('desde')} className="report-input" /></label>
        <label className="report-campo"><span>Hasta</span><input type="date" value={filtros.hasta} onChange={cambiar('hasta')} className="report-input" /></label>
        <label className="report-campo">
          <span>Banda del modelo</span>
          <select value={filtros.clasificacion} onChange={cambiar('clasificacion')} className="report-input">
            <option value="">Todas</option>
            {BANDAS.map((b) => <option key={b.clave} value={b.clave}>{b.etiqueta}</option>)}
          </select>
        </label>
        <div className="report-filtros-acciones">
          <button type="submit" className="report-btn report-btn-primario" disabled={exportando || rangoInvalido}>
            <Download className="w-4 h-4" aria-hidden="true" />{exportando ? 'Exportando…' : 'Exportar CSV'}
          </button>
        </div>
        {rangoInvalido && <p className="text-xs text-rose-700 col-span-full" role="alert">La fecha inicial no puede ser posterior a la final.</p>}
      </form>
      {error && <div className="px-5 pb-4"><Alerta onClose={() => setError(null)}>{error}</Alerta></div>}
    </section>
  );
}
