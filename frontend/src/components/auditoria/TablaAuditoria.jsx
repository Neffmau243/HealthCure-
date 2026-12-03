import { useCallback, useEffect, useState } from 'react';
import { ChevronLeft, ChevronRight, Download, Eye, Search, X } from 'lucide-react';
import { auditoriaService } from '../../services/auditoria';
import { mensajeError } from '../../services/api';
import { Alerta, Cargando } from '../ui/Feedback';
import ModalEvento from './ModalEvento';
import {
  ACCIONES, FILTROS_VACIOS, MODULOS, abreviarHash, claseAccion, estadoLegible, etiquetaAccion, etiquetaModulo,
  fechaHora, hayFiltros, objetoEvento,
} from '../../utils/auditoria';
import { miles } from '../../utils/reportes';

const POR_PAGINA = 15;

/** Bitácora filtrable con paginación en servidor, detalle por evento y exportación CSV. */
export default function TablaAuditoria({ version }) {
  const [filtros, setFiltros] = useState(FILTROS_VACIOS);
  const [aplicados, setAplicados] = useState(FILTROS_VACIOS);
  const [pagina, setPagina] = useState(0);
  const [datos, setDatos] = useState({ total: 0, items: [] });
  const [cargando, setCargando] = useState(true);
  const [exportando, setExportando] = useState(false);
  const [error, setError] = useState(null);
  const [seleccionado, setSeleccionado] = useState(null);

  useEffect(() => {
    const controlador = new AbortController();
    (async () => {
      setCargando(true);
      try {
        setDatos(await auditoriaService.eventos(aplicados, { limit: POR_PAGINA, offset: pagina * POR_PAGINA, signal: controlador.signal }));
        setError(null);
      } catch (e) {
        if (e.code !== 'ERR_CANCELED') setError(mensajeError(e, 'No se pudo cargar la bitácora'));
      } finally {
        if (!controlador.signal.aborted) setCargando(false);
      }
    })();
    return () => controlador.abort();
  }, [aplicados, pagina, version]);

  const cambiar = (campo) => (e) => setFiltros((f) => ({ ...f, [campo]: e.target.value }));
  const buscar = (e) => { e.preventDefault(); setPagina(0); setAplicados(filtros); };
  const limpiar = () => { setFiltros(FILTROS_VACIOS); setAplicados(FILTROS_VACIOS); setPagina(0); };

  const exportar = useCallback(async () => {
    setExportando(true);
    try { await auditoriaService.exportarCsv(aplicados); }
    catch (e) { setError(mensajeError(e, 'No se pudo exportar el archivo')); }
    finally { setExportando(false); }
  }, [aplicados]);

  const totalPaginas = Math.max(1, Math.ceil(datos.total / POR_PAGINA));
  const desdeN = datos.total === 0 ? 0 : pagina * POR_PAGINA + 1;
  const hastaN = Math.min(datos.total, (pagina + 1) * POR_PAGINA);
  const rangoInvalido = filtros.desde && filtros.hasta && filtros.desde > filtros.hasta;

  return (
    <section className="clinical-panel" aria-labelledby="titulo-tabla-aud">
      <div className="p-5 border-b border-slate-100 flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 id="titulo-tabla-aud" className="font-semibold text-slate-800">Registro de actividad</h2>
          <p className="text-xs text-slate-500 mt-1">Quién hizo qué y cuándo. Los datos personales de pacientes nunca se guardan aquí: solo identificadores.</p>
        </div>
        <button type="button" onClick={exportar} disabled={exportando || datos.total === 0} className="report-btn" title="Descarga un CSV con los filtros aplicados (máximo 5000 filas)">
          <Download className="w-4 h-4" aria-hidden="true" />{exportando ? 'Exportando…' : 'Exportar CSV'}
        </button>
      </div>

      <form onSubmit={buscar} className="aud-filtros" aria-label="Filtros de auditoría">
        <label className="report-campo report-campo-q">
          <span>Usuario o descripción</span>
          <div className="relative">
            <Search className="w-4 h-4 absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" aria-hidden="true" />
            <input type="search" value={filtros.q} onChange={cambiar('q')} maxLength={80} placeholder="Ej. Dr. García, descarga…" className="report-input report-input-icono" />
          </div>
        </label>
        <label className="report-campo"><span>Desde</span><input type="date" value={filtros.desde} onChange={cambiar('desde')} className="report-input" /></label>
        <label className="report-campo"><span>Hasta</span><input type="date" value={filtros.hasta} onChange={cambiar('hasta')} className="report-input" /></label>
        <label className="report-campo">
          <span>Acción</span>
          <select value={filtros.accion} onChange={cambiar('accion')} className="report-input">
            <option value="">Todas</option>
            {ACCIONES.map((a) => <option key={a.clave} value={a.clave}>{a.etiqueta}</option>)}
          </select>
        </label>
        <label className="report-campo">
          <span>Módulo</span>
          <select value={filtros.modulo} onChange={cambiar('modulo')} className="report-input">
            <option value="">Todos</option>
            {MODULOS.map((m) => <option key={m.clave} value={m.clave}>{m.etiqueta}</option>)}
          </select>
        </label>
        <label className="report-campo">
          <span>Resultado</span>
          <select value={filtros.exito} onChange={cambiar('exito')} className="report-input">
            <option value="">Todos</option><option value="ok">Correctos</option><option value="error">Rechazados</option>
          </select>
        </label>
        <div className="report-filtros-acciones">
          <button type="submit" className="report-btn report-btn-primario" disabled={rangoInvalido}>Aplicar</button>
          {(hayFiltros(filtros) || hayFiltros(aplicados)) && (
            <button type="button" onClick={limpiar} className="report-btn"><X className="w-4 h-4" aria-hidden="true" />Limpiar</button>
          )}
        </div>
        {rangoInvalido && <p className="text-xs text-rose-700 col-span-full" role="alert">La fecha inicial no puede ser posterior a la final.</p>}
      </form>

      {error && <div className="px-5 pb-4"><Alerta onClose={() => setError(null)}>{error}</Alerta></div>}

      <div className="w-full overflow-x-auto" aria-busy={cargando}>
        <table className="report-tabla">
          <caption className="sr-only">Eventos de auditoría, más recientes primero</caption>
          <thead>
            <tr>
              <th scope="col">Fecha</th><th scope="col">Usuario</th><th scope="col">Acción</th><th scope="col">Qué ocurrió</th>
              <th scope="col">Registro</th><th scope="col">Resultado</th><th scope="col">Huella</th><th scope="col"><span className="sr-only">Detalle</span></th>
            </tr>
          </thead>
          <tbody>
            {cargando && datos.items.length === 0 ? (
              <tr><td colSpan={8}><Cargando texto="Cargando bitácora..." /></td></tr>
            ) : datos.items.length === 0 ? (
              <tr><td colSpan={8} className="p-10 text-center text-slate-500">No hay eventos con estos filtros.</td></tr>
            ) : datos.items.map((e) => (
              <tr key={e.id} className={cargando ? 'opacity-60' : ''}>
                <td className="whitespace-nowrap tabular-nums">{fechaHora(e.fecha)}</td>
                <td>{e.usuario ? <><span className="block font-medium text-slate-800">{e.usuario}</span><span className="text-xs text-slate-500">{e.rol === 'admin' ? 'Administrador' : 'Personal de salud'}</span></> : <span className="text-slate-400">Sin sesión</span>}</td>
                <td><span className={`px-2.5 py-1 rounded-full text-xs font-semibold whitespace-nowrap ${claseAccion(e.accion)}`}>{etiquetaAccion(e.accion)}</span></td>
                <td className="max-w-[280px]"><span className="block truncate" title={e.descripcion}>{e.descripcion}</span><span className="text-xs text-slate-500">{etiquetaModulo(e.modulo)}</span></td>
                <td className="whitespace-nowrap">{objetoEvento(e)}</td>
                <td className="whitespace-nowrap"><span className={e.exito ? 'text-emerald-700' : 'text-rose-700 font-medium'}>{e.exito ? 'Correcto' : 'Rechazado'}</span><span className="block text-xs text-slate-500">{estadoLegible(e.codigo_estado)}</span></td>
                <td className="font-mono text-xs text-slate-500" title={e.hash}>{abreviarHash(e.hash)}</td>
                <td><button type="button" className="seg-accion" onClick={() => setSeleccionado(e)} aria-label={`Ver detalle del evento ${e.id}`} title="Ver detalle"><Eye className="w-4 h-4" aria-hidden="true" /></button></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className="px-5 py-4 border-t border-slate-100 flex flex-wrap items-center justify-between gap-3 text-xs text-slate-600">
        <span aria-live="polite">{datos.total === 0 ? 'Sin resultados' : `Mostrando ${miles(desdeN)}–${miles(hastaN)} de ${miles(datos.total)}`}</span>
        <div className="flex items-center gap-2">
          <button type="button" className="report-btn" onClick={() => setPagina((p) => Math.max(0, p - 1))} disabled={pagina === 0 || cargando} aria-label="Página anterior"><ChevronLeft className="w-4 h-4" aria-hidden="true" /></button>
          <span className="tabular-nums">Página {pagina + 1} de {totalPaginas}</span>
          <button type="button" className="report-btn" onClick={() => setPagina((p) => Math.min(totalPaginas - 1, p + 1))} disabled={pagina + 1 >= totalPaginas || cargando} aria-label="Página siguiente"><ChevronRight className="w-4 h-4" aria-hidden="true" /></button>
        </div>
      </div>

      <ModalEvento evento={seleccionado} onClose={() => setSeleccionado(null)} />
    </section>
  );
}
