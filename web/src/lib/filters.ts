import municipiosJson from '../data/municipios.json'
import {
  aplicarFiltroFavoritos,
  SELECT_CON_FAVORITOS,
  type FiltroFavoritos,
} from './favorites'
import type { Orden } from './listings'

/** Provincias y municipios para los desplegables (generado por scripts/build_web_data.py). */
export interface ProvinciaDatos {
  /** Código INE de 2 dígitos: es lo que `listings.provincia` guarda. */
  codigo: string
  nombre: string
  /** Nombres de uso ("La Adrada"), tal como `listings.municipio` los guarda. */
  municipios: string[]
}
export const PROVINCIAS: ProvinciaDatos[] = municipiosJson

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
  /** Código INE de provincia ("28"); '' = todas. */
  provincia: string
  /** Nombre exacto del municipio dentro de la provincia elegida; '' = todos. */
  municipio: string
  precioMin: number | null
  precioMax: number | null
  /** Descuento mínimo sobre mercado, en porcentaje (0-100). */
  descuentoMin: number | null
  /** Mínimo de habitaciones. */
  habitaciones: number | null
  soloCesionRemate: boolean
  texto: string
  /** Filtro de favoritos (AO-16): todos / míos / de otros socios. */
  favoritos: FiltroFavoritos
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
  favoritos: 'todos',
}

export const FUENTES: { valor: string; etiqueta: string }[] = [
  { valor: 'boe', etiqueta: 'BOE' },
  { valor: 'pisoscom', etiqueta: 'pisos.com' },
  { valor: 'solvia', etiqueta: 'Solvia' },
]

const ORDENES_VALIDOS: Orden[] = ['fecha', 'descuento', 'precio']

/** Número >= 0; 0 equivale a "sin filtro" (null), así no excluye anuncios con valores nulos. */
function numero(v: string | null): number | null {
  if (v == null || v.trim() === '') return null
  const n = Number(v)
  return Number.isFinite(n) && n > 0 ? n : null
}

/** Lee filtros y orden de un query string (valores inválidos se ignoran). */
export function parseFiltros(search: string): { filtros: Filtros; orden: Orden } {
  const p = new URLSearchParams(search)
  const tipo = p.get('tipo')
  const fuente = p.get('fuente') ?? ''
  const orden = p.get('orden') as Orden | null
  const fav = p.get('fav')
  const provincia = PROVINCIAS.find((x) => x.codigo === p.get('provincia'))
  const municipio = p.get('municipio') ?? ''
  return {
    filtros: {
      tipo: tipo === 'venta' || tipo === 'subasta' ? tipo : '',
      fuente: FUENTES.some((f) => f.valor === fuente) ? fuente : '',
      provincia: provincia?.codigo ?? '',
      // Un municipio solo es válido dentro de su provincia.
      municipio: provincia?.municipios.includes(municipio) ? municipio : '',
      precioMin: numero(p.get('pmin')),
      precioMax: numero(p.get('pmax')),
      descuentoMin: numero(p.get('desc')),
      habitaciones: numero(p.get('hab')),
      soloCesionRemate: p.get('remate') === '1',
      texto: p.get('q') ?? '',
      favoritos: fav === 'mios' || fav === 'otros' ? fav : 'todos',
    },
    orden: orden && ORDENES_VALIDOS.includes(orden) ? orden : 'fecha',
  }
}

/** Query string (sin `?`) con solo los valores no por defecto. */
export function serializarFiltros(f: Filtros, orden: Orden): string {
  const p = new URLSearchParams()
  const set = (k: string, v: string | number | null) => {
    if (v !== null && v !== '' && v !== 0) p.set(k, String(v))
  }
  set('tipo', f.tipo)
  set('fuente', f.fuente)
  set('provincia', f.provincia)
  set('municipio', f.municipio)
  set('pmin', f.precioMin)
  set('pmax', f.precioMax)
  set('desc', f.descuentoMin)
  set('hab', f.habitaciones)
  if (f.soloCesionRemate) p.set('remate', '1')
  set('q', f.texto.trim())
  if (f.favoritos !== 'todos') p.set('fav', f.favoritos)
  if (orden !== 'fecha') p.set('orden', orden)
  return p.toString()
}

export function contarActivos(f: Filtros): number {
  return (Object.keys(FILTROS_VACIOS) as (keyof Filtros)[]).filter((k) => {
    const v = f[k]
    if (typeof v === 'number') return v > 0
    return typeof v === 'string' ? v.trim() !== FILTROS_VACIOS[k] : v !== FILTROS_VACIOS[k]
  }).length
}

/** Parámetros de la URL que gestiona este módulo; el resto (p. ej. `anuncio`) no se toca. */
export const CLAVES_URL = [
  'tipo',
  'fuente',
  'provincia',
  'municipio',
  'pmin',
  'pmax',
  'desc',
  'hab',
  'remate',
  'q',
  'fav',
  'orden',
]

/** Query string resultante de aplicar filtros y orden sobre `search`, conservando claves ajenas. */
export function fusionarEnQuery(search: string, f: Filtros, orden: Orden): string {
  const p = new URLSearchParams(search)
  for (const k of CLAVES_URL) p.delete(k)
  for (const [k, v] of new URLSearchParams(serializarFiltros(f, orden))) p.set(k, v)
  return p.toString()
}

/** Métodos de PostgREST que usamos; cada uno devuelve el mismo builder. */
interface ConsultaFiltrable {
  eq(columna: string, valor: string | boolean): this
  neq(columna: string, valor: string): this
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

/** Nombre de provincia para mostrar: acepta el código INE ("28"); otro valor se devuelve tal cual. */
export function nombreProvincia(valor: string | null): string | null {
  if (!valor) return null
  return PROVINCIAS.find((p) => p.codigo === valor)?.nombre ?? valor
}

/** Aplica los filtros a una consulta de `listings`. Se ejecutan en Supabase, no en cliente. */
export function aplicarFiltros<Q>(consulta: Q, f: Filtros, usuario = ''): Q {
  // Q sin restricción: comprobar el builder de supabase-js contra la interfaz es demasiado profundo para tsc.
  let q = consulta as unknown as ConsultaFiltrable
  if (f.tipo) q = q.eq('is_auction', f.tipo === 'subasta')
  if (f.fuente) q = q.eq('source', f.fuente)
  // Igualdad exacta con lo que guarda el scraper (código de provincia y nombre de uso).
  if (f.provincia) q = q.eq('provincia', f.provincia)
  if (f.municipio) q = q.eq('municipio', f.municipio)
  if (f.precioMin) q = q.gte('effective_price', f.precioMin)
  if (f.precioMax != null) q = q.lte('effective_price', f.precioMax)
  if (f.descuentoMin) q = q.gte('discount', f.descuentoMin / 100)
  if (f.habitaciones) q = q.gte('rooms', f.habitaciones)
  if (f.soloCesionRemate) q = q.eq('is_cesion_remate', true)
  const texto = limpiarPatron(f.texto)
  if (texto) {
    const p = `%${texto}%`
    q = q.or(`title.ilike.${p},description.ilike.${p},municipio.ilike.${p}`)
  }
  // Sin usuario no hay "mis favoritos": se ignora el filtro.
  return aplicarFiltroFavoritos(q, usuario ? f.favoritos : 'todos', usuario) as unknown as Q
}

/** Con 'mios'/'otros' la consulta necesita el join con `favorites` (ver `lib/favorites.ts`). */
export function selectListados(f: Filtros, usuario = ''): string {
  return usuario && f.favoritos !== 'todos' ? SELECT_CON_FAVORITOS : '*'
}
