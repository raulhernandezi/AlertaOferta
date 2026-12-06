import { nombreProvincia } from '../lib/filters'
import { formatEuros, formatNumero, formatPorcentaje } from '../lib/format'
import type { Listing } from '../types'
import { badgesDe } from '../lib/badges'
import { urlSegura } from '../lib/detalleDatos'
import { abrirDetalle, urlConAnuncio } from '../lib/detalle'
import FavoriteButton from './FavoriteButton'
import FavoritedBy from './FavoritedBy'
import CommentCount from './CommentCount'

export default function ListingCard({ anuncio: a }: { anuncio: Listing }) {
  const precio = a.effective_price ?? a.price
  const titulo = a.title ?? `${a.source} ${a.source_id}`
  const ubicacion = [a.municipio, nombreProvincia(a.provincia)].filter(Boolean).join(', ') || 'Ubicación desconocida'
  const badges = badgesDe(a)

  return (
    <li className="tarjeta" data-testid="tarjeta">
      <div className="tarjeta-foto">
        {a.photo_url ? (
          <img src={a.photo_url} alt={titulo} loading="lazy" />
        ) : (
          <div className="tarjeta-sin-foto" role="img" aria-label="Sin foto">
            Sin foto
          </div>
        )}
        <div className="favorito-posicion">
          <FavoriteButton source={a.source} sourceId={a.source_id} />
        </div>
        {a.discount != null && a.discount > 0 && (
          <span className="tarjeta-descuento">{formatPorcentaje(a.discount)} bajo mercado</span>
        )}
      </div>
      <div className="tarjeta-cuerpo">
        {badges.length > 0 && (
          <ul className="badges" aria-label="Etiquetas">
            {badges.map((b) => (
              <li key={b.clave} className={`badge badge-${b.tipo}`}>
                {b.texto}
              </li>
            ))}
          </ul>
        )}
        <h3>
          {urlSegura(a.url) ? (
            <a href={urlSegura(a.url)!}target="_blank" rel="noopener noreferrer">
              {titulo}
            </a>
          ) : (
            titulo
          )}
        </h3>
        <p className="meta">📍 {ubicacion}</p>
        <p className="precio">{precio != null ? formatEuros(precio) : 'Precio desconocido'}</p>
        <p className="meta">
          {[
            a.m2 != null ? `${formatNumero(a.m2)} m²` : null,
            a.eur_m2 != null ? `${formatNumero(a.eur_m2)} €/m²` : null,
            a.rooms != null ? `${a.rooms} hab.` : null,
          ]
            .filter(Boolean)
            .join(' · ') || 'Sin datos de superficie'}
        </p>
        <a
          className="boton tarjeta-detalle"
          href={urlConAnuncio(a)}
          onClick={(e) => {
            if (e.ctrlKey || e.metaKey || e.shiftKey || e.button !== 0) return
            e.preventDefault()
            abrirDetalle(a)
          }}
        >
          Ver detalle
        </a>
        <FavoritedBy source={a.source} sourceId={a.source_id} />
        <CommentCount source={a.source} sourceId={a.source_id} />
      </div>
    </li>
  )
}
