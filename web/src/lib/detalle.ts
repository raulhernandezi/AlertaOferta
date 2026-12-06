import { supabase } from './supabase'
import type { Listing } from '../types'

/** Parámetro propio de la URL del detalle; no pisa los filtros (AO-14) ni otros parámetros. */
export const PARAM_ANUNCIO = 'anuncio'
/** Evento propio para avisar de cambios de URL hechos con pushState/replaceState. */
export const EVENTO_DETALLE = 'detalle-anuncio'

export interface ClaveAnuncio {
  source: string
  source_id: string
}

/** `source` nunca contiene ":"; `source_id` sí podría (se corta en el primero). */
export function claveATexto(c: ClaveAnuncio): string {
  return `${c.source}:${c.source_id}`
}

export function textoAClave(texto: string | null): ClaveAnuncio | null {
  if (!texto) return null
  const i = texto.indexOf(':')
  if (i <= 0 || i === texto.length - 1) return null
  return { source: texto.slice(0, i), source_id: texto.slice(i + 1) }
}

/** URL actual con el parámetro del anuncio puesto (o quitado), conservando el resto. */
export function urlConAnuncio(clave: ClaveAnuncio | null): string {
  const url = new URL(window.location.href)
  if (clave) url.searchParams.set(PARAM_ANUNCIO, claveATexto(clave))
  else url.searchParams.delete(PARAM_ANUNCIO)
  return url.pathname + url.search + url.hash
}

/** En `history.state` solo se marca que el detalle lo abrimos nosotros (los datos no se guardan). */
interface EstadoHistorial {
  detalleAbierto?: boolean
}

/** Copia en memoria del anuncio abierto desde la tarjeta: se muestra mientras llega el fresco. */
let precargado: Listing | null = null

/** Posición del listado y elemento que abrió el detalle, para recuperarlos al volver. */
let contexto: { scrollY: number; foco: HTMLElement | null } | null = null

function guardarContexto() {
  const activo = document.activeElement
  contexto = {
    scrollY: window.scrollY,
    foco: activo instanceof HTMLElement && activo !== document.body ? activo : null,
  }
}

/** Devuelve (una sola vez) lo guardado al abrir el detalle; null si se llegó por enlace directo. */
export function tomarContexto() {
  const c = contexto
  contexto = null
  return c
}

function avisar() {
  window.dispatchEvent(new Event(EVENTO_DETALLE))
}

/** Abre el detalle añadiendo una entrada al historial (el botón Atrás lo cierra). */
export function abrirDetalle(anuncio: Listing) {
  precargado = anuncio
  guardarContexto()
  const estado: EstadoHistorial = { detalleAbierto: true }
  window.history.pushState(estado, '', urlConAnuncio(anuncio))
  avisar()
}

export function cerrarDetalle() {
  const estado = window.history.state as EstadoHistorial | null
  if (estado?.detalleAbierto) {
    // popstate actualizará la vista.
    window.history.back()
  } else {
    window.history.replaceState(null, '', urlConAnuncio(null))
    avisar()
  }
}

/** Copia en memoria (no sobrevive a recargas) del anuncio abierto desde la tarjeta. */
export function anuncioPrecargado(clave: ClaveAnuncio): Listing | null {
  const a = precargado
  return a && a.source === clave.source && a.source_id === clave.source_id ? a : null
}

/** Descarta la copia en memoria (al cerrar el detalle). */
export function olvidarPrecargado() {
  precargado = null
}

/** Pide siempre el anuncio fresco; solo anuncios aceptados (`status = 'ok'`). */
export async function fetchListing(clave: ClaveAnuncio): Promise<Listing | null> {
  const { data, error } = await supabase
    .from('listings')
    .select('*')
    .eq('source', clave.source)
    .eq('source_id', clave.source_id)
    .eq('status', 'ok')
    .order('last_seen', { ascending: false })
    .limit(1)
  if (error) throw new Error(error.message)
  return ((data ?? [])[0] as Listing | undefined) ?? null
}
