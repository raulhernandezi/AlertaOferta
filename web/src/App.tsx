import { useState } from 'react'
import { FavoritesProvider } from './context/FavoritesContext'
import { CommentsProvider } from './context/CommentsContext'
import ListingsList from'./components/ListingsList'
import ListingDetailHost from './components/ListingDetailHost'
import NamePrompt from './components/NamePrompt'
import { useUser } from './hooks/useUser'

export default function App() {
  const { name } = useUser()
  const [cambiando, setCambiando] = useState(false)

  // Sin nombre no se renderiza nada más (ni se hacen peticiones a Supabase).
  if (!name) {
    return (
      <>
        <header className="cabecera">
          <h1>Pisos baratos</h1>
        </header>
        <NamePrompt />
      </>
    )
  }

  return (
    <>
      <header className="cabecera">
        <h1>Pisos baratos</h1>
        <div className="usuario">
          <span>Hola, {name}</span>
          <button type="button" className="boton boton-cabecera" onClick={() => setCambiando(true)}>
            Cambiar nombre
          </button>
        </div>
      </header>
      {cambiando ? (
        <NamePrompt onDone={() => setCambiando(false)} />
      ) : (
        <main className="contenedor">
          <h2>Anuncios</h2>
          <FavoritesProvider key={name} usuario={name}>
            <CommentsProvider>
              <ListingsList />
              <ListingDetailHost />
            </CommentsProvider>
          </FavoritesProvider>
        </main>
      )}
    </>
  )
}
