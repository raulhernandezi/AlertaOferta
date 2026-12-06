import { useCallback, useState, type FormEvent } from 'react'
import { useUser } from '../hooks/useUser'

interface Props {
  /** Si se pasa, se muestra el botón "Cancelar" (cambio de usuario) y se llama al guardar o cancelar. */
  onDone?: () => void
}

export default function NamePrompt({ onDone }: Props) {
  const { name, usuarios, errorUsuarios, recargarUsuarios, setName } = useUser()
  const [valor, setValor] = useState(name ?? '')
  const [error, setError] = useState<string | null>(null)
  // Al aparecer el formulario el foco pasa al título para que se anuncie el cambio de pantalla.
  const enfocarTitulo = useCallback((el: HTMLHeadingElement | null) => el?.focus(), [])

  const enviar = (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault()
    const err = setName(valor)
    setError(err)
    if (!err) onDone?.()
  }

  if (errorUsuarios !== null) {
    return (
      <main className="contenedor">
        <div className="tarjeta nombre-form">
          <h2 ref={enfocarTitulo} tabIndex={-1}>
            No se pudo cargar la lista de usuarios
          </h2>
          <p role="alert" className="error-campo">
            {errorUsuarios}
          </p>
          <div className="acciones">
            <button type="button" className="boton" onClick={recargarUsuarios}>
              Reintentar
            </button>
            {onDone && (
              <button type="button" className="boton boton-secundario" onClick={onDone}>
                Cancelar
              </button>
            )}
          </div>
        </div>
      </main>
    )
  }

  if (usuarios === null) {
    return (
      <main className="contenedor">
        <p className="meta" role="status">
          Cargando usuarios…
        </p>
      </main>
    )
  }

  return (
    <main className="contenedor">
      <form className="tarjeta nombre-form" onSubmit={enviar} noValidate>
        <h2 ref={enfocarTitulo} tabIndex={-1}>
          {name ? 'Cambiar de usuario' : '¿Quién eres?'}
        </h2>
        <p className="meta">
          Sin contraseña: solo usamos tu usuario para marcar tus favoritos y comentarios.
        </p>
        <fieldset className="usuarios-lista" aria-describedby={error ? 'nombre-error' : undefined}>
          <legend>Usuario</legend>
          {usuarios.map((u) => (
            <label key={u} className="usuario-opcion">
              <input
                type="radio"
                name="usuario"
                value={u}
                checked={valor === u}
                onChange={() => {
                  setValor(u)
                  setError(null)
                }}
              />
              <span>{u}</span>
            </label>
          ))}
        </fieldset>
        {error && (
          <p id="nombre-error" role="alert" className="error-campo">
            {error}
          </p>
        )}
        <div className="acciones">
          <button type="submit" className="boton">
            {name ? 'Guardar' : 'Entrar'}
          </button>
          {onDone && (
            <button type="button" className="boton boton-secundario" onClick={onDone}>
              Cancelar
            </button>
          )}
        </div>
      </form>
    </main>
  )
}
