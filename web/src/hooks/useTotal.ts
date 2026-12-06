import { useEffect, useState } from 'react'
import { countListings } from '../lib/listings'
import type { Filtros } from '../lib/filters'

/** Número total de resultados para los filtros; null mientras carga o si la consulta falla. */
export function useTotal(filtros: Filtros): number | null {
  const [resultado, setResultado] = useState<{ filtros: Filtros; total: number } | null>(null)

  useEffect(() => {
    let vigente = true
    countListings(filtros).then(
      (total) => {
        if (vigente) setResultado({ filtros, total })
      },
      () => {
        if (vigente) setResultado(null)
      },
    )
    // Una respuesta de filtros anteriores nunca se muestra para los actuales.
    return () => {
      vigente = false
    }
  }, [filtros])

  return resultado?.filtros === filtros ? resultado.total : null
}
