import { cleanup, render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { Listing } from '../types'

const fetchListing = vi.hoisted(() => vi.fn())
vi.mock('../lib/detalle', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../lib/detalle')>()),
  fetchListing,
}))
vi.mock('../lib/supabase', () => ({ supabase: {} }))

import ListingCard from './ListingCard'
import ListingDetail from './ListingDetail'
import ListingDetailHost from './ListingDetailHost'
import { camposSubasta } from '../lib/detalleDatos'
import { textoAClave, urlConAnuncio } from '../lib/detalle'

function anuncio(extra: Partial<Listing> = {}): Listing {
  return {
    source: 'boe',
    source_id: 'SUB-JA-1#2',
    url: 'https://ejemplo.es/1',
    title: 'Piso en Getafe',
    municipio: 'Getafe',
    provincia: 'Madrid',
    postal_code: '28901',
    price: 70000,
    effective_price: 80000,
    m2: 80,
    eur_m2: 1000,
    rooms: 3,
    property_type: 'Vivienda',
    discount: 0.3,
    ref_eur_m2: 1700,
    is_auction: true,
    is_cesion_remate: true,
    origen: 'judicial',
    tags: [],
    warnings: ['posesión no consta'],
    photo_url: null,
    description: 'Descripción completa del piso.',
    auction_fields: {
      origen: 'judicial',
      tasacion: 90000,
      deposito: '3.500,00 €',
      fecha_fin: '20-12-2026',
      direccion: 'Calle Mayor 1',
    },
    status: 'ok',
    first_seen: '2026-01-01T00:00:00Z',
    last_seen: '2026-01-01T00:00:00Z',
    ...extra,
  }
}

beforeEach(() => {
  fetchListing.mockReset()
  window.history.replaceState(null, '', '/')
})
afterEach(cleanup)

describe('ListingDetail', () => {
  it('muestra todos los datos, subasta, checklist, avisos y enlace seguro', () => {
    render(<ListingDetail anuncio={anuncio()} onCerrar={() => {}} />)
    const d = screen.getByRole('dialog', { name: 'Piso en Getafe' })
    const q = within(d)
    expect(q.getByText('Descripción completa del piso.')).toBeTruthy()
    expect(q.getByText('⚠️ posesión no consta')).toBeTruthy()
    expect(q.getByText(/90\.000\s€/)).toBeTruthy() // tasación
    expect(q.getByText('3.500,00 €')).toBeTruthy()
    expect(q.getByText('Calle Mayor 1')).toBeTruthy()
    expect(q.getByText(/10\.000\s€/)).toBeTruthy() // cargas
    expect(q.getByText(/Cesión de remate/, { selector: 'h3' })).toBeTruthy()
    const enlace = q.getByRole('link', { name: 'Ver en Subastas BOE' })
    expect(enlace.getAttribute('href')).toBe('https://ejemplo.es/1')
    expect(enlace.getAttribute('target')).toBe('_blank')
    expect(enlace.getAttribute('rel')).toBe('noopener noreferrer')
  })

  it('enfoca el botón Cerrar y se cierra con Esc', async () => {
    const onCerrar = vi.fn()
    const user = userEvent.setup()
    render(<ListingDetail anuncio={anuncio()} onCerrar={onCerrar} />)
    expect(document.activeElement).toBe(screen.getByRole('button', { name: 'Cerrar' }))
    await user.keyboard('{Escape}')
    expect(onCerrar).toHaveBeenCalledOnce()
  })

  it('renderiza el hueco para secciones futuras', () => {
    render(
      <ListingDetail anuncio={anuncio()} onCerrar={() => {}}>
        <p>Comentarios aquí</p>
      </ListingDetail>,
    )
    expect(screen.getByText('Comentarios aquí')).toBeTruthy()
  })
})

describe('camposSubasta', () => {
  it('ordena, etiqueta y omite vacíos y origen', () => {
    const f = camposSubasta({ origen: 'judicial', raro_campo: 'x', tasacion: 5, vacio: '' })
    expect(f.map((c) => c.etiqueta)).toEqual(['Tasación', 'Raro campo'])
  })
})

describe('URL del detalle', () => {
  it('conserva otros parámetros y round-trip de la clave', () => {
    window.history.replaceState(null, '', '/?provincia=28#x')
    const url = urlConAnuncio({ source: 'boe', source_id: 'SUB-1#2' })
    expect(url).toContain('provincia=28')
    expect(url).toContain('anuncio=boe%3ASUB-1%232')
    expect(textoAClave('boe:SUB-1#2')).toEqual({ source: 'boe', source_id: 'SUB-1#2' })
    expect(textoAClave('sin-dos-puntos')).toBeNull()
  })
})

describe('ListingDetailHost', () => {
  it('no muestra nada sin parámetro', () => {
    render(<ListingDetailHost />)
    expect(screen.queryByRole('dialog')).toBeNull()
  })

  it('abre desde la tarjeta sin pedir a Supabase y cierra restaurando la URL', async () => {
    const user = userEvent.setup()
    window.history.replaceState(null, '', '/?otro=1')
    render(
      <ul>
        <ListingCard anuncio={anuncio()} />
        <ListingDetailHost />
      </ul>,
    )
    await user.click(screen.getByRole('link', { name: 'Ver detalle' }))
    expect(screen.getByRole('dialog')).toBeTruthy()
    expect(window.location.search).toContain('anuncio=')
    expect(window.location.search).toContain('otro=1')
    expect(fetchListing).not.toHaveBeenCalled()
    await user.keyboard('{Escape}')
    await vi.waitFor(() => expect(screen.queryByRole('dialog')).toBeNull())
    expect(window.location.search).toBe('?otro=1')
  })

  it('con URL directa pide el anuncio por id: carga y luego datos', async () => {
    window.history.replaceState(null, '', '/?anuncio=boe%3ASUB-JA-1%232')
    fetchListing.mockResolvedValue(anuncio())
    render(<ListingDetailHost />)
    expect(screen.getByText('Cargando anuncio…')).toBeTruthy()
    expect(await screen.findByText('Descripción completa del piso.')).toBeTruthy()
    expect(fetchListing).toHaveBeenCalledWith({ source: 'boe', source_id: 'SUB-JA-1#2' })
  })

  it('muestra error con reintento y "no encontrado"', async () => {
    window.history.replaceState(null, '', '/?anuncio=boe%3Ax')
    fetchListing.mockRejectedValueOnce(new Error('sin red')).mockResolvedValueOnce(null)
    const user = userEvent.setup()
    render(<ListingDetailHost />)
    expect((await screen.findByRole('alert')).textContent).toMatch(/sin red/)
    await user.click(screen.getByRole('button', { name: 'Reintentar' }))
    expect(await screen.findByText(/No se encontró el anuncio/)).toBeTruthy()
  })
})
