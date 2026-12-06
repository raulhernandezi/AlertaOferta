import { supabase } from './supabase'

/** Fila de la tabla `favorites` (ver supabase/schema.sql). */
export interface Favorito {
  user_name: string
  source: string
  source_id: string
}

/** Quién tiene guardado cada anuncio, indexado por `clave(source, source_id)`. */
export type FavoritosPorAnuncio = Map<string, string[]>

export type FiltroFavoritos = 'todos' | 'mios' | 'otros'

export const FILTROS_FAVORITOS: { valor: FiltroFavoritos; etiqueta: string }[] = [
  { valor: 'todos', etiqueta: 'Todos los anuncios' },
  { valor: 'mios', etiqueta: 'Mis favoritos' },
  { valor: 'otros', etiqueta: 'Favoritos de otros socios' },
]

const PAGINA = 1000

export function clave(source: string, sourceId: string): string {
  return `${source}:${sourceId}`
}

export function ordenarNombres(nombres: string[]): string[] {
  return [...nombres].sort((a, b) => a.localeCompare(b, 'es'))
}

/** Agrupa las filas por anuncio (nombres ordenados y sin repetir). */
export function agruparFavoritos(filas: Favorito[]): FavoritosPorAnuncio {
  const mapa: FavoritosPorAnuncio = new Map()
  for (const f of filas) {
    const k = clave(f.source, f.source_id)
    const nombres = mapa.get(k) ?? []
    if (!nombres.includes(f.user_name)) nombres.push(f.user_name)
    mapa.set(k, nombres)
  }
  for (const [k, nombres] of mapa) mapa.set(k, ordenarNombres(nombres))
  return mapa
}

/**
 * Carga todos los favoritos en una sola consulta (paginada solo si superan el límite de
 * filas de PostgREST), en lugar de una petición por tarjeta.
 */
export async function fetchFavoritos(): Promise<FavoritosPorAnuncio> {
  const filas: Favorito[] = []
  for (let desde = 0; ; desde += PAGINA) {
    const { data, error } = await supabase
      .from('favorites')
      .select('user_name, source, source_id')
      .order('user_name')
      .order('source')
      .order('source_id')
      .range(desde, desde + PAGINA - 1)
    if (error) throw new Error(error.message)
    const lote = (data ?? []) as Favorito[]
    filas.push(...lote)
    if (lote.length < PAGINA) break
  }
  return agruparFavoritos(filas)
}

export async function anadirFavorito(usuario: string, source: string, sourceId: string) {
  const { error } = await supabase
    .from('favorites')
    .insert({ user_name: usuario, source, source_id: sourceId })
  // 23505 = ya existía (p. ej. guardado desde otra pestaña): el resultado deseado se cumple.
  if (error && error.code !== '23505') throw new Error(error.message)
}

export async function quitarFavorito(usuario: string, source: string, sourceId: string) {
  const { error } = await supabase
    .from('favorites')
    .delete()
    .eq('user_name', usuario)
    .eq('source', source)
    .eq('source_id', sourceId)
  if (error) throw new Error(error.message)
}

/** Parte mínima del builder de PostgREST que usan los filtros (única, compartida con `filters.ts`). */
export interface ConsultaFiltrable {
  eq(columna: string, valor: string | boolean): this
  neq(columna: string, valor: string): this
  gte(columna: string, valor: number): this
  lte(columna: string, valor: number): this
  ilike(columna: string, patron: string): this
  or(filtros: string): this
}

/** Selección de `listings` que permite filtrar por favoritos (join interno con `favorites`). */
export const SELECT_CON_FAVORITOS = '*, favorites!inner(user_name)'

/**
 * Aplica el filtro de favoritos a una consulta sobre `listings`. Con 'mios' / 'otros' la
 * consulta debe haberse creado con `SELECT_CON_FAVORITOS`; con 'todos' no hace nada.
 * Punto de unión con los filtros de AO-14: llamar aquí junto al resto de `.eq()/.gte()`.
 */
export function aplicarFiltroFavoritos<Q extends ConsultaFiltrable>(
  consulta: Q,
  filtro: FiltroFavoritos,
  usuario: string,
): Q {
  if (filtro === 'mios') return consulta.eq('favorites.user_name', usuario)
  if (filtro === 'otros') return consulta.neq('favorites.user_name', usuario)
  return consulta
}
