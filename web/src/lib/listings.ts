import { supabase } from './supabase'
import type { Listing } from '../types'
import { aplicarFiltros, FILTROS_VACIOS, type Filtros } from './filters'

export type Orden = 'fecha' | 'descuento' | 'precio'

export const ORDENES: { valor: Orden; etiqueta: string }[] = [
  { valor: 'fecha', etiqueta: 'Más recientes' },
  { valor: 'descuento', etiqueta: 'Mayor descuento' },
  { valor: 'precio', etiqueta: 'Precio más bajo' },
]

export const TAMANO_PAGINA = 24

/** Columna y sentido de cada orden. Los nulos van siempre al final. */
const CRITERIO: Record<Orden, { columna: string; ascendente: boolean }> = {
  fecha: { columna: 'first_seen', ascendente: false },
  descuento: { columna: 'discount', ascendente: false },
  precio: { columna: 'effective_price', ascendente: true },
}

export interface OpcionesListado {
  orden: Orden
  filtros?: Filtros
  pagina: number
  tamano?: number
}

/** Pide una página de anuncios que cumplan los filtros (ver `lib/filters.ts`). */
export async function fetchListings({
  orden,
  filtros = FILTROS_VACIOS,
  pagina,
  tamano = TAMANO_PAGINA,
}: OpcionesListado): Promise<Listing[]> {
  const { columna, ascendente } = CRITERIO[orden]
  const desde = pagina * tamano
  const { data, error } = await aplicarFiltros(supabase.from('listings').select('*'), filtros)
    .order(columna, { ascending: ascendente, nullsFirst: false })
    // Desempate estable: sin él, la paginación puede repetir u omitir filas empatadas.
    .order('source', { ascending: true })
    .order('source_id', { ascending: true })
    .range(desde, desde + tamano - 1)
  if (error) throw new Error(error.message)
  return (data ?? []) as Listing[]
}

/** Total de anuncios que cumplen los filtros (consulta `count` sin traer filas). */
export async function countListings(filtros: Filtros = FILTROS_VACIOS): Promise<number> {
  const { count, error } = await aplicarFiltros(
    supabase.from('listings').select('*', { count: 'exact', head: true }),
    filtros,
  )
  if (error) throw new Error(error.message)
  return count ?? 0
}
