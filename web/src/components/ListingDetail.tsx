import { useEffect, useRef, type ReactNode } from 'react'
import { createPortal } from 'react-dom'
import FavoriteButton from './FavoriteButton'
import FavoritedBy from './FavoritedBy'
import { badgesDe } from '../lib/badges'
import { CHECKLIST_CESION_REMATE, SOURCE_NAMES, camposSubasta, urlSegura } from '../lib/detalleDatos'
import { formatEuros, formatNumero, formatPorcentaje } from '../lib/format'
import type { Listing } from '../types'

const FOCUSABLES =
  'a[href], button:not([disabled]), input, select, textarea, [tabindex]:not([tabindex="-1"])'

interface Props {
  anuncio: Listing | null
  cargando?: boolean
  error?: string | null
  onCerrar: () => void
  onReintentar?: () => void
  /** Hueco para secciones añadidas después (p. ej. comentarios, AO-17). */
  children?: ReactNode
}

function fecha(iso: string): string {
  const d = new Date(iso)
  return Number.isNaN(d.getTime()) ? iso : d.toLocaleDateString('es-ES')
}

/** Diálogo modal con todos los datos del anuncio. */
export default function ListingDetail({
  anuncio: a,
  cargando,
  error,
  onCerrar,
  onReintentar,
  children,
}: Props) {
  const fondo = useRef<HTMLDivElement>(null)
  const dialogo = useRef<HTMLDivElement>(null)
  const cerrar = useRef<HTMLButtonElement>(null)
  const alCerrar = useRef(onCerrar)
  useEffect(() => {
    alCerrar.current = onCerrar
  })

  // Fondo inerte y sin scroll mientras el modal está abierto.
  useEffect(() => {
    const propio = fondo.current
    const tocados: { el: Element; inert: boolean; oculto: string | null }[] = []
    for (const el of Array.from(document.body.children)) {
      if (el === propio || el.tagName === 'SCRIPT') continue
      tocados.push({ el, inert: el.hasAttribute('inert'), oculto: el.getAttribute('aria-hidden') })
      el.setAttribute('inert', '')
      el.setAttribute('aria-hidden', 'true')
    }
    const overflow = document.body.style.overflow
    document.body.style.overflow = 'hidden'
    return () => {
      document.body.style.overflow = overflow
      for (const t of tocados) {
        if (!t.inert) t.el.removeAttribute('inert')
        if (t.oculto === null) t.el.removeAttribute('aria-hidden')
        else t.el.setAttribute('aria-hidden', t.oculto)
      }
    }
  }, [])

  // Foco al abrir y restauración al cerrar (sin foco previo útil, se va al contenido principal).
  // Va después del efecto del fondo inerte: su limpieza debe ejecutarse con el fondo ya activo.
  useEffect(() => {
    const previo = document.activeElement as HTMLElement | null
    cerrar.current?.focus()
    return () => {
      if (previo && previo !== document.body && previo.isConnected) {
        previo.focus()
        return
      }
      const principal = document.querySelector<HTMLElement>('main')
      if (principal) {
        if (!principal.hasAttribute('tabindex')) principal.setAttribute('tabindex', '-1')
        principal.focus()
      }
    }
  }, [])

  // Esc y trampa de Tab a nivel de documento: valen aunque el foco esté en <body>.
  useEffect(() => {
    function onKeyDown(e: globalThis.KeyboardEvent) {
      if (e.key === 'Escape') {
        e.preventDefault()
        alCerrar.current()
        return
      }
      if (e.key !== 'Tab' || !dialogo.current) return
      const els = [...dialogo.current.querySelectorAll<HTMLElement>(FOCUSABLES)]
      if (els.length === 0) return
      const primero = els[0]
      const ultimo = els[els.length - 1]
      const activo = document.activeElement
      const dentro = dialogo.current.contains(activo)
      if (!dentro) {
        e.preventDefault()
        ;(e.shiftKey ? ultimo : primero).focus()
      } else if (e.shiftKey && activo === primero) {
        e.preventDefault()
        ultimo.focus()
      } else if (!e.shiftKey && activo === ultimo) {
        e.preventDefault()
        primero.focus()
      }
    }
    document.addEventListener('keydown', onKeyDown)
    return () => document.removeEventListener('keydown', onKeyDown)
  }, [])

  const nombre = a ? (a.title ?? `${a.source} ${a.source_id}`) : 'Detalle del anuncio'

  return createPortal(
    <div
      ref={fondo}
      className="detalle-fondo"
      onMouseDown={(e) => {
        if (e.target === e.currentTarget) onCerrar()
      }}
    >
      <div
        ref={dialogo}
        className="detalle"
        role="dialog"
        aria-modal="true"
        aria-labelledby="detalle-titulo"
      >
        <div className="detalle-cabecera">
          <h2 id="detalle-titulo">{nombre}</h2>
          <button ref={cerrar} type="button" className="boton" onClick={onCerrar}>
            Cerrar
          </button>
        </div>

        {cargando && (
          <p className="aviso" role="status">
            Cargando anuncio…
          </p>
        )}

        {error && (
          <div className="aviso aviso-error" role="alert">
            <p>No se pudo cargar el anuncio: {error}</p>
            {onReintentar && (
              <button type="button" className="boton" onClick={onReintentar}>
                Reintentar
              </button>
            )}
          </div>
        )}

        {!cargando && !error && !a && (
          <p className="aviso" role="status">
            No se encontró el anuncio. Puede que ya no exista.
          </p>
        )}

        {a && <Contenido a={a}>{children}</Contenido>}
      </div>
    </div>,
    document.body,
  )
}

