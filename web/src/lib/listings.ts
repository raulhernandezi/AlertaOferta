import { supabase } from './supabase'
import type { Listing } from '../types'
import { aplicarFiltroFavoritos, SELECT_CON_FAVORITOS, type FiltroFavoritos } from './favorites'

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
  /** Filtro de favoritos (AO-16); `usuario` es el nombre del usuario actual. */
  favoritos?: { filtro: FiltroFavoritos; usuario: string }
}

/**
 * Pide una página de anuncios. Punto de extensión para los filtros (AO-14):
 * añadir aquí los `.eq()/.gte()/...` antes del `.order()`.
 */
export async function fetchListings({
  orden,
  pagina,
  tamano = TAMANO_PAGINA,
  favoritos,
}: OpcionesListado): Promise<Listing[]> {
  const { columna, ascendente } = CRITERIO[orden]
  const desde = pagina * tamano
  const filtrando = favoritos != null && favoritos.filtro !== 'todos'
  let consulta = supabase.from('listings').select(filtrando ? SELECT_CON_FAVORITOS : '*')
  if (favoritos) consulta = aplicarFiltroFavoritos(consulta, favoritos.filtro, favoritos.usuario)
  const { data, error } = await consulta
    .order(columna, { ascending: ascendente, nullsFirst: false })
    // Desempate estable: sin él, la paginación puede repetir u omitir filas empatadas.
    .order('source', { ascending: true })
    .order('source_id', { ascending: true })
    .range(desde, desde + tamano - 1)
  if (error) throw new Error(error.message)
  return (data ?? []) as unknown as Listing[]
}
