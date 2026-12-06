import { createContext } from 'react'
import type { FavoritosPorAnuncio } from '../lib/favorites'

export interface FavoritesContextValue {
  usuario: string
  /** Nombres de quienes tienen guardado cada anuncio (clave `source:source_id`). */
  porAnuncio: FavoritosPorAnuncio
  /** Error al cargar los favoritos, si lo hubo. */
  error: string | null
  /** Alta/baja optimista del favorito del usuario; rechaza (tras revertir) si falla. */
  alternar: (source: string, sourceId: string) => Promise<void>
}

export const FavoritesContext = createContext<FavoritesContextValue | null>(null)
