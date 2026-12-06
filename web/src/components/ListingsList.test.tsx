import { cleanup, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { Listing } from '../types'

const fetchListings = vi.hoisted(() => vi.fn())
const countListings = vi.hoisted(() => vi.fn())
vi.mock('../lib/listings', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../lib/listings')>()),
  fetchListings,
  countListings,
}))
vi.mock('../lib/supabase', () => ({ supabase: {} }))

import ListingsList from './ListingsList'
import { TAMANO_PAGINA } from '../lib/listings'

function anuncio(n: number, extra: Partial<Listing> = {}): Listing {
  return {
    source: 'pisoscom',
    source_id: String(n),
    url: `https://ejemplo.es/${n}`,
    title: `Piso ${n}`,
    municipio: 'Getafe',
    provincia: 'Madrid',
    postal_code: null,
    price: 100000,
    effective_price: 100000,
    m2: 80,
    eur_m2: 1250,
    rooms: 3,
    property_type: 'piso',
    discount: 0.25,
    ref_eur_m2: 1700,
    is_auction: false,
    is_cesion_remate: false,
    origen: null,
    tags: [],
    warnings: [],
    photo_url: `https://ejemplo.es/${n}.jpg`,
    description: null,
    auction_fields: null,
    status: 'ok',
    first_seen: '2026-01-01T00:00:00Z',
    last_seen: '2026-01-01T00:00:00Z',
    ...extra,
  }
}

beforeEach(() => {
  fetchListings.mockReset()
  countListings.mockReset()
  countListings.mockResolvedValue(7)
  window.history.replaceState(null, '', '/')
})
afterEach(cleanup)

