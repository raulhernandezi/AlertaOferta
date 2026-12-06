import { useEffect, useRef, useState } from 'react'
import { contarActivos, FUENTES, PROVINCIAS, type Filtros, type Tipo } from '../lib/filters'

const RETARDO_MS = 400

/** Campo que aplica su valor tras una pausa al escribir (evita una consulta por pulsación). */
function Campo({
  id,
  etiqueta,
  valor,
  onCambio,
  tipo = 'text',
  placeholder,
  normalizar = (v) => v,
}: {
  id: string
  etiqueta: string
  valor: string
  onCambio: (v: string) => void
  tipo?: 'text' | 'number' | 'search'
  placeholder?: string
  /** Forma en que `onCambio` acaba reflejándose en `valor` (p. ej. "0" -> ""). */
  normalizar?: (v: string) => string
}) {
  const [borrador, setBorrador] = useState(valor)
  // `valor` que esperamos ver en el estado: evita pisar lo que el usuario está escribiendo.
  const esperado = useRef(valor)
  const onCambioRef = useRef(onCambio)
  useEffect(() => {
    onCambioRef.current = onCambio
  })

  // Cambios externos (limpiar filtros, navegar en el historial) actualizan el borrador.
  useEffect(() => {
    if (valor !== esperado.current) {
      esperado.current = valor
      setBorrador(valor)
    }
  }, [valor])

  // El texto tecleado se conserva tal cual ("0" no desaparece); solo se aplica el valor normalizado.
  useEffect(() => {
    const objetivo = normalizar(borrador)
    if (objetivo === esperado.current) return
    const t = setTimeout(() => {
      esperado.current = objetivo
      onCambioRef.current(borrador)
    }, RETARDO_MS)
    return () => clearTimeout(t)
  }, [borrador, normalizar])

  return (
    <div className="filtro">
      <label htmlFor={id}>{etiqueta}</label>
      <input
        id={id}
        type={tipo}
        min={tipo === 'number' ? 0 : undefined}
        inputMode={tipo === 'number' ? 'numeric' : undefined}
        placeholder={placeholder}
        value={borrador}
        onChange={(e) => setBorrador(e.target.value)}
      />
    </div>
  )
}

/** Texto -> número. Igual que en la URL, 0 (o vacío/negativo/inválido) significa "sin filtro". */
const aNumero = (v: string): number | null => {
  const n = Number(v)
  return v.trim() === '' || !Number.isFinite(n) || n <= 0 ? null : n
}
const deNumero = (n: number | null) => (n == null ? '' : String(n))
const normalizarNumero = (v: string) => deNumero(aNumero(v))

interface Props {
  filtros: Filtros
  onCambio: (cambios: Partial<Filtros>) => void
  onLimpiar: () => void
  /** Total de resultados (null mientras se calcula o si falla). */
  total: number | null
  /** El recuento falló (la lista puede seguir funcionando). */
  errorTotal?: boolean
}

