import { BANDAS } from '../../utils/reportes';
import { LIMITES_BANDAS, coordenadasEvolucion, descripcionPunto, fechaLarga, tendenciaInfo } from '../../utils/seguimiento';

// Índice del modelo (0-100) en cada evaluación. Las franjas de fondo marcan las bandas
// bajo (<30), moderado (30-60) y alto (>60); el eje es fijo para poder comparar pacientes.
const W = 640;
const H = 230;
const M = { arriba: 14, derecha: 16, abajo: 30, izquierda: 38 };
const color = (banda) => BANDAS.find((b) => b.clave === banda)?.color ?? '#536577';

export default function GraficoEvolucion({ puntos, tendencia }) {
  if (!puntos.length) return null;
  // Sangría lateral para que el primer y el último punto no se pegue a los ejes.
  const pts = coordenadasEvolucion(puntos, W, H, { ...M, izquierda: M.izquierda + 20, derecha: M.derecha + 20 });
  const y = (v) => M.arriba + (H - M.arriba - M.abajo) * (1 - v / 100);
  const linea = pts.map((p) => `${p.x},${p.y}`).join(' ');
  const trazo = tendenciaInfo(tendencia).color;
  const mostrarFecha = (i) => pts.length <= 6 || i === 0 || i === pts.length - 1 || i % Math.ceil(pts.length / 5) === 0;

  return (
    <figure>
      <svg viewBox={`0 0 ${W} ${H}`} role="img" className="w-full h-auto" style={{ maxHeight: 260 }}
        aria-label={`Evolución del índice del modelo en ${pts.length} evaluaciones`}>
        {/* Franjas de las bandas */}
        <rect x={M.izquierda} width={W - M.izquierda - M.derecha} y={y(100)} height={y(LIMITES_BANDAS.alto) - y(100)} fill="#c53030" opacity="0.07" />
        <rect x={M.izquierda} width={W - M.izquierda - M.derecha} y={y(LIMITES_BANDAS.alto)} height={y(LIMITES_BANDAS.moderado) - y(LIMITES_BANDAS.alto)} fill="#d69e2e" opacity="0.09" />
        <rect x={M.izquierda} width={W - M.izquierda - M.derecha} y={y(LIMITES_BANDAS.moderado)} height={y(0) - y(LIMITES_BANDAS.moderado)} fill="#2f855a" opacity="0.07" />
        {[0, 30, 60, 100].map((v) => (
          <g key={v}>
            <line x1={M.izquierda} x2={W - M.derecha} y1={y(v)} y2={y(v)} stroke="#dce5eb" strokeWidth="1" />
            <text x={M.izquierda - 8} y={y(v) + 4} textAnchor="end" fontSize="11" fill="#536577">{v}</text>
          </g>
        ))}
        {pts.length > 1 && <polyline points={linea} fill="none" stroke={trazo} strokeWidth="2.5" strokeLinejoin="round" strokeLinecap="round" />}
        {pts.map((p, i) => (
          <g key={p.evaluacion_id}>
            <circle cx={p.x} cy={p.y} r="6" fill="#fff" stroke={color(p.banda)} strokeWidth="3">
              <title>{descripcionPunto(p)}</title>
            </circle>
            <text x={p.x} y={p.y - 12} textAnchor="middle" fontSize="11" fontWeight="600" fill="#17324c">{p.indice}</text>
            {mostrarFecha(i) && (
              <text x={p.x} y={H - 10} textAnchor="middle" fontSize="10.5" fill="#536577">{fechaLarga(p.fecha).slice(0, 5)}</text>
            )}
          </g>
        ))}
      </svg>
      <div className="report-legend" aria-hidden="true">
        {BANDAS.map((b) => <span key={b.clave}><i style={{ background: b.color }} />{b.etiqueta}</span>)}
        <span className="text-slate-400">· Índice del modelo (0-100), no es una probabilidad de enfermedad</span>
      </div>
      <figcaption className="sr-only">
        <table>
          <caption>Índice del modelo por evaluación</caption>
          <thead><tr><th>Fecha</th><th>Índice</th><th>Banda</th></tr></thead>
          <tbody>{pts.map((p) => <tr key={p.evaluacion_id}><td>{fechaLarga(p.fecha)}</td><td>{p.indice}</td><td>{p.banda}</td></tr>)}</tbody>
        </table>
      </figcaption>
    </figure>
  );
}
