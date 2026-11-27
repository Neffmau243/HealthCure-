import { escalaEje, fechaCorta, indicesEtiquetas } from '../../utils/reportes';

// Columnas por día: eventos correctos (azul) + rechazados (rojo) apilados.
const W = 640;
const H = 250;
const M = { arriba: 12, derecha: 8, abajo: 28, izquierda: 34 };
const COLOR_OK = '#2b6f8a';
const COLOR_FALLO = '#c53030';

export default function GraficoActividad({ serie }) {
  const { max, marcas } = escalaEje(Math.max(0, ...serie.map((p) => p.total)));
  const areaW = W - M.izquierda - M.derecha;
  const areaH = H - M.arriba - M.abajo;
  const paso = areaW / Math.max(serie.length, 1);
  const ancho = Math.min(Math.max(paso * 0.68, 2), 26);
  const y = (v) => M.arriba + areaH - (v / max) * areaH;
  const etiquetados = new Set(indicesEtiquetas(serie.length, serie.length > 14 ? 7 : serie.length > 7 ? 8 : 7));
  const total = serie.reduce((s, p) => s + p.total, 0);

  return (
    <figure>
      <svg viewBox={`0 0 ${W} ${H}`} role="img" className="w-full h-auto"
        aria-label={`Actividad registrada: ${total} eventos en ${serie.length} días`}>
        {marcas.map((m) => (
          <g key={m}>
            <line x1={M.izquierda} x2={W - M.derecha} y1={y(m)} y2={y(m)} stroke="#dce5eb" strokeWidth="1" />
            <text x={M.izquierda - 8} y={y(m) + 4} textAnchor="end" fontSize="11" fill="#536577">{m}</text>
          </g>
        ))}
        {serie.map((p, i) => {
          const x = M.izquierda + paso * i + (paso - ancho) / 2;
          const correctos = p.total - p.fallidos;
          return (
            <g key={p.fecha}>
              <title>{`${fechaCorta(p.fecha)}: ${p.total} eventos (${p.fallidos} rechazados)`}</title>
              {correctos > 0 && <rect x={x} y={y(correctos + p.fallidos)} width={ancho} height={(correctos / max) * areaH} fill={COLOR_OK} rx="1.5" stroke="#fff" strokeWidth="0.75" />}
              {p.fallidos > 0 && <rect x={x} y={y(p.fallidos)} width={ancho} height={(p.fallidos / max) * areaH} fill={COLOR_FALLO} rx="1.5" stroke="#fff" strokeWidth="0.75" />}
              {etiquetados.has(i) && <text x={x + ancho / 2} y={H - 8} textAnchor="middle" fontSize="11" fill="#536577">{fechaCorta(p.fecha)}</text>}
            </g>
          );
        })}
        <line x1={M.izquierda} x2={W - M.derecha} y1={y(0)} y2={y(0)} stroke="#9aafbd" strokeWidth="1" />
      </svg>
      <figcaption className="report-legend">
        <span><i style={{ background: COLOR_OK }} aria-hidden="true" />Correctos</span>
        <span><i style={{ background: COLOR_FALLO }} aria-hidden="true" />Rechazados</span>
      </figcaption>
      <table className="sr-only">
        <caption>Eventos de auditoría por día</caption>
        <thead><tr><th>Fecha</th><th>Total</th><th>Rechazados</th></tr></thead>
        <tbody>{serie.map((p) => <tr key={p.fecha}><td>{p.fecha}</td><td>{p.total}</td><td>{p.fallidos}</td></tr>)}</tbody>
      </table>
    </figure>
  );
}
