import { useLayoutEffect, useRef, useState } from 'react'
import { FavoritesProvider } from './context/FavoritesContext'
import { CommentsProvider } from './context/CommentsContext'
import Paginas from './components/Paginas'
import NamePrompt from './components/NamePrompt'
import { useUser } from './hooks/useUser'

function Marca() {
  return (
    <a className="marca" href={import.meta.env.BASE_URL}>
      <svg className="marca-icono" viewBox="0 0 24 24" aria-hidden="true">
        <path d="M3 11.5 12 4l9 7.5V20a1 1 0 0 1-1 1h-5v-6H9v6H4a1 1 0 0 1-1-1z" />
      </svg>
      Pisos baratos
    </a>
  )
}

export default function App() {
  const { name } = useUser()
  const [cambiando, setCambiando] = useState(false)
  // Al cambiar de nombre la app queda montada (oculta) para no perder lo cargado ni el scroll.
  const scrollGuardado = useRef<number | null>(null)
  const botonCambiar = useRef<HTMLButtonElement>(null)
  const cambiar = () => {
    scrollGuardado.current = window.scrollY
    setCambiando(true)
  }
  useLayoutEffect(() => {
    if (!cambiando && scrollGuardado.current !== null) {
      // Al cerrar el selector el foco vuelve al botón que lo abrió.
      botonCambiar.current?.focus({ preventScroll: true })
      window.scrollTo(0, scrollGuardado.current)
      scrollGuardado.current = null
    }
  }, [cambiando])

  // Sin nombre no se renderiza nada más (ni se hacen peticiones a Supabase).
  if (!name) {
    return (
      <>
        <header className="cabecera">
          <div className="cabecera-interior">
            <Marca />
          </div>
        </header>
        <NamePrompt />
      </>
    )
  }

  return (
    <>
      <header className="cabecera">
        <div className="cabecera-interior">
          <Marca />
          <div className="usuario">
            <span className="usuario-nombre">Hola, {name}</span>
            <button
              ref={botonCambiar}
              type="button"
              className="boton boton-cabecera"
              onClick={cambiar}
            >
              Cambiar usuario
            </button>
          </div>
        </div>
      </header>
      {cambiando && <NamePrompt onDone={() => setCambiando(false)} />}
      <main className="contenedor" hidden={cambiando}>
        <FavoritesProvider key={name} usuario={name}>
          <CommentsProvider>
            <Paginas />
          </CommentsProvider>
        </FavoritesProvider>
      </main>
    </>
  )
}
