import { useSyncExternalStore } from 'react'
import { EVENTO_DETALLE, PARAM_ANUNCIO } from '../lib/detalle'

function suscribir(cb: () => void) {
  window.addEventListener('popstate', cb)
  window.addEventListener(EVENTO_DETALLE, cb)
  return () => {
    window.removeEventListener('popstate', cb)
    window.removeEventListener(EVENTO_DETALLE, cb)
  }
}

/** Valor crudo de `?anuncio=` (string estable, apto para useSyncExternalStore). */
export function useClaveDetalle(): string | null {
  return useSyncExternalStore(suscribir, () =>
    new URLSearchParams(window.location.search).get(PARAM_ANUNCIO),
  )
}
