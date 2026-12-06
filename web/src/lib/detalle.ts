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

interface EstadoHistorial {
  detalleAbierto?: boolean
  anuncio?: Listing
}

function avisar() {
  window.dispatchEvent(new Event(EVENTO_DETALLE))
}

/** Abre el detalle añadiendo una entrada al historial (el botón Atrás lo cierra). */
export function abrirDetalle(anuncio: Listing) {
  const estado: EstadoHistorial = { detalleAbierto: true, anuncio }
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

/** Anuncio ya cargado guardado en el historial para la clave dada (evita una petición). */
export function anuncioEnHistorial(clave: ClaveAnuncio): Listing | null {
  const a = (window.history.state as EstadoHistorial | null)?.anuncio
  return a && a.source === clave.source && a.source_id === clave.source_id ? a : null
}

export async function fetchListing(clave: ClaveAnuncio): Promise<Listing | null> {
  const { data, error } = await supabase
    .from('listings')
    .select('*')
    .eq('source', clave.source)
    .eq('source_id', clave.source_id)
    .maybeSingle()
  if (error) throw new Error(error.message)
  return (data as Listing | null) ?? null
}
