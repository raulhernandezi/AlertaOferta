import { use, useCallback, useEffect, useRef, useState, type FormEvent } from 'react'
import { UserContext } from '../context/userContextValue'
import { useComments } from '../hooks/useComments'
import {
  anadirComentario,
  borrarComentario,
  COMENTARIO_MAX,
  esPropio,
  fetchComentarios,
  fechaAbsoluta,
  fechaRelativa,
  validarComentario,
  type Comentario,
} from '../lib/comments'

/** Hilo de comentarios de un anuncio. Montar con `key` por anuncio. */
export default function CommentsThread({ source, sourceId }: { source: string; sourceId: string }) {
  // Sin <UserProvider> (p. ej. el detalle suelto en tests) el hilo no se muestra.
  const usuario = use(UserContext)?.name
  const conteo = useComments()
  const [lista, setLista] = useState<Comentario[]>([])
  const [cargando, setCargando] = useState(true)
  const [errorCarga, setErrorCarga] = useState<string | null>(null)
  const [intento, setIntento] = useState(0)
  const [texto, setTexto] = useState('')
  const [errorForm, setErrorForm] = useState<string | null>(null)
  const [errorBorrado, setErrorBorrado] = useState<string | null>(null)
  const [enviando, setEnviando] = useState(false)
  const [confirmando, setConfirmando] = useState<number | null>(null)
  const temporal = useRef(0)
  const fijar = conteo?.fijar
  const ajustar = conteo?.ajustar

  useEffect(() => {
    if (!usuario) return
    let vigente = true
    fetchComentarios(source, sourceId).then(
      (filas) => {
        if (!vigente) return
        // Conserva los comentarios optimistas aún en vuelo (id negativo).
        setLista((previa) => [...filas, ...previa.filter((c) => c.id < 0)])
        setCargando(false)
        setErrorCarga(null)
        fijar?.(source, sourceId, filas.length)
      },
      (e: unknown) => {
        if (!vigente) return
        setErrorCarga(e instanceof Error ? e.message : String(e))
        setCargando(false)
      },
    )
    return () => {
      vigente = false
    }
  }, [source, sourceId, intento, fijar, usuario])

  const reintentar = useCallback(() => {
    setCargando(true)
    setErrorCarga(null)
    setIntento((n) => n + 1)
  }, [])

  if (!usuario) return null
  const restantes = COMENTARIO_MAX - texto.length
  const sufijo = `${source}-${sourceId}`

  async function enviar(e: FormEvent) {
    e.preventDefault()
    if (enviando || !usuario) return
    const r = validarComentario(texto)
    if (!r.ok) {
      setErrorForm(r.error)
      return
    }
    setErrorForm(null)
    setEnviando(true)
    const id = --temporal.current
    const provisional: Comentario = {
      id,
      user_name: usuario,
      source,
      source_id: sourceId,
      body: r.texto,
      created_at: new Date().toISOString(),
    }
    setLista((l) => [...l, provisional])
    setTexto('')
    ajustar?.(source, sourceId, 1)
    try {
      const real = await anadirComentario(usuario, source, sourceId, r.texto)
      setLista((l) => l.map((c) => (c.id === id ? real : c)))
    } catch {
      // Reversión: se quita el provisional y se devuelve el texto para reintentar.
      setLista((l) => l.filter((c) => c.id !== id))
      ajustar?.(source, sourceId, -1)
      setTexto((actual) => (actual === '' ? r.texto : actual))
      setErrorForm('No se pudo publicar el comentario. Inténtalo de nuevo.')
    } finally {
      setEnviando(false)
    }
  }

  async function borrar(c: Comentario) {
    setConfirmando(null)
    setErrorBorrado(null)
    const indice = lista.findIndex((x) => x.id === c.id)
    setLista((l) => l.filter((x) => x.id !== c.id))
    ajustar?.(source, sourceId, -1)
    try {
      await borrarComentario(c.id)
    } catch {
      // Reversión: vuelve a su posición original.
      setLista((l) => {
        if (l.some((x) => x.id === c.id)) return l
        const copia = [...l]
        copia.splice(Math.min(Math.max(indice, 0), copia.length), 0, c)
        return copia
      })
      ajustar?.(source, sourceId, 1)
      setErrorBorrado('No se pudo borrar el comentario. Inténtalo de nuevo.')
    }
  }

  return (
    <section className="comentarios" aria-labelledby={`comentarios-t-${sufijo}`}>
      <h3 id={`comentarios-t-${sufijo}`}>
        Comentarios{!cargando && !errorCarga ? ` (${lista.length})` : ''}
      </h3>

      {cargando && <p role="status">Cargando comentarios…</p>}
      {errorCarga && (
        <p role="alert" className="comentarios-error">
          No se pudieron cargar los comentarios.{' '}
          <button type="button" className="boton boton-secundario" onClick={reintentar}>
            Reintentar
          </button>
        </p>
      )}
      {!cargando && !errorCarga && lista.length === 0 && (
        <p className="comentarios-vacio">Aún no hay comentarios. ¡Sé el primero!</p>
      )}

      {lista.length > 0 && (
        <ul className="comentarios-lista">
          {lista.map((c) => (
            <li key={c.id} className="comentario">
              <div className="comentario-cabecera">
                <strong>{esPropio(c, usuario) ? `${c.user_name} (tú)` : c.user_name}</strong>
                <time dateTime={c.created_at} title={fechaAbsoluta(c.created_at)}>
                  {fechaRelativa(c.created_at)}
                </time>
              </div>
              {/* Siempre como texto: React escapa el contenido, nunca HTML. */}
              <p className="comentario-texto">{c.body}</p>
              {esPropio(c, usuario) && c.id > 0 && (
                <div className="comentario-acciones">
                  {confirmando === c.id ? (
                    <>
                      <span>¿Borrar este comentario?</span>
                      <button type="button" className="boton" onClick={() => void borrar(c)}>
                        Sí, borrar
                      </button>
                      <button
                        type="button"
                        className="boton boton-secundario"
                        onClick={() => setConfirmando(null)}
                      >
                        Cancelar
                      </button>
                    </>
                  ) : (
                    <button
                      type="button"
                      className="boton boton-secundario"
                      aria-label={`Borrar comentario de ${c.user_name}`}
                      onClick={() => setConfirmando(c.id)}
                    >
                      Borrar
                    </button>
                  )}
                </div>
              )}
            </li>
          ))}
        </ul>
      )}
      {errorBorrado && (
        <p role="alert" className="comentarios-error">
          {errorBorrado}
        </p>
      )}

      <form className="comentarios-form" onSubmit={(e) => void enviar(e)} noValidate>
        <label htmlFor={`comentario-nuevo-${sufijo}`}>Añadir un comentario</label>
        <textarea
          id={`comentario-nuevo-${sufijo}`}
          value={texto}
          rows={3}
          onChange={(e) => {
            setTexto(e.target.value)
            setErrorForm(null)
          }}
          aria-invalid={errorForm ? true : undefined}
        />
        <div className="comentarios-form-pie">
          <span className={restantes < 0 ? 'comentarios-contador excedido' : 'comentarios-contador'}>
            {texto.length} / {COMENTARIO_MAX}
          </span>
          <button type="submit" className="boton" disabled={enviando || restantes < 0}>
            {enviando ? 'Publicando…' : 'Publicar'}
          </button>
        </div>
        {errorForm && (
          <p role="alert" className="comentarios-error">
            {errorForm}
          </p>
        )}
      </form>
    </section>
  )
}
