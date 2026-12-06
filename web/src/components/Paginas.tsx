import { useLayoutEffect, useRef, useState } from 'react'
import { useClaveDetalle } from '../hooks/useClaveDetalle'
import { tomarContexto } from '../lib/detalle'
import ListingsList from './ListingsList'
import ListingDetailHost from './ListingDetailHost'

/**
 * Alterna entre el listado y la página de detalle (`?anuncio=`).
 * El listado se queda montado (oculto) mientras se ve un anuncio: así conserva lo ya cargado y
 * la posición de scroll, y "Volver" no repite peticiones. Si se entra por enlace directo al
 * detalle, el listado no se monta hasta que se vuelve a él.
 */
export default function Paginas() {
  const abierto = useClaveDetalle() !== null
  const [listaMontada, setListaMontada] = useState(!abierto)
  if (!abierto && !listaMontada) setListaMontada(true)
  const anterior = useRef(abierto)

  // El navegador no debe restaurar el scroll por su cuenta: lo gestionamos al cambiar de vista.
  useLayoutEffect(() => {
    const previo = window.history.scrollRestoration
    window.history.scrollRestoration = 'manual'
    return () => {
      window.history.scrollRestoration = previo
    }
  }, [])

  useLayoutEffect(() => {
    if (abierto === anterior.current) return
    anterior.current = abierto
    if (abierto) {
      window.scrollTo(0, 0)
      return
    }
    const c = tomarContexto()
    window.scrollTo(0, c?.scrollY ?? 0)
    if (c?.foco?.isConnected) {
      c.foco.focus({ preventScroll: true })
    } else {
      const principal = document.querySelector<HTMLElement>('main')
      if (principal) {
        if (!principal.hasAttribute('tabindex')) principal.setAttribute('tabindex', '-1')
        principal.focus({ preventScroll: true })
      }
    }
  }, [abierto])

  return (
    <>
      {listaMontada && (
        <div hidden={abierto}>
          <h1 className="solo-lectores">Anuncios</h1>
          <ListingsList />
        </div>
      )}
      <ListingDetailHost />
    </>
  )
}
