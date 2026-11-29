import { useEffect, useId, useRef, useState } from 'react';
import { Loader2, Search, Tag, X } from 'lucide-react';
import { catalogosService } from '../../services/catalogos';
import { mensajeError } from '../../services/api';

const MINIMO_CARACTERES = 3;
const ESPERA_MS = 350;

/**
 * Autocomplete del catálogo CIE-10 para el diagnóstico del consultorio.
 *
 * Solo se envía el término diagnóstico al backend; el backend consulta el
 * catálogo público de la NLM. Nunca viajan datos del paciente.
 */
export default function BuscarCie10({ seleccionado, onSeleccionar, onLimpiar, disabled = false }) {
  const idLista = useId();
  const contenedorRef = useRef(null);
  const [termino, setTermino] = useState('');
  const [resultados, setResultados] = useState([]);
  const [indiceActivo, setIndiceActivo] = useState(-1);
  const [cargando, setCargando] = useState(false);
  const [error, setError] = useState(null);
  const [abierto, setAbierto] = useState(false);

  // Búsqueda con retardo: se espera a que el médico deje de escribir.
  // Todos los setState ocurren DENTRO del temporizador, nunca en el cuerpo
  // del efecto, para no provocar renders en cascada.
  useEffect(() => {
    if (seleccionado || disabled) return undefined;
    const limpio = termino.trim();
    const demasiadoCorto = limpio.length < MINIMO_CARACTERES;
    let activo = true;
    const temporizador = setTimeout(async () => {
      if (!activo) return;
      if (demasiadoCorto) {
        setResultados([]);
        setIndiceActivo(-1);
        setError(null);
        setCargando(false);
        setAbierto(false);
        return;
      }
      setCargando(true);
      try {
        const lista = await catalogosService.cie10(limpio);
        if (!activo) return;
        setResultados(lista);
        setIndiceActivo(lista.length ? 0 : -1);
        setError(null);
        setAbierto(true);
      } catch (e) {
        if (!activo) return;
        setResultados([]);
        setIndiceActivo(-1);
        setError(mensajeError(e, 'No se pudo consultar el catálogo CIE-10'));
      } finally {
        if (activo) setCargando(false);
      }
    }, demasiadoCorto ? 0 : ESPERA_MS);
    return () => {
      activo = false;
      clearTimeout(temporizador);
    };
  }, [termino, seleccionado, disabled]);

  // Cierra la lista al hacer clic fuera del componente.
  useEffect(() => {
    if (!abierto) return undefined;
    const alClicFuera = (evento) => {
      if (!contenedorRef.current?.contains(evento.target)) setAbierto(false);
    };
    document.addEventListener('mousedown', alClicFuera);
    return () => document.removeEventListener('mousedown', alClicFuera);
  }, [abierto]);

  const elegir = (item) => {
    if (!item) return;
    onSeleccionar(item);
    setTermino('');
    setResultados([]);
    setIndiceActivo(-1);
    setAbierto(false);
    setError(null);
  };

  const alTeclear = (evento) => {
    if (evento.key === 'Escape') {
      setAbierto(false);
      return;
    }
    if (!resultados.length) return;
    if (evento.key === 'ArrowDown') {
      evento.preventDefault();
      setAbierto(true);
      setIndiceActivo((i) => (i + 1) % resultados.length);
    } else if (evento.key === 'ArrowUp') {
      evento.preventDefault();
      setIndiceActivo((i) => (i <= 0 ? resultados.length - 1 : i - 1));
    } else if (evento.key === 'Enter' && abierto) {
      evento.preventDefault();
      elegir(resultados[indiceActivo] ?? resultados[0]);
    }
  };

  if (seleccionado) {
    return (
      <div>
        <span className="block text-xs font-semibold text-slate-700 mb-1">Código CIE-10</span>
        <div className="flex items-center gap-2 px-3 py-2.5 min-h-11 bg-emerald-50 border border-emerald-200 rounded-xl text-sm text-emerald-900">
          <Tag className="w-4 h-4 shrink-0" aria-hidden="true" />
          <span className="font-semibold">{seleccionado}</span>
          <span className="text-xs text-emerald-800">se imprime en el FUA</span>
          <button
            type="button"
            onClick={onLimpiar}
            disabled={disabled}
            aria-label={`Quitar el código ${seleccionado}`}
            className="ml-auto w-8 h-8 inline-flex items-center justify-center rounded-lg hover:bg-emerald-100 disabled:opacity-40 cursor-pointer"
          >
            <X className="w-4 h-4" aria-hidden="true" />
          </button>
        </div>
      </div>
    );
  }

  return (
    <div ref={contenedorRef} className="relative">
      <label className="block text-xs font-semibold text-slate-700 mb-1" htmlFor={`${idLista}-entrada`}>
        Código CIE-10 (opcional)
      </label>
      <div className="relative">
        <Search
          className="absolute left-3.5 top-1/2 -translate-y-1/2 text-slate-400 w-4 h-4"
          aria-hidden="true"
        />
        <input
          id={`${idLista}-entrada`}
          type="text"
          role="combobox"
          aria-expanded={abierto}
          aria-controls={idLista}
          aria-autocomplete="list"
          aria-describedby={`${idLista}-ayuda`}
          autoComplete="off"
          disabled={disabled}
          value={termino}
          onChange={(e) => setTermino(e.target.value)}
          onKeyDown={alTeclear}
          onFocus={() => { if (resultados.length) setAbierto(true); }}
          placeholder="Busca el diagnóstico (ej: hipertensión)"
          className="w-full pl-10 pr-9 py-3 min-h-11 text-sm bg-slate-50 border border-slate-200 rounded-xl outline-none focus:ring-2 focus:ring-sky-400 transition disabled:opacity-60"
        />
        {cargando && (
          <Loader2
            className="absolute right-3 top-1/2 -translate-y-1/2 w-4 h-4 animate-spin text-sky-500"
            aria-hidden="true"
          />
        )}
      </div>
      <p id={`${idLista}-ayuda`} className="text-[11px] text-slate-500 mt-1">
        Escribe en español o inglés (ej: hipertensión, dolor de pecho). Los códigos y sus descripciones vienen del catálogo CIE-10 y se muestran en inglés. Elige uno para que salga en el FUA; si no aparece, escribe el diagnóstico a mano.
      </p>

      {error && <p className="text-xs text-rose-700 mt-1" role="alert">{error}</p>}

      {abierto && !error && (
        <ul
          id={idLista}
          role="listbox"
          aria-label="Códigos CIE-10 encontrados"
          className="absolute z-20 mt-1 w-full max-h-64 overflow-y-auto bg-white border border-slate-200 rounded-xl shadow-lg py-1"
        >
          {resultados.length === 0 ? (
            <li className="px-3 py-2.5 text-xs text-slate-500">Sin coincidencias. Prueba con otra palabra.</li>
          ) : (
            resultados.map((item, indice) => (
              <li key={item.codigo} role="option" aria-selected={indice === indiceActivo}>
                <button
                  type="button"
                  onMouseEnter={() => setIndiceActivo(indice)}
                  onClick={() => elegir(item)}
                  className={`w-full text-left px-3 py-2.5 min-h-11 cursor-pointer ${
                    indice === indiceActivo ? 'bg-sky-50' : 'bg-white hover:bg-slate-50'
                  }`}
                >
                  <span className="block text-xs font-bold text-slate-900">{item.codigo}</span>
                  <span className="block text-xs text-slate-600">{item.descripcion}</span>
                </button>
              </li>
            ))
          )}
        </ul>
      )}
    </div>
  );
}
