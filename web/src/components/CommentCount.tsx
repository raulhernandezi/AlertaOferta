import { clave } from '../lib/favorites'
import { useComments } from '../hooks/useComments'

/** "💬 3 comentarios" en la tarjeta. No pinta nada si no hay comentarios. Sin peticiones propias. */
export default function CommentCount({ source, sourceId }: { source: string; sourceId: string }) {
  const c = useComments()
  const n = c?.conteos.get(clave(source, sourceId)) ?? 0
  if (n === 0) return null
  return (
    <p className="comentarios-conteo">
      <span aria-hidden="true">💬 </span>
      {n === 1 ? '1 comentario' : `${n} comentarios`}
    </p>
  )
}
