import { clave } from '../lib/favorites'
import { useFavorites } from '../hooks/useFavorites'

/** "Guardado por: tú, Ana". No pinta nada si nadie lo tiene guardado. Reutilizable en el detalle. */
export default function FavoritedBy({ source, sourceId }: { source: string; sourceId: string }) {
  const fav = useFavorites()
  const nombres = fav?.porAnuncio.get(clave(source, sourceId))
  if (!fav || !nombres || nombres.length === 0) return null
  const texto = nombres.map((n) => (n === fav.usuario ? 'tú' : n)).join(', ')
  return <p className="favorito-quien">♥ Guardado por: {texto}</p>
}
