import type { Orden } from './listings'

export type Tipo = '' | 'venta' | 'subasta'

/**
 * Filtros del listado. Punto de extensión (p. ej. "mis favoritos / de otros", AO-16):
 * 1) añade el campo aquí y su valor en `FILTROS_VACIOS`,
 * 2) léelo/escríbelo en `parseFiltros`/`serializarFiltros` (parámetro de la URL),
 * 3) aplícalo en `aplicarFiltros` (o, si requiere otra tabla, resuelve antes los ids).
 */
export interface Filtros {
  tipo: Tipo
  fuente: string
  provincia: string
  municipio: string
  precioMin: number | null
  precioMax: number | null
  /** Descuento mínimo sobre mercado, en porcentaje (0-100). */
  descuentoMin: number | null
  /** Mínimo de habitaciones. */
  habitaciones: number | null
  soloCesionRemate: boolean
  texto: string
}

export const FILTROS_VACIOS: Filtros = {
  tipo: '',
  fuente: '',
  provincia: '',
  municipio: '',
  precioMin: null,
  precioMax: null,
  descuentoMin: null,
  habitaciones: null,
  soloCesionRemate: false,
  texto: '',
}

export const FUENTES: { valor: string; etiqueta: string }[] = [
  { valor: 'boe', etiqueta: 'BOE' },
  { valor: 'pisoscom', etiqueta: 'pisos.com' },
  { valor: 'solvia', etiqueta: 'Solvia' },
]

const ORDENES_VALIDOS: Orden[] = ['fecha', 'descuento', 'precio']

function numero(v: string | null): number | null {
  if (v == null || v.trim() === '') return null
  const n = Number(v)
  return Number.isFinite(n) && n >= 0 ? n : null
}

/** Lee filtros y orden de un query string (valores inválidos se ignoran). */
export function parseFiltros(search: string): { filtros: Filtros; orden: Orden } {
  const p = new URLSearchParams(search)
  const tipo = p.get('tipo')
  const fuente = p.get('fuente') ?? ''
  const orden = p.get('orden') as Orden | null
  return {
    filtros: {
      tipo: tipo === 'venta' || tipo === 'subasta' ? tipo : '',
      fuente: FUENTES.some((f) => f.valor === fuente) ? fuente : '',
      provincia: p.get('provincia') ?? '',
      municipio: p.get('municipio') ?? '',
      precioMin: numero(p.get('pmin')),
      precioMax: numero(p.get('pmax')),
      descuentoMin: numero(p.get('desc')),
      habitaciones: numero(p.get('hab')),
      soloCesionRemate: p.get('remate') === '1',
      texto: p.get('q') ?? '',
    },
    orden: orden && ORDENES_VALIDOS.includes(orden) ? orden : 'fecha',
  }
}

/** Query string (sin `?`) con solo los valores no por defecto. */
export function serializarFiltros(f: Filtros, orden: Orden): string {
  const p = new URLSearchParams()
  const set = (k: string, v: string | number | null) => {
    if (v !== null && v !== '') p.set(k, String(v))
  }
  set('tipo', f.tipo)
  set('fuente', f.fuente)
  set('provincia', f.provincia.trim())
  set('municipio', f.municipio.trim())
  set('pmin', f.precioMin)
  set('pmax', f.precioMax)
  set('desc', f.descuentoMin)
  set('hab', f.habitaciones)
  if (f.soloCesionRemate) p.set('remate', '1')
  set('q', f.texto.trim())
  if (orden !== 'fecha') p.set('orden', orden)
  return p.toString()
}

export function contarActivos(f: Filtros): number {
  return (Object.keys(FILTROS_VACIOS) as (keyof Filtros)[]).filter((k) => {
    const v = f[k]
    return typeof v === 'string' ? v.trim() !== FILTROS_VACIOS[k] : v !== FILTROS_VACIOS[k]
  }).length
}

/** Métodos de PostgREST que usamos; cada uno devuelve el mismo builder. */
interface ConsultaFiltrable {
  eq(columna: string, valor: string | boolean): this
  gte(columna: string, valor: number): this
  lte(columna: string, valor: number): this
  ilike(columna: string, patron: string): this
  or(filtros: string): this
}

/** Quita caracteres con significado en patrones ilike y en la sintaxis de `.or()`. */
function limpiarPatron(s: string): string {
  return s
    .replace(/[%_*,()\\"]/g, ' ')
    .trim()
    .replace(/\s+/g, ' ')
}

/** Aplica los filtros a una consulta de `listings`. Se ejecutan en Supabase, no en cliente. */
export function aplicarFiltros<Q>(consulta: Q, f: Filtros): Q {
  // Q sin restricción: comprobar el builder de supabase-js contra la interfaz es demasiado profundo para tsc.
  let q = consulta as unknown as ConsultaFiltrable
  if (f.tipo) q = q.eq('is_auction', f.tipo === 'subasta')
  if (f.fuente) q = q.eq('source', f.fuente)
  const provincia = limpiarPatron(f.provincia)
  if (provincia) q = q.ilike('provincia', `%${provincia}%`)
  const municipio = limpiarPatron(f.municipio)
  if (municipio) q = q.ilike('municipio', `%${municipio}%`)
  if (f.precioMin != null) q = q.gte('effective_price', f.precioMin)
  if (f.precioMax != null) q = q.lte('effective_price', f.precioMax)
  if (f.descuentoMin != null) q = q.gte('discount', f.descuentoMin / 100)
  if (f.habitaciones != null) q = q.gte('rooms', f.habitaciones)
  if (f.soloCesionRemate) q = q.eq('is_cesion_remate', true)
  const texto = limpiarPatron(f.texto)
  if (texto) {
    const p = `%${texto}%`
    q = q.or(`title.ilike.${p},description.ilike.${p},municipio.ilike.${p}`)
  }
  return q as unknown as Q
}