function Contenido({ a, children }: { a: Listing; children?: ReactNode }) {
  const badges = badgesDe(a)
  const precio = a.effective_price ?? a.price
  const cargas =
    a.is_auction && a.price != null && a.effective_price != null && a.effective_price > a.price
      ? a.effective_price - a.price
      : null
  const ubicacion = [a.municipio, a.provincia].filter(Boolean).join(', ') || 'Ubicación desconocida'
  const subasta = camposSubasta(a.auction_fields)
  const fuente = SOURCE_NAMES[a.source] ?? a.source

  return (
    <div className="detalle-cuerpo">
      {a.photo_url && <img className="detalle-foto" src={a.photo_url} alt={a.title ?? 'Foto'} />}

      {badges.length > 0 && (
        <ul className="badges" aria-label="Etiquetas">
          {badges.map((b) => (
            <li key={b.clave} className={`badge badge-${b.tipo}`}>
              {b.texto}
            </li>
          ))}
        </ul>
      )}

      <div className="detalle-favorito">
        <FavoriteButton source={a.source} sourceId={a.source_id} />
        <FavoritedBy source={a.source} sourceId={a.source_id} />
      </div>

      <p className="meta">
        📍 {ubicacion}
        {a.postal_code ? ` (${a.postal_code})` : ''}
      </p>

      <dl className="detalle-datos">
        <dt>Precio</dt>
        <dd className="precio">{precio != null ? formatEuros(precio) : 'Desconocido'}</dd>
        {a.m2 != null && (
          <>
            <dt>Superficie</dt>
            <dd>{formatNumero(a.m2)} m²</dd>
          </>
        )}
        {a.eur_m2 != null && (
          <>
            <dt>Precio por m²</dt>
            <dd>{formatNumero(a.eur_m2)} €/m²</dd>
          </>
        )}
        {a.discount != null && (
          <>
            <dt>Frente al mercado</dt>
            <dd>
              {formatPorcentaje(a.discount)} bajo mercado
              {a.ref_eur_m2 != null && ` (referencia ${formatNumero(a.ref_eur_m2)} €/m²)`}
            </dd>
          </>
        )}
        {a.rooms != null && (
          <>
            <dt>Habitaciones</dt>
            <dd>{a.rooms}</dd>
          </>
        )}
        {a.property_type && (
          <>
            <dt>Tipo</dt>
            <dd>{a.property_type}</dd>
          </>
        )}
        <dt>Fuente</dt>
        <dd>{fuente}</dd>
        <dt>Detectado</dt>
        <dd>{fecha(a.first_seen)}</dd>
      </dl>

      {a.is_cesion_remate && (
        <section className="detalle-seccion detalle-remate" aria-labelledby="det-remate">
          <h3 id="det-remate">⚖️ Cesión de remate</h3>
          <p>Antes de pagar:</p>
          <ul>
            {CHECKLIST_CESION_REMATE.map((t) => (
              <li key={t}>{t}</li>
            ))}
          </ul>
        </section>
      )}

      {a.is_auction && (
        <section className="detalle-seccion" aria-labelledby="det-subasta">
          <h3 id="det-subasta">🔨 Subasta</h3>
          <dl className="detalle-datos">
            <dt>Valor de subasta</dt>
            <dd>{a.price != null ? formatEuros(a.price) : 'Desconocido'}</dd>
            {cargas != null && (
              <>
                <dt>Cargas</dt>
                <dd>{formatEuros(cargas)}</dd>
              </>
            )}
            {subasta.map((f) => (
              <Fila key={f.clave} etiqueta={f.etiqueta} valor={f.valor} />
            ))}
          </dl>
        </section>
      )}

      {a.warnings.length > 0 && (
        <section className="detalle-seccion" aria-labelledby="det-avisos">
          <h3 id="det-avisos">Avisos</h3>
          <ul className="detalle-avisos">
            {a.warnings.map((w) => (
              <li key={w}>⚠️ {w}</li>
            ))}
          </ul>
        </section>
      )}

      <section className="detalle-seccion" aria-labelledby="det-desc">
        <h3 id="det-desc">Descripción</h3>
        {a.description ? (
          <p className="detalle-descripcion">{a.description}</p>
        ) : (
          <p className="meta">Sin descripción.</p>
        )}
      </section>

      {urlSegura(a.url) && (
        <p>
          <a className="boton" href={urlSegura(a.url)!}target="_blank" rel="noopener noreferrer">
            Ver en {fuente}
          </a>
        </p>
      )}

      {/* Aquí se montan las secciones añadidas después (comentarios: AO-17). */}
      <div className="detalle-extra">{children}</div>
    </div>
  )
}

function Fila({ etiqueta, valor }: { etiqueta: string; valor: string }) {
  return (
    <>
      <dt>{etiqueta}</dt>
      <dd>{valor}</dd>
    </>
  )
}
