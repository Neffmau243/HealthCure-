import { useEffect, useState } from 'react';
import { ArrowRight, ScrollText, ShieldAlert, ShieldCheck, UserX, Users } from 'lucide-react';
import { useNavigate } from 'react-router-dom';
import PageHeader from '../components/ui/PageHeader';
import { Alerta, Cargando } from '../components/ui/Feedback';
import TarjetaKpi from '../components/reportes/TarjetaKpi';
import PanelTendencia from '../components/reportes/PanelTendencia';
import { usuariosService } from '../services/usuarios';
import { auditoriaService } from '../services/auditoria';
import { mensajeError } from '../services/api';
import { miles } from '../utils/reportes';
import { resumenUsuarios } from '../utils/inicioAdmin';

/** Inicio del administrador: cuentas, seguridad y tendencia agregada. Sin datos clínicos individuales. */
export default function InicioAdminPage() {
  const navigate = useNavigate();
  const [usuarios, setUsuarios] = useState(null);
  const [seguridad, setSeguridad] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    const controlador = new AbortController();
    Promise.all([usuariosService.listar(), auditoriaService.resumen(7, { signal: controlador.signal })])
      .then(([u, a]) => { setUsuarios(resumenUsuarios(u)); setSeguridad(a); })
      .catch((e) => { if (e.code !== 'ERR_CANCELED') setError(mensajeError(e, 'No se pudo cargar el panel')); });
    return () => controlador.abort();
  }, []);

  const accesos = [
    ['Gestión de usuarios', 'Altas, roles, activación y desactivación de cuentas', '/dashboard/usuarios'],
    ['Auditoría y trazabilidad', 'Quién hizo qué y cuándo; verificar integridad', '/dashboard/auditoria'],
    ['Reportes y análisis', 'Tendencias agregadas y exportación anonimizada', '/dashboard/reportes'],
  ];

  return (
    <div className="space-y-6">
      <PageHeader title="Panel de administración" description="Cuentas del personal, seguridad del sistema y tendencia general. La atención clínica la realiza el personal de salud." />
      {error && <Alerta onClose={() => setError(null)}>{error}</Alerta>}

      {!usuarios || !seguridad ? (
        !error && <Cargando texto="Cargando panel..." />
      ) : (
        <>
          <div className="aud-kpis" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(210px, 1fr))' }}>
            <TarjetaKpi titulo="Personal de salud activo" valor={miles(usuarios.saludActivos)} detalle={`${miles(usuarios.administradores)} administradores`} icono={Users} />
            <TarjetaKpi titulo="Cuentas desactivadas" valor={miles(usuarios.inactivos)} detalle="no pueden iniciar sesión" icono={UserX} tono="text-slate-700 bg-slate-100" />
            <TarjetaKpi titulo="Accesos fallidos (7 días)" valor={miles(seguridad.accesos_fallidos)} detalle="intentos de inicio de sesión rechazados" icono={ShieldAlert} tono="text-rose-700 bg-rose-50" />
            <TarjetaKpi titulo="Acciones rechazadas (7 días)" valor={miles(seguridad.acciones_rechazadas)} detalle={`de ${miles(seguridad.total_eventos)} eventos registrados`} icono={ShieldCheck} tono="text-amber-700 bg-amber-50" />
          </div>
          {usuarios.sinAdminActivo && (
            <Alerta>No hay ningún administrador activo. Reactiva una cuenta de administrador desde el servidor.</Alerta>
          )}
        </>
      )}

      <section aria-labelledby="t-accesos" className="clinical-panel p-5">
        <h2 id="t-accesos" className="font-semibold text-slate-800 mb-3 flex items-center gap-2"><ScrollText className="w-4 h-4 text-slate-500" aria-hidden="true" />Accesos rápidos</h2>
        <div className="grid gap-3 md:grid-cols-3">
          {accesos.map(([titulo, detalle, ruta]) => (
            <button key={ruta} type="button" onClick={() => navigate(ruta)}
              className="flex items-center justify-between gap-4 text-left rounded-xl border border-slate-200 px-4 py-3 hover:bg-slate-50 hover:border-slate-300 transition-colors">
              <div><span className="block text-sm font-medium text-slate-800">{titulo}</span><small className="block text-xs text-slate-500 mt-1 leading-relaxed">{detalle}</small></div>
              <ArrowRight className="w-4 h-4 shrink-0 text-slate-500" aria-hidden="true" />
            </button>
          ))}
        </div>
      </section>

      <PanelTendencia />
    </div>
  );
}
