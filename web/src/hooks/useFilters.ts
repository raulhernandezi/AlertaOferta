import { useCallback, useEffect, useMemo, useState } from 'react'
import { FILTROS_VACIOS, fusionarEnQuery, parseFiltros, type Filtros } from '../lib/filters'
import type { Orden } from '../lib/listings'

/**
 * Filtros y orden sincronizados con la query string de la URL: se leen al montar,
 * se escriben con `history.replaceState` y se releen al navegar atrás/adelante.
 */
export function useFilters() {
  const [estado, setEstado] = useState(() => parseFiltros(window.location.search))

  useEffect(() => {
    const alNavegar = () => setEstado(parseFiltros(window.location.search))
    window.addEventListener('popstate', alNavegar)
    return () => window.removeEventListener('popstate', alNavegar)
  }, [])

  const escribir = useCallback((filtros: Filtros, orden: Orden) => {
    const qs = fusionarEnQuery(window.location.search, filtros, orden)
    const url = `${window.location.pathname}${qs ? `?${qs}` : ''}${window.location.hash}`
    // Se conserva `history.state` (AO-15 marca ahí que el detalle lo abrimos nosotros).
    window.history.replaceState(window.history.state, '', url)
    setEstado({ filtros, orden })
  }, [])

  const setFiltros = useCallback(
    (cambios: Partial<Filtros>) => escribir({ ...estado.filtros, ...cambios }, estado.orden),
    [escribir, estado],
  )
  const setOrden = useCallback(
    (orden: Orden) => escribir(estado.filtros, orden),
    [escribir, estado.filtros],
  )
  const limpiar = useCallback(
    () => escribir(FILTROS_VACIOS, estado.orden),
    [escribir, estado.orden],
  )

  return useMemo(
    () => ({ filtros: estado.filtros, orden: estado.orden, setFiltros, setOrden, limpiar }),
    [estado, setFiltros, setOrden, limpiar],
  )
}
