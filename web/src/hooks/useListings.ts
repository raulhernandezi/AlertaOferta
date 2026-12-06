import { useCallback, useEffect, useRef, useState } from 'react'
import { fetchListings, TAMANO_PAGINA, type Orden } from '../lib/listings'
import type { FiltroFavoritos } from '../lib/favorites'
import type { Listing } from '../types'

export interface EstadoListado {
  anuncios: Listing[]
  /** Primera página en curso (o cambio de orden). */
  cargando: boolean
  /** Páginas siguientes en curso. */
  cargandoMas: boolean
  error: string | null
  hayMas: boolean
}

const INICIAL: EstadoListado = {
  anuncios: [],
  cargando: true,
  cargandoMas: false,
  error: null,
  hayMas: false,
}

/** Carga paginada de anuncios. Al cambiar `orden` se reinicia desde la primera página. */
export function useListings({
  orden,
  tamano = TAMANO_PAGINA,
  filtroFavoritos = 'todos',
  usuario = '',
}: {
  orden: Orden
  tamano?: number
  filtroFavoritos?: FiltroFavoritos
  usuario?: string
}) {
  const [estado, setEstado] = useState<EstadoListado>(INICIAL)
  const claveConsulta = `${orden}|${filtroFavoritos}|${usuario}`
  const [consultaActual, setConsultaActual] = useState(claveConsulta)
  const pagina = useRef(0)
  // Identifica la petición vigente para descartar respuestas de órdenes anteriores.
  const peticion = useRef(0)

  // Al cambiar el orden se vacía el listado durante el render (sin efecto intermedio).
  if (claveConsulta !== consultaActual) {
    setConsultaActual(claveConsulta)
    setEstado(INICIAL)
  }

  /** Lanza la petición de la página `n`; solo actualiza el estado al recibir la respuesta. */
  const pedir = useCallback(
    async (n: number, reiniciar: boolean) => {
      const id = ++peticion.current
      try {
        const nuevos = await fetchListings({
          orden,
          pagina: n,
          tamano,
          favoritos: { filtro: filtroFavoritos, usuario },
        })
        if (id !== peticion.current) return
        pagina.current = n
        setEstado((e) => ({
          anuncios: reiniciar ? nuevos : [...e.anuncios, ...nuevos],
          cargando: false,
          cargandoMas: false,
          error: null,
          hayMas: nuevos.length === tamano,
        }))
      } catch (e) {
        if (id !== peticion.current) return
        const mensaje = e instanceof Error ? e.message : String(e)
        setEstado((s) => ({ ...s, cargando: false, cargandoMas: false, error: mensaje }))
      }
    },
    [orden, tamano, filtroFavoritos, usuario],
  )

  useEffect(() => {
    pagina.current = 0
    void pedir(0, true)
    const contador = peticion
    return () => {
      contador.current++
    }
  }, [pedir])

  const cargarMas = useCallback(() => {
    setEstado((e) => ({ ...e, cargandoMas: true, error: null }))
    return pedir(pagina.current + 1, false)
  }, [pedir])

  const reintentar = useCallback(() => {
    if (estado.anuncios.length === 0) {
      setEstado(INICIAL)
      return pedir(0, true)
    }
    return cargarMas()
  }, [pedir, cargarMas, estado.anuncios.length])

  return { ...estado, cargarMas, reintentar }
}
