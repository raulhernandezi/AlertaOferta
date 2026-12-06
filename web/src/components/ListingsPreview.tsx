import { useEffect, useState } from 'react'
import { supabase } from '../lib/supabase'
import type { Listing } from '../types'

const LIMITE = 5
const euros = new Intl.NumberFormat('es-ES', {
  style: 'currency',
  currency: 'EUR',
  maximumFractionDigits: 0,
})

type Estado =
  | { tipo: 'cargando' }
  | { tipo: 'error'; mensaje: string }
  | { tipo: 'ok'; anuncios: Listing[] }

export default function ListingsPreview() {
  const [estado, setEstado] = useState<Estado>({ tipo: 'cargando' })

  useEffect(() => {
    let activo = true
    supabase
      .from('listings')
      .select('*')
      .order('first_seen', { ascending: false })
      .limit(LIMITE)
      .then(
        ({ data, error }) => {
          if (!activo) return
          setEstado(
            error
              ? { tipo: 'error', mensaje: error.message }
              : { tipo: 'ok', anuncios: (data ?? []) as Listing[] },
          )
        },
        (e: unknown) => {
          if (activo) setEstado({ tipo: 'error', mensaje: String(e) })
        },
      )
    return () => {
      activo = false
    }
  }, [])

  if (estado.tipo === 'cargando') return <p className="aviso">Cargando anuncios…</p>
  if (estado.tipo === 'error')
    return (
      <p className="aviso aviso-error" role="alert">
        No se pudieron cargar los anuncios: {estado.mensaje}
      </p>
    )
  if (estado.anuncios.length === 0)
    return <p className="aviso">Todavía no hay anuncios.</p>

  return (
    <ul className="lista">
      {estado.anuncios.map((a) => {
        const precio = a.effective_price ?? a.price
        return (
          <li key={`${a.source}:${a.source_id}`} className="tarjeta">
            <h3>{a.title ?? `${a.source} ${a.source_id}`}</h3>
            <p className="meta">
              {[a.municipio, a.provincia].filter(Boolean).join(', ') || 'Ubicación desconocida'}
            </p>
            <p className="precio">
              {precio != null ? euros.format(precio) : 'Precio desconocido'}
              {a.m2 ? ` · ${a.m2} m²` : ''}
            </p>
          </li>
        )
      })}
    </ul>
  )
}
