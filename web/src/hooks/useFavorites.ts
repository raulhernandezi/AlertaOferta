import { use } from 'react'
import { FavoritesContext, type FavoritesContextValue } from '../context/favoritesContextValue'

/** Devuelve `null` fuera de <FavoritesProvider> (los componentes se ocultan en ese caso). */
export function useFavorites(): FavoritesContextValue | null {
  return use(FavoritesContext)
}
