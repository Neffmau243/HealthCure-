import { useEffect, useState } from 'react';
import { Activity, Download, Eye, Pencil, RefreshCw, ShieldAlert, Users } from 'lucide-react';
import PageHeader from '../components/ui/PageHeader';
import { Alerta, Cargando } from '../components/ui/Feedback';
import TarjetaKpi from '../components/reportes/TarjetaKpi';
import BarrasHorizontales from '../components/reportes/BarrasHorizontales';
import GraficoActividad from '../components/auditoria/GraficoActividad';
import PanelIntegridad from '../components/auditoria/PanelIntegridad';
import TablaAuditoria from '../components/auditoria/TablaAuditoria';
import { auditoriaService } from '../services/auditoria';
import { mensajeError } from '../services/api';
import { etiquetaAccion, etiquetaModulo, tasaRechazo } from '../utils/auditoria';
import { PERIODOS, fechaCorta, miles } from '../utils/reportes';

export default function AuditoriaPage() {
  const [dias, setDias] = useState(30);
  const [datos, setDatos] = useState(null);
  const [cargando, setCargando] = useState(true);
  const [error, setError] = useState(null);
  const [version, setVersion] = useState(0);

  useEffect(() => {
    const controlador = new AbortController();
    (async () => {
      setCargando(true);
      try {
        setDatos(await auditoriaService.resumen(dias, { signal: controlador.signal }));
        setError(null);
      } catch (e) {
        if (e.code !== 'ERR_CANCELED') setError(mensajeError(e, 'No se pudo cargar el resumen de auditoría'));
      } finally {
        if (!controlador.signal.aborted) setCargando(false);
      }
    })();
    return () => controlador.abort();
  }, [dias, version]);

  return (
    <div className="space-y-6">
      <PageHeader title="Auditoría y trazabilidad" description="Registro con control de integridad de quién inició sesión, consultó, creó, editó, descargó o exportó información, y cuándo. Solo visible para administradores.">
        <div className="flex items-center gap-2">
          <div role="radiogroup" aria-label="Periodo del resumen" className="report-segmentado">
            {PERIODOS.map((p) => (
              <button key={p.dias} type="button" role="radio" aria-checked={dias === p.dias} onClick={() => setDias(p.dias)}>{p.etiqueta}</button>
            ))}
          </div>
          <button type="button" className="report-btn" onClick={() => setVersion((v) => v + 1)} disabled={cargando} aria-label="Actualizar datos" title="Actualizar datos">
            <RefreshCw className={`w-4 h-4 ${cargando ? 'animate-spin' : ''}`} aria-hidden="true" />
          </button>
        </div>
      </PageHeader>

      {error && <Alerta onClose={() => setError(null)}>{error}</Alerta>}

      <PanelIntegridad />

      {!datos ? (
        cargando && <Cargando texto="Cargando auditoría..." />
      ) : (
        <div aria-busy={cargando} className={cargando ? 'opacity-70 transition-opacity' : 'transition-opacity'}>
          <p className="text-xs text-slate-500 mb-3">Del {fechaCorta(datos.desde)} al {fechaCorta(datos.hasta)} · {datos.periodo_dias} días</p>

          <div className="aud-kpis">
            <TarjetaKpi titulo="Eventos registrados" valor={miles(datos.total_eventos)} detalle={`en los últimos ${datos.periodo_dias} días`} icono={Activity} />
            <TarjetaKpi titulo="Usuarios activos" valor={miles(datos.usuarios_activos)} detalle="con sesión en el periodo" icono={Users} tono="text-indigo-700 bg-indigo-50" />
            <TarjetaKpi titulo="Consultas clínicas" valor={miles(datos.consultas_clinicas)} detalle="accesos a datos de pacientes" icono={Eye} tono="text-slate-700 bg-slate-100" />
            <TarjetaKpi titulo="Cambios de datos" valor={miles(datos.cambios_de_datos)} detalle="altas, ediciones y bajas" icono={Pencil} tono="text-amber-700 bg-amber-50" />
            <TarjetaKpi titulo="Descargas y exportaciones" valor={miles(datos.descargas_exportaciones)} detalle="FUA y archivos CSV" icono={Download} tono="text-emerald-700 bg-emerald-50" />
            <TarjetaKpi titulo="Rechazados" valor={miles(datos.acciones_rechazadas)} detalle={`${miles(datos.accesos_fallidos)} accesos fallidos · ${tasaRechazo(datos.acciones_rechazadas, datos.total_eventos)} %`} icono={ShieldAlert} tono="text-rose-700 bg-rose-50" />
          </div>

          <div className="report-grid mt-6">
            <section className="clinical-panel p-5 report-span-2" aria-labelledby="t-actividad">
              <h2 id="t-actividad" className="font-semibold text-slate-800">Actividad por día</h2>
              <p className="text-xs text-slate-500 mt-1 mb-4">Una barra roja que crece sin explicación suele indicar intentos de acceso no autorizados.</p>
              <GraficoActividad serie={datos.serie_diaria} />
            </section>
            <section className="clinical-panel p-5" aria-labelledby="t-acciones">
              <h2 id="t-acciones" className="font-semibold text-slate-800">Por tipo de acción</h2>
              <p className="text-xs text-slate-500 mt-1 mb-4">Qué se hizo en el sistema.</p>
              <BarrasHorizontales items={datos.por_accion.map((a) => ({ id: a.clave, etiqueta: etiquetaAccion(a.clave), valor: a.total }))} />
            </section>
            <section className="clinical-panel p-5 report-span-2" aria-labelledby="t-usuarios">
              <h2 id="t-usuarios" className="font-semibold text-slate-800">Usuarios con más actividad</h2>
              <p className="text-xs text-slate-500 mt-1 mb-4">Los 10 usuarios con más eventos registrados en el periodo.</p>
              <BarrasHorizontales color="#5a6fa8" items={datos.por_usuario.map((u) => ({ id: u.clave, etiqueta: u.clave, valor: u.total }))} />
            </section>
            <section className="clinical-panel p-5" aria-labelledby="t-modulos">
              <h2 id="t-modulos" className="font-semibold text-slate-800">Por módulo</h2>
              <p className="text-xs text-slate-500 mt-1 mb-4">Dónde se concentra la actividad.</p>
              <BarrasHorizontales color="#2f855a" items={datos.por_modulo.map((m) => ({ id: m.clave, etiqueta: etiquetaModulo(m.clave), valor: m.total }))} />
            </section>
          </div>
        </div>
      )}

      <TablaAuditoria version={version} />
    </div>
  );
}
