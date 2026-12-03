import { X } from 'lucide-react';
import { useDialogoAccesible } from '../../hooks/useDialogoAccesible';
import { claseAccion, estadoLegible, etiquetaAccion, etiquetaModulo, fechaHora, navegadorLegible, objetoEvento } from '../../utils/auditoria';

/** Detalle completo de un evento (solo lectura). `evento` null → no se muestra. */
export default function ModalEvento({ evento, onClose }) {
  if (!evento) return null;
  return <Detalle evento={evento} onClose={onClose} />;
}

function Fila({ etiqueta, children, mono }) {
  return (
    <div className="grid grid-cols-3 gap-3 py-2.5 border-b border-slate-100 last:border-0">
      <dt className="text-xs text-slate-500 pt-0.5">{etiqueta}</dt>
      <dd className={`col-span-2 text-sm text-slate-800 break-words ${mono ? 'font-mono text-xs' : ''}`}>{children ?? '—'}</dd>
    </div>
  );
}

function Detalle({ evento: e, onClose }) {
  const { propsContenedor, alClicFondo } = useDialogoAccesible({ abierto: true, onClose });
  return (
    <div className="fixed inset-0 bg-slate-900/50 backdrop-blur-xs flex items-center justify-center p-4 z-[60]" onClick={alClicFondo}>
      <div {...propsContenedor} aria-labelledby="titulo-evento" onClick={(ev) => ev.stopPropagation()}
        className="bg-white rounded-2xl w-full max-w-lg max-h-[90vh] overflow-y-auto shadow-2xl border border-slate-100">
        <div className="p-6">
          <div className="flex items-start justify-between gap-3">
            <div>
              <p className="text-xs text-slate-500">Evento #{e.id}</p>
              <h2 id="titulo-evento" className="text-lg font-bold text-slate-800">{e.descripcion}</h2>
            </div>
            <button type="button" onClick={onClose} aria-label="Cerrar" className="seg-accion shrink-0"><X className="w-4 h-4" aria-hidden="true" /></button>
          </div>
          <dl className="mt-4">
            <Fila etiqueta="Fecha y hora">{fechaHora(e.fecha)}</Fila>
            <Fila etiqueta="Usuario">{e.usuario ? `${e.usuario}${e.rol ? ` (${e.rol === 'admin' ? 'administrador' : 'personal de salud'})` : ''}` : 'Sin sesión'}</Fila>
            <Fila etiqueta="Acción"><span className={`px-2.5 py-1 rounded-full text-xs font-semibold ${claseAccion(e.accion)}`}>{etiquetaAccion(e.accion)}</span></Fila>
            <Fila etiqueta="Módulo">{etiquetaModulo(e.modulo)}</Fila>
            <Fila etiqueta="Registro afectado">{objetoEvento(e)}</Fila>
            <Fila etiqueta="Resultado">
              <span className={e.exito ? 'text-emerald-700' : 'text-rose-700 font-medium'}>{e.exito ? 'Correcto' : 'Rechazado'} · {estadoLegible(e.codigo_estado)}</span>
            </Fila>
            <Fila etiqueta="Petición" mono>{e.metodo} {e.ruta}</Fila>
            <Fila etiqueta="Dirección IP" mono>{e.ip}</Fila>
            <Fila etiqueta="Navegador">{navegadorLegible(e.user_agent)}</Fila>
            {e.detalle && <Fila etiqueta="Detalle">{e.detalle}</Fila>}
            <Fila etiqueta="Huella (SHA-256)" mono>{e.hash}</Fila>
            <Fila etiqueta="Huella anterior" mono>{e.hash_previo ?? 'Primer registro de la cadena'}</Fila>
          </dl>
          <p className="text-xs text-slate-500 mt-4">Este registro es de solo lectura. Si alguien lo modifica en la base de datos, «Verificar integridad» lo detecta.</p>
        </div>
      </div>
    </div>
  );
}
