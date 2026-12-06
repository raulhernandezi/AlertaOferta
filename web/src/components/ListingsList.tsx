import { useState } from 'react'
import { useListings } from '../hooks/useListings'
import { ORDENES, type Orden } from '../lib/listings'
import { useFavorites } from '../hooks/useFavorites'
import type { FiltroFavoritos } from '../lib/favorites'
import FavoritesFilter from './FavoritesFilter'
import ListingCard from './ListingCard'

export default function ListingsList() {
  const [orden, setOrden] = useState<Orden>('fecha')
  const favoritos = useFavorites()
  const [filtroFavoritos, setFiltroFavoritos] = useState<FiltroFavoritos>('todos')
  const { anuncios, cargando, cargandoMas, error, hayMas, cargarMas, reintentar } = useListings({
    orden,
    filtroFavoritos,
    usuario: favoritos?.usuario,
  })

  return (
    <section aria-label="Listado de anuncios">
      <div className="barra-listado">
        <label htmlFor="orden">Ordenar por</label>
        <select id="orden" value={orden} onChange={(e) => setOrden(e.target.value as Orden)}>
          {ORDENES.map((o) => (
            <option key={o.valor} value={o.valor}>
              {o.etiqueta}
            </option>
          ))}
        </select>
        {favoritos && <FavoritesFilter valor={filtroFavoritos} onChange={setFiltroFavoritos} />}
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
