import { useCallback, useEffect, useMemo, useState } from 'react'
import { useClaveDetalle } from '../hooks/useClaveDetalle'
import {
  anuncioPrecargado,
  cerrarDetalle,
  fetchListing,
  olvidarPrecargado,
  textoAClave,
  type ClaveAnuncio,
} from '../lib/detalle'
import type { Listing } from '../types'
import ListingDetail from './ListingDetail'
import CommentsThread from './CommentsThread'

interface Estado {
  anuncio: Listing | null
  cargando: boolean
  error: string | null
}

/**
 * Muestra la página de detalle cuando la URL lleva `?anuncio=<fuente>:<id>`.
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
    // Desde la tarjeta se muestra la copia que ya tenemos mientras llega la fresca.
    const previo = anuncioPrecargado(clave)
    return { anuncio: previo, cargando: !previo, error: null }
  })
  const [intento, setIntento] = useState(0)

  useEffect(() => olvidarPrecargado, [])

  useEffect(() => {
    // Siempre se pide el anuncio fresco: la copia de la tarjeta puede estar desfasada.
    let vigente = true
    fetchListing(clave)
      .then((a) => {
        if (vigente) setEstado({ anuncio: a, cargando: false, error: null })
      })
      .catch((err: unknown) => {
        if (vigente)
          setEstado((e) => ({
            ...e,
            cargando: false,
            error: err instanceof Error ? err.message : 'error desconocido',
          }))
      })
    return () => {
      vigente = false
    }
  }, [clave, intento])

  const reintentar = useCallback(() => {
    setEstado((e) => ({ ...e, cargando: true, error: null }))
    setIntento((n) => n + 1)
  }, [])

  return (
    <ListingDetail
      anuncio={estado.anuncio}
      cargando={estado.cargando}
      error={estado.error}
      onVolver={cerrarDetalle}
      onReintentar={reintentar}
    >
      {estado.anuncio && (
        <CommentsThread
          key={`${estado.anuncio.source}:${estado.anuncio.source_id}`}
          source={estado.anuncio.source}
          sourceId={estado.anuncio.source_id}
        />
      )}
    </ListingDetail>
  )
}
