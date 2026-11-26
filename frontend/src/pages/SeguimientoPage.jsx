import { useCallback, useEffect, useState } from 'react';
import {
  AlertTriangle, CalendarCheck, CalendarClock, CalendarPlus, Check, ChevronLeft, ChevronRight,
  LineChart, Search, TrendingUp, UserX, X, CalendarDays,
} from 'lucide-react';
import PageHeader from '../components/ui/PageHeader';
import { Alerta, Cargando, Vacio } from '../components/ui/Feedback';
import TarjetaKpi from '../components/reportes/TarjetaKpi';
import ModalControl from '../components/seguimiento/ModalControl';
import ModalAccion from '../components/seguimiento/ModalAccion';
import ModalEvolucion from '../components/seguimiento/ModalEvolucion';
import { seguimientoService } from '../services/seguimiento';
import { mensajeError } from '../services/api';
import { clasesClasificacion } from '../utils/triaje';
import { miles } from '../utils/reportes';
import {
  CATEGORIAS, claseCategoria, conSigno, fechaLarga, textoCumplimiento, textoPlazo,
} from '../utils/seguimiento';

const POR_PAGINA = 10;

const Banda = ({ banda }) => (
  <span className={`px-2.5 py-1 rounded-full text-xs font-semibold capitalize ${clasesClasificacion(banda)}`}>{banda}</span>
);

const Paciente = ({ nombre, documento, detalle }) => (
  <>
    <span className="block font-medium text-slate-800">{nombre}</span>
    <span className="text-xs text-slate-500 tabular-nums">DNI {documento}{detalle ? ` · ${detalle}` : ''}</span>
  </>
);

function BotonIcono({ icono: Icono, etiqueta, onClick, tono = '' }) {
  return (
    <button type="button" onClick={onClick} aria-label={etiqueta} title={etiqueta} className={`seg-accion ${tono}`}>
      <Icono className="w-4 h-4" aria-hidden="true" />
    </button>
  );
}

