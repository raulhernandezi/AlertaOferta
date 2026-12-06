import { useState } from 'react'
import { clave } from '../lib/favorites'
import { useFavorites } from '../hooks/useFavorites'

/** Corazón de favorito del usuario actual. Reutilizable en la tarjeta y en el detalle. */
export default function FavoriteButton({ source, sourceId }: { source: string; sourceId: string }) {
  const fav = useFavorites()
  const [fallo, setFallo] = useState(false)
  if (!fav) return null

  const activo = fav.porAnuncio.get(clave(source, sourceId))?.includes(fav.usuario) ?? false
  const etiqueta = activo ? 'Quitar de favoritos' : 'Guardar en favoritos'

  return (
    <>
      <button
        type="button"
        className={`favorito-boton${activo ? ' favorito-activo' : ''}`}
        aria-pressed={activo}
        aria-label={etiqueta}
        title={etiqueta}
        onClick={() => {
          setFallo(false)
          fav.alternar(source, sourceId).catch(() => setFallo(true))
        }}
      >
        {activo ? '♥' : '♡'}
      </button>
      {fallo && (
        <span className="favorito-error" role="alert">
          No se pudo actualizar el favorito
        </span>
      )}
    </>
  )
}
