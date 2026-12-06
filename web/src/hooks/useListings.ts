import { useCallback, useEffect, useRef, useState } from 'react'
import { fetchListings, TAMANO_PAGINA, type Orden } from '../lib/listings'
import type { Filtros } from '../lib/filters'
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

/**
 * Carga paginada de anuncios. Al cambiar `orden`, `filtros` (por identidad: memoizarlos) o
 * `usuario` se reinicia desde la primera página y se descartan las respuestas pendientes.
 */
export function useListings({
  orden,
  filtros,
  usuario = '',
  tamano = TAMANO_PAGINA,
}: {
  orden: Orden
  filtros?: Filtros
  usuario?: string
  tamano?: number
}) {
  const [estado, setEstado] = useState<EstadoListado>(INICIAL)
  const [consultaActual, setConsultaActual] = useState({ orden, filtros, usuario })
  const pagina = useRef(0)
  // Identifica la petición vigente para descartar respuestas de órdenes anteriores.
  const peticion = useRef(0)

  // Al cambiar el orden se vacía el listado durante el render (sin efecto intermedio).
  if (
    orden !== consultaActual.orden ||
    filtros !== consultaActual.filtros ||
    usuario !== consultaActual.usuario
  ) {
    setConsultaActual({ orden, filtros, usuario })
    setEstado(INICIAL)
  }

  /** Lanza la petición de la página `n`; solo actualiza el estado al recibir la respuesta. */
  const pedir = useCallback(
    async (n: number, reiniciar: boolean) => {
      const id = ++peticion.current
      try {
        const nuevos = await fetchListings({ orden, filtros, usuario, pagina: n, tamano })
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
    [orden, filtros, usuario, tamano],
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