export default function SeguimientoPage() {
  const [vista, setVista] = useState('cola');
  const [categoria, setCategoria] = useState('');
  const [busqueda, setBusqueda] = useState('');
  const [q, setQ] = useState('');                 // búsqueda ya "estabilizada" (debounce)
  const [pagina, setPagina] = useState(0);
  const [version, setVersion] = useState(0);

  const [indicadores, setIndicadores] = useState(null);
  const [cola, setCola] = useState(null);
  const [brechas, setBrechas] = useState(null);
  const [deterioro, setDeterioro] = useState(null);
  const [cargando, setCargando] = useState(true);
  const [error, setError] = useState(null);
  const [aviso, setAviso] = useState(null);

  const [programar, setProgramar] = useState({ abierto: false, paciente: null });
  const [accion, setAccion] = useState({ tipo: null, control: null });
  const [evolucionId, setEvolucionId] = useState(null);

  // Espera a que el usuario termine de escribir antes de consultar.
  useEffect(() => {
    const t = setTimeout(() => { setQ(busqueda.trim()); setPagina(0); }, 350);
    return () => clearTimeout(t);
  }, [busqueda]);

  // Indicadores, brechas y deterioro: no dependen de los filtros de la cola.
  useEffect(() => {
    const controlador = new AbortController();
    const { signal } = controlador;
    Promise.all([
      seguimientoService.indicadores(90, { signal }),
      seguimientoService.brechas({}, { signal }),
      seguimientoService.deterioro(30, { signal }),
    ]).then(([ind, br, det]) => { setIndicadores(ind); setBrechas(br); setDeterioro(det); setError(null); })
      .catch((e) => { if (e.code !== 'ERR_CANCELED') setError(mensajeError(e, 'No se pudo cargar el seguimiento')); });
    return () => controlador.abort();
  }, [version]);

  // La cola sí depende de la categoría, la búsqueda y la página.
  useEffect(() => {
    const controlador = new AbortController();
    (async () => {
      setCargando(true);
      try {
        setCola(await seguimientoService.cola({ categoria, q }, { limit: POR_PAGINA, offset: pagina * POR_PAGINA, signal: controlador.signal }));
        setError(null);
      } catch (e) {
        if (e.code !== 'ERR_CANCELED') setError(mensajeError(e, 'No se pudo cargar la cola de seguimiento'));
      } finally {
        if (!controlador.signal.aborted) setCargando(false);
      }
    })();
    return () => controlador.abort();
  }, [categoria, q, pagina, version]);

  const refrescar = useCallback(() => setVersion((v) => v + 1), []);
  const resumen = cola?.resumen;
  const totalPaginas = Math.max(1, Math.ceil((cola?.total ?? 0) / POR_PAGINA));

  const alCrear = () => { setProgramar({ abierto: false, paciente: null }); setAviso('Control programado correctamente.'); refrescar(); };
  const alAccion = (tipo) => {
    setAccion({ tipo: null, control: null });
    setAviso({ completar: 'Control marcado como realizado.', cancelar: 'Control cancelado.', reprogramar: 'Control reprogramado.' }[tipo]);
    refrescar();
  };
  const abrirPrograma = (p) => setProgramar({ abierto: true, paciente: p ? { id: p.paciente_id, paciente: p.paciente, documento: p.documento } : null });

  return (
    <div className="space-y-6">
      <PageHeader title="Seguimiento de pacientes" description="Quién debe volver, quién se atrasó y quién empeoró: la continuidad del cuidado después de cada evaluación y atención.">
        <button type="button" className="report-btn report-btn-primario" onClick={() => abrirPrograma(null)}>
          <CalendarPlus className="w-4 h-4" aria-hidden="true" />Programar control
        </button>
      </PageHeader>

      {error && <Alerta onClose={() => setError(null)}>{error}</Alerta>}
      {aviso && <Alerta tipo="exito" onClose={() => setAviso(null)}>{aviso}</Alerta>}

      <div className="report-kpis">
        <TarjetaKpi titulo="Controles vencidos" valor={miles(resumen?.vencidos ?? 0)} detalle="pasó la fecha y no se hicieron" icono={AlertTriangle} tono="text-rose-700 bg-rose-50" />
        <TarjetaKpi titulo="Para hoy" valor={miles(resumen?.hoy ?? 0)} detalle={`${miles(resumen?.semana ?? 0)} más esta semana`} icono={CalendarClock} tono="text-amber-700 bg-amber-50" />
        <TarjetaKpi titulo="Alto riesgo sin control" valor={miles(indicadores?.pacientes_alto_sin_control ?? 0)} detalle="banda alta sin seguimiento" icono={UserX} tono="text-rose-700 bg-rose-50" />
        <TarjetaKpi titulo="Con deterioro (30 días)" valor={miles(deterioro?.total ?? 0)} detalle="subieron de banda o de índice" icono={TrendingUp} tono="text-indigo-700 bg-indigo-50" />
        <TarjetaKpi titulo="Cumplimiento (90 días)" valor={textoCumplimiento(indicadores)}
          detalle={indicadores?.programados_en_periodo ? `${indicadores.realizados_en_periodo} de ${indicadores.programados_en_periodo} controles · atraso medio ${indicadores.atraso_promedio_dias} d` : 'sin controles exigibles aún'}
          icono={CalendarCheck} tono="text-emerald-700 bg-emerald-50" />
      </div>

      <section className="clinical-panel" aria-label="Seguimiento">
        <div className="p-4 border-b border-slate-100 flex flex-wrap items-center gap-3">
          <div role="tablist" aria-label="Vista de seguimiento" className="report-segmentado">
            {[
              ['cola', 'Cola de prioridad', resumen?.total],
              ['brechas', 'Sin seguimiento', brechas?.total],
              ['deterioro', 'Deterioro', deterioro?.total],
            ].map(([clave, etiqueta, n]) => (
              <button key={clave} type="button" role="tab" aria-selected={vista === clave} aria-checked={undefined}
                data-activo={vista === clave} onClick={() => setVista(clave)}>
                {etiqueta}{n != null && <span className="seg-contador">{n}</span>}
              </button>
            ))}
          </div>
        </div>

        {vista === 'cola' && (
          <>
            <div className="p-4 flex flex-wrap items-center gap-3 border-b border-slate-100">
              <div className="flex flex-wrap gap-2" role="group" aria-label="Filtrar por urgencia">
                <button type="button" className="seg-chip" aria-pressed={categoria === ''} onClick={() => { setCategoria(''); setPagina(0); }}>
                  Todos<span className="seg-contador">{resumen?.total ?? 0}</span>
                </button>
                {CATEGORIAS.map((c) => (
                  <button key={c.clave} type="button" className="seg-chip" aria-pressed={categoria === c.clave} onClick={() => { setCategoria(c.clave); setPagina(0); }}>
                    {c.etiqueta}<span className="seg-contador">{resumen ? resumen[{ vencido: 'vencidos', hoy: 'hoy', semana: 'semana', proximo: 'proximos' }[c.clave]] : 0}</span>
                  </button>
                ))}
              </div>
              <label className="relative ml-auto w-full sm:w-64">
                <span className="sr-only">Buscar por nombre o documento</span>
                <Search className="w-4 h-4 absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" aria-hidden="true" />
                <input type="search" value={busqueda} onChange={(e) => setBusqueda(e.target.value)} maxLength={80}
                  placeholder="Nombre o DNI" className="report-input report-input-icono" />
              </label>
            </div>

            <div className="w-full overflow-x-auto" aria-busy={cargando}>
              <table className="report-tabla">
                <caption className="sr-only">Controles pendientes ordenados por urgencia</caption>
                <thead><tr>
                  <th scope="col">Paciente</th><th scope="col">Banda del modelo</th><th scope="col">Control</th>
                  <th scope="col">Plazo</th><th scope="col">Responsable</th><th scope="col" className="text-right">Acciones</th>
                </tr></thead>
                <tbody>
                  {!cola ? (
                    <tr><td colSpan={6}><Cargando texto="Cargando seguimiento..." /></td></tr>
                  ) : cola.items.length === 0 ? (
                    <tr><td colSpan={6}><Vacio titulo={q || categoria ? 'Sin resultados con estos filtros' : 'No hay controles pendientes'}
                      detalle={q || categoria ? 'Prueba con otra búsqueda o quita el filtro.' : 'Programa un control desde una evaluación o con el botón de arriba.'} icono={CalendarDays} /></td></tr>
                  ) : cola.items.map((i) => (
                    <tr key={i.control_id} className={cargando ? 'opacity-60' : ''}>
                      <td><Paciente nombre={i.paciente} documento={i.documento} detalle={[i.edad != null && `${i.edad} años`, i.distrito].filter(Boolean).join(' · ')} /></td>
                      <td>{i.banda ? <div className="flex items-center gap-2"><Banda banda={i.banda} />{i.indice != null && <span className="text-xs text-slate-500 tabular-nums">{i.indice}</span>}</div> : <span className="text-slate-400">Sin evaluar</span>}</td>
                      <td><span className="block text-slate-800">{i.motivo}</span><span className="text-xs text-slate-500 tabular-nums">{fechaLarga(i.fecha_programada)}</span></td>
                      <td><span className={`px-2.5 py-1 rounded-full text-xs font-semibold whitespace-nowrap ${claseCategoria(i.categoria)}`}>{textoPlazo(i.categoria, i.dias)}</span></td>
                      <td className="text-xs text-slate-600">{i.responsable ?? '—'}</td>
                      <td>
                        <div className="flex justify-end gap-1.5">
                          <BotonIcono icono={Check} etiqueta="Marcar como realizado" tono="seg-accion-ok" onClick={() => setAccion({ tipo: 'completar', control: i })} />
                          <BotonIcono icono={CalendarClock} etiqueta="Reprogramar" onClick={() => setAccion({ tipo: 'reprogramar', control: i })} />
                          <BotonIcono icono={X} etiqueta="Cancelar control" tono="seg-accion-peligro" onClick={() => setAccion({ tipo: 'cancelar', control: i })} />
                          <BotonIcono icono={LineChart} etiqueta="Ver evolución del paciente" onClick={() => setEvolucionId(i.paciente_id)} />
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            {cola && cola.total > 0 && (
              <div className="px-5 py-4 border-t border-slate-100 flex flex-wrap items-center justify-between gap-3 text-xs text-slate-600">
                <span aria-live="polite">Mostrando {miles(pagina * POR_PAGINA + 1)}–{miles(Math.min(cola.total, (pagina + 1) * POR_PAGINA))} de {miles(cola.total)}</span>
                <div className="flex items-center gap-2">
                  <button type="button" className="report-btn" onClick={() => setPagina((p) => Math.max(0, p - 1))} disabled={pagina === 0 || cargando} aria-label="Página anterior"><ChevronLeft className="w-4 h-4" aria-hidden="true" /></button>
                  <span className="tabular-nums">Página {pagina + 1} de {totalPaginas}</span>
                  <button type="button" className="report-btn" onClick={() => setPagina((p) => Math.min(totalPaginas - 1, p + 1))} disabled={pagina + 1 >= totalPaginas || cargando} aria-label="Página siguiente"><ChevronRight className="w-4 h-4" aria-hidden="true" /></button>
                </div>
              </div>
            )}
          </>
        )}

        {vista === 'brechas' && (
          <div className="w-full overflow-x-auto">
            <p className="px-5 pt-4 text-xs text-slate-500">Pacientes cuya última evaluación quedó en banda alta y que no tienen ningún control pendiente.</p>
            <table className="report-tabla">
              <caption className="sr-only">Pacientes de banda alta sin control programado</caption>
              <thead><tr>
                <th scope="col">Paciente</th><th scope="col">Banda del modelo</th><th scope="col">Última evaluación</th>
                <th scope="col">Plazo sugerido</th><th scope="col" className="text-right">Acciones</th>
              </tr></thead>
              <tbody>
                {!brechas ? <tr><td colSpan={5}><Cargando /></td></tr>
                  : brechas.items.length === 0 ? <tr><td colSpan={5}><Vacio titulo="Todos tienen seguimiento" detalle="Ningún paciente de banda alta está sin control." icono={CalendarCheck} /></td></tr>
                  : brechas.items.map((b) => (
                    <tr key={b.paciente_id}>
                      <td><Paciente nombre={b.paciente} documento={b.documento} detalle={[b.edad != null && `${b.edad} años`, b.distrito].filter(Boolean).join(' · ')} /></td>
                      <td><div className="flex items-center gap-2"><Banda banda={b.banda} /><span className="text-xs text-slate-500 tabular-nums">{b.indice}</span></div></td>
                      <td className="tabular-nums">{fechaLarga(b.fecha_evaluacion)}<span className="block text-xs text-slate-500">hace {b.dias_desde_evaluacion} {b.dias_desde_evaluacion === 1 ? 'día' : 'días'}</span></td>
                      <td>{b.plazo_sugerido_dias} días</td>
                      <td><div className="flex justify-end gap-1.5">
                        <button type="button" className="report-btn" onClick={() => abrirPrograma(b)}><CalendarPlus className="w-4 h-4" aria-hidden="true" />Programar</button>
                        <BotonIcono icono={LineChart} etiqueta="Ver evolución del paciente" onClick={() => setEvolucionId(b.paciente_id)} />
                      </div></td>
                    </tr>
                  ))}
              </tbody>
            </table>
          </div>
        )}

        {vista === 'deterioro' && (
          <div className="w-full overflow-x-auto">
            <p className="px-5 pt-4 text-xs text-slate-500">Última evaluación (últimos 30 días) que subió de banda o aumentó el índice 10 puntos o más respecto a la anterior.</p>
            <table className="report-tabla">
              <caption className="sr-only">Pacientes con deterioro entre evaluaciones</caption>
              <thead><tr>
                <th scope="col">Paciente</th><th scope="col">Banda</th><th scope="col">Índice</th>
                <th scope="col">Motivo</th><th scope="col">Seguimiento</th><th scope="col" className="text-right">Acciones</th>
              </tr></thead>
              <tbody>
                {!deterioro ? <tr><td colSpan={6}><Cargando /></td></tr>
                  : deterioro.items.length === 0 ? <tr><td colSpan={6}><Vacio titulo="Sin deterioros recientes" detalle="Nadie empeoró entre sus dos últimas evaluaciones." icono={TrendingUp} /></td></tr>
                  : deterioro.items.map((d) => (
                    <tr key={d.paciente_id}>
                      <td><Paciente nombre={d.paciente} documento={d.documento} detalle={d.distrito} /></td>
                      <td><div className="flex items-center gap-1.5"><Banda banda={d.banda_anterior} /><span aria-hidden="true">→</span><Banda banda={d.banda_actual} /></div></td>
                      <td className="tabular-nums">{d.indice_anterior} → <strong>{d.indice_actual}</strong> <span className="text-rose-700 text-xs">({conSigno(d.cambio)})</span></td>
                      <td className="text-xs text-slate-700">{d.motivo}<span className="block text-slate-400 tabular-nums">{fechaLarga(d.fecha)}</span></td>
                      <td>{d.tiene_control_pendiente
                        ? <span className="px-2.5 py-1 rounded-full text-xs font-semibold bg-emerald-100 text-emerald-800">Con control</span>
                        : <span className="px-2.5 py-1 rounded-full text-xs font-semibold bg-rose-100 text-rose-800">Sin control</span>}</td>
                      <td><div className="flex justify-end gap-1.5">
                        {!d.tiene_control_pendiente && (
                          <button type="button" className="report-btn" onClick={() => abrirPrograma(d)}><CalendarPlus className="w-4 h-4" aria-hidden="true" />Programar</button>
                        )}
                        <BotonIcono icono={LineChart} etiqueta="Ver evolución del paciente" onClick={() => setEvolucionId(d.paciente_id)} />
                      </div></td>
                    </tr>
                  ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      <ModalControl abierto={programar.abierto} paciente={programar.paciente}
        onClose={() => setProgramar({ abierto: false, paciente: null })} onCreado={alCrear} />
      <ModalAccion accion={accion.tipo} control={accion.control} onClose={() => setAccion({ tipo: null, control: null })} onHecho={alAccion} />
      <ModalEvolucion pacienteId={evolucionId} onClose={() => setEvolucionId(null)} onCambio={refrescar} />
    </div>
  );
}
