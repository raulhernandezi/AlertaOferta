import { useState, type FormEvent } from 'react'
import { useUser } from '../hooks/useUser'
import { NOMBRE_MAX } from '../lib/user'

interface Props {
  /** Si se pasa, se muestra el botón "Cancelar" (cambio de nombre) y se llama al guardar o cancelar. */
  onDone?: () => void
}

export default function NamePrompt({ onDone }: Props) {
  const { name, setName } = useUser()
  const [valor, setValor] = useState(name ?? '')
  const [error, setError] = useState<string | null>(null)

  const enviar = (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault()
    const err = setName(valor)
    setError(err)
    if (!err) onDone?.()
  }

  return (
    <main className="contenedor">
      <form className="tarjeta nombre-form" onSubmit={enviar} noValidate>
        <h2>{name ? 'Cambiar nombre' : '¿Cómo te llamas?'}</h2>
        <p className="meta">
          Sin contraseña: solo usamos tu nombre para marcar tus favoritos y comentarios.
        </p>
        <label htmlFor="nombre-usuario">Tu nombre</label>
        <input
          id="nombre-usuario"
          type="text"
          autoFocus
          autoComplete="nickname"
          value={valor}
          onChange={(e) => setValor(e.target.value)}
          aria-invalid={error !== null}
          aria-describedby={error ? 'nombre-error' : undefined}
        />
        <p className="meta contador">
          {valor.trim().length}/{NOMBRE_MAX}
        </p>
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
