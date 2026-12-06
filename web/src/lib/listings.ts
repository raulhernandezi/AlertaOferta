import { supabase } from './supabase'
import type { Listing } from '../types'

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
  pagina: number
  tamano?: number
}

/**
 * Pide una página de anuncios. Punto de extensión para los filtros (AO-14):
 * añadir aquí los `.eq()/.gte()/...` antes del `.order()`.
 */
export async function fetchListings({
  orden,
  pagina,
  tamano = TAMANO_PAGINA,
}: OpcionesListado): Promise<Listing[]> {
  const { columna, ascendente } = CRITERIO[orden]
  const desde = pagina * tamano
  const { data, error } = await supabase
    .from('listings')
    .select('*')
    .order(columna, { ascending: ascendente, nullsFirst: false })
    // Desempate estable: sin él, la paginación puede repetir u omitir filas empatadas.
    .order('source', { ascending: true })
    .order('source_id', { ascending: true })
    .range(desde, desde + tamano - 1)
  if (error) throw new Error(error.message)
  return (data ?? []) as Listing[]
}
