import ListingsPreview from './components/ListingsPreview'

export default function App() {
  return (
    <>
      <header className="cabecera">
        <h1>Pisos baratos</h1>
      </header>
      <main className="contenedor">
        <h2>Últimos anuncios</h2>
        <ListingsPreview />
      </main>
    </>
  )
}
