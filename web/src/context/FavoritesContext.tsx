import { useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from 'react'
import {
  anadirFavorito,
  clave,
  fetchFavoritos,
  ordenarNombres,
  quitarFavorito,
  type FavoritosPorAnuncio,
} from '../lib/favorites'
import { FavoritesContext, type FavoritesContextValue } from './favoritesContextValue'

/** Copia del mapa con el usuario añadido/quitado de un anuncio. */
function conUsuario(mapa: FavoritosPorAnuncio, k: string, usuario: string, presente: boolean) {
  const nuevo = new Map(mapa)
  const resto = (nuevo.get(k) ?? []).filter((n) => n !== usuario)
  const nombres = ordenarNombres(presente ? [...resto, usuario] : resto)
  if (nombres.length > 0) nuevo.set(k, nombres)
  else nuevo.delete(k)
  return nuevo
}

/**
 * Carga los favoritos una sola vez (todos los socios) y ofrece alta/baja optimista.
 * Montar con `key={usuario}` para reiniciar al cambiar de nombre.
 */
export function FavoritesProvider({ usuario, children }: { usuario: string; children: ReactNode }) {
  const [porAnuncio, setPorAnuncio] = useState<FavoritosPorAnuncio>(new Map())
  const [error, setError] = useState<string | null>(null)
  const actual = useRef(porAnuncio)
  useEffect(() => {
    actual.current = porAnuncio
  }, [porAnuncio])
  const enCurso = useRef(new Set<string>())

  useEffect(() => {
    let activo = true
    fetchFavoritos().then(
      (mapa) => {
        if (!activo) return
        // Conserva lo que el usuario cambió mientras cargaba.
        setPorAnuncio((previo) => {
          let res = mapa
          for (const k of enCurso.current) {
            res = conUsuario(res, k, usuario, previo.get(k)?.includes(usuario) ?? false)
          }
          return res
        })
      },
      (e: unknown) => {
        if (activo) setError(e instanceof Error ? e.message : String(e))
      },
    )
    return () => {
      activo = false
    }
  }, [usuario])

  const alternar = useCallback(
    async (source: string, sourceId: string) => {
      const k = clave(source, sourceId)
      if (enCurso.current.has(k)) return
      enCurso.current.add(k)
      const eraFavorito = actual.current.get(k)?.includes(usuario) ?? false
      setPorAnuncio((m) => conUsuario(m, k, usuario, !eraFavorito))
      try {
        if (eraFavorito) await quitarFavorito(usuario, source, sourceId)
        else await anadirFavorito(usuario, source, sourceId)
      } catch (e) {
        // Reversión: solo se deshace lo del usuario en este anuncio.
        setPorAnuncio((m) => conUsuario(m, k, usuario, eraFavorito))
        throw e
      } finally {
        enCurso.current.delete(k)
      }
    },
    [usuario],
  )

  const valor = useMemo<FavoritesContextValue>(
    () => ({ usuario, porAnuncio, error, alternar }),
    [usuario, porAnuncio, error, alternar],
  )
  return <FavoritesContext value={valor}>{children}</FavoritesContext>
}
