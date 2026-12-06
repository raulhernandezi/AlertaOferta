import { useEffect, useRef, type ReactNode, type RefObject } from 'react'
import FavoriteButton from './FavoriteButton'
import FavoritedBy from './FavoritedBy'
import { badgesDe } from '../lib/badges'
import { CHECKLIST_CESION_REMATE, SOURCE_NAMES, camposSubasta, urlSegura } from '../lib/detalleDatos'
import { formatEuros, formatNumero, formatPorcentaje } from '../lib/format'
import type { Listing } from '../types'

interface Props {
  anuncio: Listing | null
  cargando?: boolean
  error?: string | null
  /** Vuelve al listado (con los mismos filtros y la misma posición de scroll). */
  onVolver: () => void
  onReintentar?: () => void
  /** Hueco para secciones añadidas después (p. ej. comentarios). */
  children?: ReactNode
}

function fecha(iso: string): string {
  const d = new Date(iso)
  return Number.isNaN(d.getTime()) ? iso : d.toLocaleDateString('es-ES')
}

/** Página de detalle del anuncio (vista completa; no es un modal). */
export default function ListingDetail({
  anuncio: a,
  cargando,
  error,
  onVolver,
  onReintentar,
  children,
}: Props) {
  const titulo = useRef<HTMLHeadingElement>(null)
  const nombre = a ? (a.title ?? `${a.source} ${a.source_id}`) : 'Detalle del anuncio'

  // Al entrar en la página el foco va al título: el lector de pantalla anuncia la vista nueva.
  useEffect(() => {
    titulo.current?.focus({ preventScroll: true })
  }, [])

  // Título de la pestaña acorde a la página; se restaura al volver.
  useEffect(() => {
    const previo = document.title
    if (a) document.title = `${nombre} · Pisos baratos`
    return () => {
      document.title = previo
    }
  }, [a, nombre])

  return (
    <article className="detalle" aria-labelledby="detalle-titulo">
      <nav className="detalle-nav" aria-label="Navegación del anuncio">
        <button type="button" className="boton boton-volver" onClick={onVolver}>
          <span aria-hidden="true">←</span> Volver al listado
        </button>
      </nav>

      {!a && (
        <h1 id="detalle-titulo" ref={titulo} tabIndex={-1} className="detalle-titulo">
          {nombre}
        </h1>
      )}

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

      {a && (
        <Contenido a={a} nombre={nombre} titulo={titulo}>
          {children}
        </Contenido>
      )}
    </article>
  )
}

function Contenido({
  a,
  nombre,
  titulo,
  children,
}: {
  a: Listing
  nombre: string
  titulo: RefObject<HTMLHeadingElement | null>
  children?: ReactNode
}) {
  const badges = badgesDe(a)
  const precio = a.effective_price ?? a.price
  const cargas =
    a.is_auction && a.price != null && a.effective_price != null && a.effective_price > a.price
      ? a.effective_price - a.price
      : null
  const ubicacion = [a.municipio, a.provincia].filter(Boolean).join(', ') || 'Ubicación desconocida'
  const subasta = camposSubasta(a.auction_fields)
  const fuente = SOURCE_NAMES[a.source] ?? a.source
  const enlace = urlSegura(a.url)

  return (
    <>
      <header className="detalle-encabezado">
        {badges.length > 0 && (
          <ul className="badges" aria-label="Etiquetas">
            {badges.map((b) => (
              <li key={b.clave} className={`badge badge-${b.tipo}`}>
                {b.texto}
              </li>
            ))}
          </ul>
        )}
        <h1 id="detalle-titulo" ref={titulo} tabIndex={-1} className="detalle-titulo">
          {nombre}
        </h1>
        <p className="meta">
          📍 {ubicacion}
          {a.postal_code ? ` (${a.postal_code})` : ''}
        </p>
      </header>

      <div className="detalle-rejilla">
        <div className="detalle-media">
          {a.photo_url ? (
            <img className="detalle-foto" src={a.photo_url} alt={a.title ?? 'Foto'} />
          ) : (
            <div className="detalle-foto detalle-sin-foto" role="img" aria-label="Sin foto">
              Sin foto
            </div>
          )}
        </div>

        <aside className="detalle-lateral" aria-label="Resumen del anuncio">
          <p className="detalle-precio precio">
            {precio != null ? formatEuros(precio) : 'Precio desconocido'}
          </p>
          {a.discount != null && a.discount > 0 && (
            <p className="etiqueta-descuento">{formatPorcentaje(a.discount)} bajo mercado</p>
          )}
          <dl className="detalle-datos">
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
            {a.discount != null && a.ref_eur_m2 != null && (
              <>
                <dt>Referencia de mercado</dt>
                <dd>{formatNumero(a.ref_eur_m2)} €/m²</dd>
              </>
            )}
            {a.discount != null && a.ref_eur_m2 == null && (
              <>
                <dt>Frente al mercado</dt>
                <dd>{formatPorcentaje(a.discount)} bajo mercado</dd>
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
          <div className="detalle-favorito">
            <FavoriteButton source={a.source} sourceId={a.source_id} />
            <FavoritedBy source={a.source} sourceId={a.source_id} />
          </div>
          {enlace && (
            <a className="boton boton-ancho" href={enlace} target="_blank" rel="noopener noreferrer">
              Ver en {fuente}
            </a>
          )}
        </aside>

        <div className="detalle-cuerpo">
          {a.is_cesion_remate && (
            <section className="detalle-seccion detalle-remate" aria-labelledby="det-remate">
              <h2 id="det-remate">⚖️ Cesión de remate</h2>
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
              <h2 id="det-subasta">🔨 Subasta</h2>
              <dl className="detalle-datos detalle-datos-ancho">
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
              <h2 id="det-avisos">Avisos</h2>
              <ul className="detalle-avisos">
                {a.warnings.map((w) => (
                  <li key={w}>⚠️ {w}</li>
                ))}
              </ul>
            </section>
          )}

          <section className="detalle-seccion" aria-labelledby="det-desc">
            <h2 id="det-desc">Descripción</h2>
            {a.description ? (
              <p className="detalle-descripcion">{a.description}</p>
            ) : (
              <p className="meta">Sin descripción.</p>
            )}
          </section>

          {/* Secciones añadidas desde fuera: comentarios. */}
          <div className="detalle-extra">{children}</div>
        </div>
      </div>
    </>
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
