import { useCallback, useEffect, useMemo, useState } from 'react'
import { useClaveDetalle } from '../hooks/useClaveDetalle'
import {
  anuncioEnHistorial,
  cerrarDetalle,
  fetchListing,
  textoAClave,
  type ClaveAnuncio,
} from '../lib/detalle'
import type { Listing } from '../types'
import ListingDetail from './ListingDetail'

interface Estado {
  anuncio: Listing | null
  cargando: boolean
  error: string | null
}

/**
 * Muestra el detalle cuando la URL lleva `?anuncio=<fuente>:<id>`.
 * Se monta una sola vez en App; la tarjeta solo llama a `abrirDetalle`.
 */
export default function ListingDetailHost() {
  const texto = useClaveDetalle()
  const clave = textoAClave(texto)
  if (!texto || !clave) return null
  return <Cargador key={texto} clave={clave} />
}

function Cargador({ clave: claveProp }: { clave: ClaveAnuncio }) {
  // El objeto llega nuevo en cada render del padre: se estabiliza por valor.
  const { source, source_id } = claveProp
  const clave = useMemo(() => ({ source, source_id }), [source, source_id])
  const [estado, setEstado] = useState<Estado>(() => {
    const previo = anuncioEnHistorial(clave)
    return { anuncio: previo, cargando: !previo, error: null }
  })
  const [intento, setIntento] = useState(0)

  useEffect(() => {
    // Si vino de la tarjeta ya tenemos los datos; solo se pide por id en enlaces directos.
    if (intento === 0 && anuncioEnHistorial(clave)) return
    let vigente = true
    fetchListing(clave)
      .then((a) => {
        if (vigente) setEstado({ anuncio: a, cargando: false, error: null })
      })
      .catch((err: unknown) => {
        if (vigente)
          setEstado({
            anuncio: null,
            cargando: false,
            error: err instanceof Error ? err.message : 'error desconocido',
          })
      })
    return () => {
      vigente = false
    }
  }, [clave, intento])

  const reintentar = useCallback(() => {
    setEstado({ anuncio: null, cargando: true, error: null })
    setIntento((n) => n + 1)
  }, [])

  return (
    <ListingDetail
      anuncio={estado.anuncio}
      cargando={estado.cargando}
      error={estado.error}
      onCerrar={cerrarDetalle}
      onReintentar={reintentar}
    />
  )
}