describe('ListingsList', () => {
  it('muestra el estado de carga y luego las tarjetas', async () => {
    fetchListings.mockResolvedValue([anuncio(1)])
    render(<ListingsList />)
    expect(screen.getByText('Cargando anuncios…')).toBeTruthy()
    const tarjeta = await screen.findByTestId('tarjeta')
    const t = within(tarjeta)
    expect(t.getByText(/100\.000\s€/)).toBeTruthy()
    expect(t.getByText(/80 m² · 1250 €\/m² · 3 hab\./)).toBeTruthy()
    expect(t.getByText('25 % bajo mercado')).toBeTruthy()
    expect(t.getByText(/Getafe, Madrid/)).toBeTruthy()
    const img = tarjeta.querySelector('img')
    expect(img?.getAttribute('alt')).toBe('') // decorativa: el título ya es el texto del enlace
    expect(img?.getAttribute('src')).toBeTruthy()
    expect(t.getByRole('heading', { level: 2, name: 'Piso 1' })).toBeTruthy()
  })

  it('usa un placeholder si no hay foto y muestra los badges', async () => {
    fetchListings.mockResolvedValue([
      anuncio(2, {
        photo_url: null,
        price: 70000,
        effective_price: 80000,
        is_auction: true,
        origen: 'judicial',
        is_cesion_remate: true,
        source: 'solvia',
        tags: ['ventaflash'],
      }),
    ])
    render(<ListingsList />)
    const t = within(await screen.findByTestId('tarjeta'))
    expect(t.getByRole('img', { name: 'Sin foto' })).toBeTruthy()
    for (const texto of [
      '⭐ Estrella',
      'Subasta · Judicial',
      'Cesión de remate',
      'Banco',
      'Venta flash',
    ]) {
      expect(t.getByText(texto)).toBeTruthy()
    }
    expect(t.getByText(/80\.000\s€/)).toBeTruthy()
  })

  it('estado vacío', async () => {
    fetchListings.mockResolvedValue([])
    render(<ListingsList />)
    expect(await screen.findByText('No hay anuncios que mostrar.')).toBeTruthy()
    expect(screen.queryByText('Cargar más')).toBeNull()
  })

  it('estado de error con reintento', async () => {
    fetchListings.mockRejectedValueOnce(new Error('sin red')).mockResolvedValueOnce([anuncio(1)])
    const user = userEvent.setup()
    render(<ListingsList />)
    expect((await screen.findByRole('alert')).textContent).toMatch(/sin red/)
    await user.click(screen.getByRole('button', { name: 'Reintentar' }))
    expect(await screen.findByTestId('tarjeta')).toBeTruthy()
    expect(screen.queryByRole('alert')).toBeNull()
  })

  it('pagina con "Cargar más" y lo oculta en la última página', async () => {
    const pagina1 = Array.from({ length: TAMANO_PAGINA }, (_, i) => anuncio(i))
    fetchListings.mockResolvedValueOnce(pagina1).mockResolvedValueOnce([anuncio(999)])
    const user = userEvent.setup()
    render(<ListingsList />)
    await screen.findAllByTestId('tarjeta')
    await user.click(screen.getByRole('button', { name: 'Cargar más' }))
    expect(await screen.findByText('Piso 999')).toBeTruthy()
    expect(screen.getAllByTestId('tarjeta')).toHaveLength(TAMANO_PAGINA + 1)
    expect(fetchListings).toHaveBeenLastCalledWith(expect.objectContaining({ pagina: 1 }))
    expect(screen.queryByRole('button', { name: 'Cargar más' })).toBeNull()
  })

  it('cambiar el orden reinicia el listado desde la primera página', async () => {
    fetchListings.mockResolvedValue([anuncio(1)])
    const user = userEvent.setup()
    render(<ListingsList />)
    await screen.findByTestId('tarjeta')
    await user.selectOptions(screen.getByLabelText('Ordenar por'), 'precio')
    await screen.findByTestId('tarjeta')
    expect(fetchListings).toHaveBeenLastCalledWith(
      expect.objectContaining({ orden: 'precio', pagina: 0 }),
    )
  })

  it('muestra el contador de resultados', async () => {
    fetchListings.mockResolvedValue([anuncio(1)])
    render(<ListingsList />)
    expect(await screen.findByText('7 resultados')).toBeTruthy()
  })

  it('restaura los filtros desde la URL y los pasa a la consulta', async () => {
    window.history.replaceState(null, '', '/?tipo=subasta&pmax=90000&remate=1&orden=precio')
    fetchListings.mockResolvedValue([anuncio(1)])
    render(<ListingsList />)
    await screen.findByTestId('tarjeta')
    expect(fetchListings).toHaveBeenLastCalledWith(
      expect.objectContaining({
        orden: 'precio',
        filtros: expect.objectContaining({ tipo: 'subasta', precioMax: 90000, soloCesionRemate: true }),
      }),
    )
    expect((screen.getByLabelText('Tipo') as HTMLSelectElement).value).toBe('subasta')
    expect((screen.getByLabelText('Precio máximo (€)') as HTMLInputElement).value).toBe('90000')
  })

  it('cambiar un filtro actualiza la URL y reinicia la paginación', async () => {
    const pagina1 = Array.from({ length: TAMANO_PAGINA }, (_, i) => anuncio(i))
    fetchListings.mockResolvedValue(pagina1)
    const user = userEvent.setup()
    render(<ListingsList />)
    await screen.findAllByTestId('tarjeta')
    await user.click(screen.getByRole('button', { name: 'Cargar más' }))
    await waitFor(() => expect(fetchListings).toHaveBeenLastCalledWith(expect.objectContaining({ pagina: 1 })))

    await user.selectOptions(screen.getByLabelText('Fuente'), 'boe')
    await waitFor(() =>
      expect(fetchListings).toHaveBeenLastCalledWith(
        expect.objectContaining({ pagina: 0, filtros: expect.objectContaining({ fuente: 'boe' }) }),
      ),
    )
    expect(window.location.search).toBe('?fuente=boe')
    await waitFor(() => expect(screen.getAllByTestId('tarjeta')).toHaveLength(TAMANO_PAGINA))
  })

  it('el texto se aplica tras una pausa y "Limpiar filtros" lo restablece', async () => {
    fetchListings.mockResolvedValue([anuncio(1)])
    const user = userEvent.setup()
    render(<ListingsList />)
    await screen.findByTestId('tarjeta')
    await user.type(screen.getByLabelText('Buscar texto'), 'garaje')
    expect(fetchListings).not.toHaveBeenCalledWith(
      expect.objectContaining({ filtros: expect.objectContaining({ texto: 'garaje' }) }),
    )
    await waitFor(() => expect(window.location.search).toBe('?q=garaje'))

    await user.click(screen.getByRole('button', { name: /Limpiar filtros/ }))
    expect(window.location.search).toBe('')
    expect((screen.getByLabelText('Buscar texto') as HTMLInputElement).value).toBe('')
  })

  it('descarta la respuesta obsoleta de filtros anteriores', async () => {
    let resolverViejo!: (v: Listing[]) => void
    fetchListings
      .mockReturnValueOnce(new Promise((r) => (resolverViejo = r)))
      .mockResolvedValueOnce([anuncio(2)])
    const user = userEvent.setup()
    render(<ListingsList />)
    await user.selectOptions(screen.getByLabelText('Tipo'), 'venta')
    expect(await screen.findByText('Piso 2')).toBeTruthy()
    resolverViejo([anuncio(1)])
    await Promise.resolve()
    expect(screen.queryByText('Piso 1')).toBeNull()
    expect(screen.getByText('Piso 2')).toBeTruthy()
  })

  it('provincia y municipio son desplegables dependientes que guardan código y nombre', async () => {
    fetchListings.mockResolvedValue([anuncio(1)])
    const user = userEvent.setup()
    render(<ListingsList />)
    await screen.findByTestId('tarjeta')
    const municipio = screen.getByLabelText('Municipio') as HTMLSelectElement
    expect(municipio.disabled).toBe(true)
    await user.selectOptions(screen.getByLabelText('Provincia'), 'Ávila')
    expect(municipio.disabled).toBe(false)
    await user.selectOptions(municipio, 'La Adrada')
    await waitFor(() =>
      expect(fetchListings).toHaveBeenLastCalledWith(
        expect.objectContaining({
          filtros: expect.objectContaining({ provincia: '05', municipio: 'La Adrada' }),
        }),
      ),
    )
    expect(new URLSearchParams(window.location.search).get('provincia')).toBe('05')
    // Cambiar de provincia vacía el municipio.
    await user.selectOptions(screen.getByLabelText('Provincia'), 'Madrid')
    expect(municipio.value).toBe('')
  })

  it('conserva los parámetros ajenos de la URL al cambiar un filtro', async () => {
    window.history.replaceState(null, '', '/?anuncio=boe:1#x')
    fetchListings.mockResolvedValue([anuncio(1)])
    const user = userEvent.setup()
    render(<ListingsList />)
    await screen.findByTestId('tarjeta')
    await user.selectOptions(screen.getByLabelText('Tipo'), 'venta')
    expect(new URLSearchParams(window.location.search).get('anuncio')).toBe('boe:1')
    expect(window.location.search).toContain('tipo=venta')
    expect(window.location.hash).toBe('#x')
  })

  it('"Limpiar filtros" cancela el texto pendiente de aplicar', async () => {
    fetchListings.mockResolvedValue([anuncio(1)])
    const user = userEvent.setup()
    render(<ListingsList />)
    await screen.findByTestId('tarjeta')
    await user.selectOptions(screen.getByLabelText('Tipo'), 'venta')
    await user.type(screen.getByLabelText('Buscar texto'), 'garaje')
    await user.click(screen.getByRole('button', { name: /Limpiar filtros/ }))
    await new Promise((r) => setTimeout(r, 600))
    expect(window.location.search).toBe('')
    expect((screen.getByLabelText('Buscar texto') as HTMLInputElement).value).toBe('')
  })

  it('si falla el recuento lo indica en vez de quedarse contando', async () => {
    countListings.mockRejectedValue(new Error('sin red'))
    fetchListings.mockResolvedValue([anuncio(1)])
    render(<ListingsList />)
    expect(await screen.findByText('No se pudo contar los resultados')).toBeTruthy()
    expect(await screen.findByTestId('tarjeta')).toBeTruthy()
  })

  it('la tarjeta muestra el nombre de la provincia aunque se guarde el código INE', async () => {
    fetchListings.mockResolvedValue([
      anuncio(1, { municipio: 'La Adrada', provincia: '05' }),
      anuncio(2, { municipio: 'Getafe', provincia: 'Madrid' }),
    ])
    render(<ListingsList />)
    expect(await screen.findByText(/La Adrada, Ávila/)).toBeTruthy()
    expect(screen.getByText(/Getafe, Madrid/)).toBeTruthy()
  })
})
