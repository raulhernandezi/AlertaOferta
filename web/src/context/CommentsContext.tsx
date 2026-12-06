import { useCallback, useEffect, useMemo, useState, type ReactNode } from 'react'
import { fetchConteos, type ConteoComentarios } from '../lib/comments'
import { clave } from '../lib/favorites'
import { CommentsContext, type CommentsContextValue } from './commentsContextValue'

function conTotal(mapa: ConteoComentarios, k: string, total: number) {
  const nuevo = new Map(mapa)
  if (total > 0) nuevo.set(k, total)
  else nuevo.delete(k)
  return nuevo
}

/**
 * Carga los conteos de comentarios una sola vez (una consulta para todos los anuncios) y los
 * comparte con las tarjetas. Si falla la carga, las tarjetas simplemente no muestran contador.
 */
export function CommentsProvider({ children }: { children: ReactNode }) {
  const [conteos, setConteos] = useState<ConteoComentarios>(new Map())
  // Anuncios cuyo conteo se tocó (desde el hilo): se conserva sobre el resultado del servidor
  // por si la carga inicial termina después.
  const [tocados] = useState(() => new Map<string, number>())

  useEffect(() => {
    let activo = true
    fetchConteos().then(
      (mapa) => {
        if (!activo) return
        setConteos(() => {
          let res = mapa
          for (const [k, total] of tocados) res = conTotal(res, k, total)
          return res
        })
      },
      () => {
        // Sin contador: no es crítico y el hilo muestra su propio error.
      },
    )
    return () => {
      activo = false
    }
  }, [tocados])

  const ajustar = useCallback(
    (source: string, sourceId: string, delta: number) => {
      const k = clave(source, sourceId)
      setConteos((m) => {
        const total = Math.max(0, (m.get(k) ?? 0) + delta)
        tocados.set(k, total)
        return conTotal(m, k, total)
      })
    },
    [tocados],
  )

  const fijar = useCallback(
    (source: string, sourceId: string, total: number) => {
      const k = clave(source, sourceId)
      tocados.set(k, total)
      setConteos((m) => conTotal(m, k, total))
    },
    [tocados],
  )

  const valor = useMemo<CommentsContextValue>(
    () => ({ conteos, ajustar, fijar }),
    [conteos, ajustar, fijar],
  )
  return <CommentsContext value={valor}>{children}</CommentsContext>
}
