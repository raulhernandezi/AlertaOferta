import { useEffect, useState } from 'react'
import { countListings } from '../lib/listings'
import type { Filtros } from '../lib/filters'

export interface EstadoTotal {
  /** Número de resultados; null mientras se calcula o si falló. */
  total: number | null
  /** La consulta de recuento falló para los filtros actuales. */
  error: boolean
}

/** Número total de resultados para los filtros. */
export function useTotal(filtros: Filtros, usuario = ''): EstadoTotal {
  const [resultado, setResultado] = useState<{
    filtros: Filtros
    usuario: string
    total: number | null
  } | null>(null)

  useEffect(() => {
    let vigente = true
    countListings(filtros, usuario).then(
      (total) => {
        if (vigente) setResultado({ filtros, usuario, total })
      },
      () => {
        if (vigente) setResultado({ filtros, usuario, total: null })
      },
    )
    // Una respuesta de filtros anteriores nunca se muestra para los actuales.
    return () => {
      vigente = false
    }
  }, [filtros, usuario])

  const actual = resultado?.filtros === filtros && resultado.usuario === usuario ? resultado : null
  return { total: actual?.total ?? null, error: actual != null && actual.total == null }
}
