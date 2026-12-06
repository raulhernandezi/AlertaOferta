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
import { EVENTO_DETALLE, cerrarDetalle, textoAClave, urlConAnuncio } from '../lib/detalle'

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

  it('Esc y Tab siguen funcionando si el foco está en el body', async () => {
    const onCerrar = vi.fn()
    const user = userEvent.setup()
    render(<ListingDetail anuncio={anuncio()} onCerrar={onCerrar} />)
    ;(document.activeElement as HTMLElement).blur()
    expect(document.activeElement).toBe(document.body)
    await user.tab()
    expect(screen.getByRole('dialog').contains(document.activeElement)).toBe(true)
    ;(document.activeElement as HTMLElement).blur()
    await user.keyboard('{Escape}')
    expect(onCerrar).toHaveBeenCalledOnce()
  })

  it('atrapa Tab y Shift+Tab en los extremos', async () => {
    const user = userEvent.setup()
    render(<ListingDetail anuncio={anuncio()} onCerrar={() => {}} />)
    const d = screen.getByRole('dialog')
    const enfocables = d.querySelectorAll<HTMLElement>('a[href], button')
    const primero = enfocables[0]
    const ultimo = enfocables[enfocables.length - 1]
    expect(document.activeElement).toBe(primero)
    await user.tab({ shift: true })
    expect(document.activeElement).toBe(ultimo)
    await user.tab()
    expect(document.activeElement).toBe(primero)
  })

  it('deja el fondo inerte y sin scroll, y lo restaura al cerrar', () => {
    document.body.innerHTML = '<div id="root"></div>'
    const raiz = document.getElementById('root')!
    const { unmount } = render(<ListingDetail anuncio={anuncio()} onCerrar={() => {}} />, {
      container: raiz.appendChild(document.createElement('div')),
    })
    expect(raiz.hasAttribute('inert')).toBe(true)
    expect(raiz.getAttribute('aria-hidden')).toBe('true')
    expect(document.body.style.overflow).toBe('hidden')
    unmount()
    expect(raiz.hasAttribute('inert')).toBe(false)
    expect(raiz.hasAttribute('aria-hidden')).toBe(false)
    expect(document.body.style.overflow).toBe('')
  })

  it('restaura el foco en el elemento que abrió el diálogo', () => {
    const boton = document.createElement('button')
    document.body.appendChild(boton)
    boton.focus()
    const { unmount } = render(<ListingDetail anuncio={anuncio()} onCerrar={() => {}} />)
    expect(document.activeElement).not.toBe(boton)
    unmount()
    expect(document.activeElement).toBe(boton)
    boton.remove()
  })

  it('solo enlaza URLs http(s)', () => {
    render(<ListingDetail anuncio={anuncio({ url: 'javascript:alert(1)' })} onCerrar={() => {}} />)
    expect(screen.queryByRole('link', { name: /Ver en/ })).toBeNull()
  })

  it('muestra el botón de favorito dentro del detalle (sin provider no pinta nada)', () => {
    render(<ListingDetail anuncio={anuncio()} onCerrar={() => {}} />)
    expect(screen.queryByRole('button', { name: /favoritos/ })).toBeNull()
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

describe('cerrarDetalle', () => {
  it('sin estado de historial quita solo el parámetro y avisa', () => {
    window.history.replaceState(null, '', '/?f=1&anuncio=boe%3Ax#h')
    const avisos = vi.fn()
    window.addEventListener(EVENTO_DETALLE, avisos)
    cerrarDetalle()
    window.removeEventListener(EVENTO_DETALLE, avisos)
    expect(window.location.search).toBe('?f=1')
    expect(window.location.hash).toBe('#h')
    expect(avisos).toHaveBeenCalledOnce()
  })
})

describe('ListingDetailHost', () => {
  it('no muestra nada sin parámetro', () => {
    render(<ListingDetailHost />)
    expect(screen.queryByRole('dialog')).toBeNull()
  })

  it('abre desde la tarjeta, refresca los datos y cierra restaurando URL y foco', async () => {
    const user = userEvent.setup()
    window.history.replaceState(null, '', '/?otro=1#h')
    let resolver: (a: Listing) => void = () => {}
    fetchListing.mockReturnValue(new Promise<Listing>((r) => (resolver = r)))
    render(
      <main>
        <ul>
          <ListingCard anuncio={anuncio({ description: 'Vieja' })} />
        </ul>
        <ListingDetailHost />
      </main>,
    )
    const enlace = screen.getByRole('link', { name: 'Ver detalle' })
    expect(enlace.getAttribute('href')).toContain('otro=1')
    expect(enlace.getAttribute('href')).toContain('#h')
    await user.click(enlace)
    // Mientras llega el fresco se ve la copia de la tarjeta.
    expect(screen.getByRole('dialog')).toBeTruthy()
    expect(screen.getByText('Vieja')).toBeTruthy()
    expect(window.location.search).toContain('anuncio=')
    expect(window.location.search).toContain('otro=1')
    expect(window.history.state).toEqual({ detalleAbierto: true })
    resolver(anuncio({ description: 'Nueva' }))
    expect(await screen.findByText('Nueva')).toBeTruthy()
    expect(fetchListing).toHaveBeenCalledOnce()

    await user.keyboard('{Escape}')
    await vi.waitFor(() => expect(screen.queryByRole('dialog')).toBeNull())
    expect(window.location.search).toBe('?otro=1')
    expect(window.location.hash).toBe('#h')
    expect(document.activeElement).toBe(enlace)
  })

  it('el botón Atrás cierra el detalle', async () => {
    const user = userEvent.setup()
    fetchListing.mockResolvedValue(anuncio())
    render(
      <>
        <ListingCard anuncio={anuncio()} />
        <ListingDetailHost />
      </>,
    )
    await user.click(screen.getByRole('link', { name: 'Ver detalle' }))
    expect(screen.getByRole('dialog')).toBeTruthy()
    window.history.back()
    await vi.waitFor(() => expect(screen.queryByRole('dialog')).toBeNull())
    expect(window.location.search).toBe('')
  })

  it('tras una recarga (history.state con marca) no usa datos guardados: pide el anuncio', async () => {
    window.history.replaceState({ detalleAbierto: true }, '', '/?anuncio=boe%3ASUB-JA-1%232')
    fetchListing.mockResolvedValue(anuncio({ description: 'Fresca' }))
    render(<ListingDetailHost />)
    expect(screen.getByText('Cargando anuncio…').getAttribute('role')).toBe('status')
    expect(await screen.findByText('Fresca')).toBeTruthy()
  })

  it('enlace directo con # y otros parámetros: cerrar conserva el resto y enfoca el contenido', async () => {
    window.history.replaceState(null, '', '/?f=1&anuncio=boe%3Ax#seccion')
    fetchListing.mockResolvedValue(anuncio())
    const user = userEvent.setup()
    render(
      <main>
        <ListingDetailHost />
      </main>,
    )
    await screen.findByText('Descripción completa del piso.')
    await user.click(screen.getByRole('button', { name: 'Cerrar' }))
    expect(screen.queryByRole('dialog')).toBeNull()
    expect(window.location.search).toBe('?f=1')
    expect(window.location.hash).toBe('#seccion')
    expect(document.activeElement).toBe(document.querySelector('main'))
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
