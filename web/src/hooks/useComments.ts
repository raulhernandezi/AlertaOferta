import { use } from 'react'
import { CommentsContext, type CommentsContextValue } from '../context/commentsContextValue'

/** Devuelve `null` fuera de <CommentsProvider> (los componentes se ocultan en ese caso). */
export function useComments(): CommentsContextValue | null {
  return use(CommentsContext)
}
