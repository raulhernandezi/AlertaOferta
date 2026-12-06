import { supabase } from './supabase'
import { clave } from './favorites'

/** Fila de la tabla `comments` (ver supabase/schema.sql). */
export interface Comentario {
  id: number
  user_name: string
  source: string
  source_id: string
  body: string
  created_at: string
}

/** Número de comentarios por anuncio, indexado por `clave(source, source_id)`. */
export type ConteoComentarios = Map<string, number>

export const COMENTARIO_MAX = 2000
const PAGINA = 1000

export type ResultadoComentario = { ok: true; texto: string } | { ok: false; error: string }

/** Recorta y valida (1 a 2000 caracteres, como el CHECK de la base, que también usa btrim). */
export function validarComentario(crudo: string): ResultadoComentario {
  const texto = crudo.trim()
  if (texto.length === 0) return { ok: false, error: 'Escribe un comentario antes de enviarlo.' }
  if (texto.length > COMENTARIO_MAX) {
    return { ok: false, error: `El comentario no puede superar los ${COMENTARIO_MAX} caracteres.` }
  }
  return { ok: true, texto }
}

/** Cuenta las filas (solo source/source_id) por anuncio. */
export function contarComentarios(
  filas: { source: string; source_id: string }[],
): ConteoComentarios {
  const mapa: ConteoComentarios = new Map()
  for (const f of filas) {
    const k = clave(f.source, f.source_id)
    mapa.set(k, (mapa.get(k) ?? 0) + 1)
  }
  return mapa
}

/**
 * Conteos de todos los anuncios en una sola consulta (paginada solo si superan el límite de
 * filas de PostgREST), en lugar de una petición por tarjeta. Solo baja dos columnas por fila.
 */
export async function fetchConteos(): Promise<ConteoComentarios> {
  const filas: { source: string; source_id: string }[] = []
  for (let desde = 0; ; desde += PAGINA) {
    const { data, error } = await supabase
      .from('comments')
      .select('source, source_id')
      .order('id')
      .range(desde, desde + PAGINA - 1)
    if (error) throw new Error(error.message)
    const lote = (data ?? []) as { source: string; source_id: string }[]
    filas.push(...lote)
    if (lote.length < PAGINA) break
  }
  return contarComentarios(filas)
}

/** Comentarios de un anuncio, del más antiguo al más reciente. */
export async function fetchComentarios(source: string, sourceId: string): Promise<Comentario[]> {
  const { data, error } = await supabase
    .from('comments')
    .select('id, user_name, source, source_id, body, created_at')
    .eq('source', source)
    .eq('source_id', sourceId)
    .order('created_at')
    .order('id')
  if (error) throw new Error(error.message)
  return (data ?? []) as Comentario[]
}

export async function anadirComentario(
  usuario: string,
  source: string,
  sourceId: string,
  texto: string,
): Promise<Comentario> {
  const { data, error } = await supabase
    .from('comments')
    .insert({ user_name: usuario, source, source_id: sourceId, body: texto })
    .select('id, user_name, source, source_id, body, created_at')
    .single()
  if (error) throw new Error(error.message)
  return data as Comentario
}

/**
 * Borra un comentario por id. La política RLS de anon NO distingue autor (no hay login):
 * "solo los tuyos" lo impone la interfaz (ver `esPropio`), no la base de datos.
 */
export async function borrarComentario(id: number): Promise<void> {
  const { error } = await supabase.from('comments').delete().eq('id', id)
  if (error) throw new Error(error.message)
}

export function esPropio(c: Pick<Comentario, 'user_name'>, usuario: string): boolean {
  return c.user_name === usuario
}

const fechaLarga = new Intl.DateTimeFormat('es-ES', { dateStyle: 'long', timeStyle: 'short' })
const relativa = new Intl.RelativeTimeFormat('es', { numeric: 'auto' })

/** Fecha absoluta en español, para `title` / `<time>`. */
export function fechaAbsoluta(iso: string): string {
  const d = new Date(iso)
  return Number.isNaN(d.getTime()) ? '' : fechaLarga.format(d)
}

/** "hace 3 horas", "ayer"… y, pasada una semana, la fecha absoluta. */
export function fechaRelativa(iso: string, ahora: Date = new Date()): string {
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return ''
  const seg = Math.round((d.getTime() - ahora.getTime()) / 1000)
  const abs = Math.abs(seg)
  if (abs < 60) return 'ahora mismo'
  if (abs < 3600) return relativa.format(Math.round(seg / 60), 'minute')
  if (abs < 86400) return relativa.format(Math.round(seg / 3600), 'hour')
  if (abs < 7 * 86400) return relativa.format(Math.round(seg / 86400), 'day')
  return fechaLarga.format(d)
}