export default function Filters({ filtros: f, onCambio, onLimpiar, total, errorTotal }: Props) {
  // Cambiar `generacion` remonta los campos y descarta cualquier borrador pendiente.
  const [generacion, setGeneracion] = useState(0)
  const activos = contarActivos(f)
  const provincia = PROVINCIAS.find((p) => p.codigo === f.provincia)
  return (
    <form className="filtros" aria-label="Filtros" onSubmit={(e) => e.preventDefault()}>
      <div className="filtros-rejilla">
        <div className="filtro">
          <label htmlFor="f-tipo">Tipo</label>
          <select
            id="f-tipo"
            value={f.tipo}
            onChange={(e) => onCambio({ tipo: e.target.value as Tipo })}
          >
            <option value="">Venta y subasta</option>
            <option value="venta">Venta</option>
            <option value="subasta">Subasta</option>
          </select>
        </div>
        <div className="filtro">
          <label htmlFor="f-fuente">Fuente</label>
          <select
            id="f-fuente"
            value={f.fuente}
            onChange={(e) => onCambio({ fuente: e.target.value })}
          >
            <option value="">Todas</option>
            {FUENTES.map((o) => (
              <option key={o.valor} value={o.valor}>
                {o.etiqueta}
              </option>
            ))}
          </select>
        </div>
        <div className="filtro">
          <label htmlFor="f-provincia">Provincia</label>
          <select
            id="f-provincia"
            value={f.provincia}
            // Al cambiar de provincia el municipio deja de ser válido.
            onChange={(e) => onCambio({ provincia: e.target.value, municipio: '' })}
          >
            <option value="">Todas</option>
            {PROVINCIAS.map((p) => (
              <option key={p.codigo} value={p.codigo}>
                {p.nombre}
              </option>
            ))}
          </select>
        </div>
        <div className="filtro">
          <label htmlFor="f-municipio">Municipio</label>
          <select
            id="f-municipio"
            value={f.municipio}
            disabled={!provincia}
            onChange={(e) => onCambio({ municipio: e.target.value })}
          >
            <option value="">Todos</option>
            {provincia?.municipios.map((m) => (
              <option key={m} value={m}>
                {m}
              </option>
            ))}
          </select>
        </div>
        <Campo
          key={`f-pmin-${generacion}`}
          id="f-pmin"
          etiqueta="Precio mínimo (€)"
          tipo="number"
          normalizar={normalizarNumero}
          valor={deNumero(f.precioMin)}
          onCambio={(v) => onCambio({ precioMin: aNumero(v) })}
        />
        <Campo
          key={`f-pmax-${generacion}`}
          id="f-pmax"
          etiqueta="Precio máximo (€)"
          tipo="number"
          normalizar={normalizarNumero}
          valor={deNumero(f.precioMax)}
          onCambio={(v) => onCambio({ precioMax: aNumero(v) })}
        />
        <Campo
          key={`f-desc-${generacion}`}
          id="f-desc"
          etiqueta="Descuento mínimo (%)"
          tipo="number"
          normalizar={normalizarNumero}
          valor={deNumero(f.descuentoMin)}
          onCambio={(v) => onCambio({ descuentoMin: aNumero(v) })}
        />
        <div className="filtro">
          <label htmlFor="f-hab">Habitaciones</label>
          <select
            id="f-hab"
            value={deNumero(f.habitaciones)}
            onChange={(e) => onCambio({ habitaciones: aNumero(e.target.value) })}
          >
            <option value="">Cualquiera</option>
            {[1, 2, 3, 4].map((n) => (
              <option key={n} value={n}>
                {`${n} o más`}
              </option>
            ))}
          </select>
        </div>
        <Campo
          key={`f-texto-${generacion}`}
          id="f-texto"
          etiqueta="Buscar texto"
          tipo="search"
          placeholder="Título, descripción o municipio"
          valor={f.texto}
          onCambio={(v) => onCambio({ texto: v })}
        />
        <div className="filtro filtro-check">
          <label>
            <input
              type="checkbox"
              checked={f.soloCesionRemate}
              onChange={(e) => onCambio({ soloCesionRemate: e.target.checked })}
            />
            Solo cesión de remate
          </label>
        </div>
      </div>
      <div className="filtros-pie">
        <span role="status" className="filtros-total">
          {errorTotal
            ? 'No se pudo contar los resultados'
            : total == null
              ? 'Contando resultados…'
              : // Con texto el recuento es una estimación del planificador (ver countListings).
                `${f.texto.trim() ? '≈ ' : ''}${total} ${total === 1 ? 'resultado' : 'resultados'}`}
        </span>
        <button
          type="button"
          className="boton boton-secundario"
          disabled={activos === 0}
          onClick={() => {
            onLimpiar()
            setGeneracion((g) => g + 1)
          }}
        >
          Limpiar filtros{activos > 0 ? ` (${activos})` : ''}
        </button>
      </div>
    </form>
  )
}
