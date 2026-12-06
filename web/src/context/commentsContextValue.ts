import { createContext } from 'react'
import type { ConteoComentarios } from '../lib/comments'

export interface CommentsContextValue {
  /** Comentarios por anuncio (clave `source:source_id`); ausente = 0. */
  conteos: ConteoComentarios
  /** Suma `delta` al conteo de un anuncio (alta/baja optimista desde el hilo). */
  ajustar: (source: string, sourceId: string, delta: number) => void
  /** Fija el conteo exacto (cuando el hilo ya cargó la lista real). */
  fijar: (source: string, sourceId: string, total: number) => void
}

export const CommentsContext = createContext<CommentsContextValue | null>(null)
