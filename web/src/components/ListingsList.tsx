import { useFavorites } from '../hooks/useFavorites'
import { useFilters } from '../hooks/useFilters'
import { useListings } from '../hooks/useListings'
import { useTotal } from '../hooks/useTotal'
import { ORDENES, type Orden } from '../lib/listings'
import Filters from './Filters'
import FavoritesFilter from './FavoritesFilter'
import ListingCard from './ListingCard'

export default function ListingsList() {
  const { filtros, orden, setFiltros, setOrden, limpiar } = useFilters()
  const favoritos = useFavorites()
  const usuario = favoritos?.usuario
  const { total, error: errorTotal } = useTotal(filtros, usuario)
  const { anuncios, cargando, cargandoMas, error, hayMas, cargarMas, reintentar } = useListings({
    orden,
    filtros,
    usuario,
  })

  return (
    <section aria-label="Listado de anuncios">
      <Filters filtros={filtros} onCambio={setFiltros} onLimpiar={limpiar} total={total} errorTotal={errorTotal} />
      <div className="barra-listado">
        <label htmlFor="orden">Ordenar por</label>
        <select id="orden" value={orden} onChange={(e) => setOrden(e.target.value as Orden)}>
          {ORDENES.map((o) => (
            <option key={o.valor} value={o.valor}>
              {o.etiqueta}
            </option>
          ))}
        </select>
        {favoritos && (
          <FavoritesFilter
            valor={filtros.favoritos}
            onChange={(v) => setFiltros({ favoritos: v })}
          />
        )}
      </div>

      {cargando && <p className="aviso">Cargando anuncios…</p>}

      {error && (
        <div className="aviso aviso-error" role="alert">
          <p>No se pudieron cargar los anuncios: {error}</p>
          <button type="button" className="boton" onClick={() => void reintentar()}>
            Reintentar
          </button>
        </div>
      )}

      {!cargando && !error && anuncios.length === 0 && (
        <p className="aviso">No hay anuncios que mostrar.</p>
      )}

      {anuncios.length > 0 && (
        <ul className="lista">
          {anuncios.map((a) => (
            <ListingCard key={`${a.source}:${a.source_id}`} anuncio={a} />
          ))}
        </ul>
      )}

      {anuncios.length > 0 && hayMas && !error && (
        <div className="mas">
          <button
            type="button"
            className="boton"
            disabled={cargandoMas}
            onClick={() => void cargarMas()}
          >
            {cargandoMas ? 'Cargando…' : 'Cargar más'}
          </button>
        </div>
      )}
    </section>
  )
}
