import { cleanup, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { Listing } from '../types'

const fetchListing = vi.hoisted(() => vi.fn())
const montaListado = vi.hoisted(() => vi.fn())
vi.mock('../lib/detalle', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../lib/detalle')>()),
  fetchListing,
}))
vi.mock('../lib/supabase', () => ({ supabase: {} }))
vi.mock('./ListingsList', async () => {
  const { default: Tarjeta } = await import('./ListingCard')
  return {
    default: () => {
      montaListado()
      return (
        <ul>
          <Tarjeta anuncio={anuncioBase} />
        </ul>
      )
    },
  }
})

import Paginas from './Paginas'

const anuncioBase = {
  source: 'boe',
  source_id: 'X1',
  title: 'Piso de prueba',
  tags: [],
  warnings: [],
  description: 'Texto',
  first_seen: '2026-01-01T00:00:00Z',
} as unknown as Listing

beforeEach(() => {
  fetchListing.mockReset()
  montaListado.mockClear()
  window.history.replaceState(null, '', '/')
  window.scrollTo = vi.fn() as unknown as typeof window.scrollTo
})
afterEach(cleanup)

describe('Paginas', () => {
  it('el listado sigue montado (oculto) en el detalle y al volver recupera el foco', async () => {
    fetchListing.mockResolvedValue(anuncioBase)
    const user = userEvent.setup()
    render(
      <main>
        <Paginas />
      </main>,
    )
    const enlace = screen.getByRole('link', { name: 'Piso de prueba' })
    await user.click(enlace)
    expect(await screen.findByRole('article')).toBeTruthy()
    expect(enlace.closest('[hidden]')).not.toBeNull()
    // Con el detalle abierto solo hay un h1 visible (el del listado queda oculto).
    expect(screen.getAllByRole('heading', { level: 1 })).toHaveLength(1)
    await user.click(screen.getByRole('button', { name: /Volver al listado/ }))
    await vi.waitFor(() => expect(screen.queryByRole('article')).toBeNull())
    expect(enlace.closest('[hidden]')).toBeNull()
    expect(document.activeElement).toBe(enlace)
    expect(window.scrollTo).toHaveBeenCalled()
  })

  it('con enlace directo no monta el listado hasta volver; Volver enfoca el contenido', async () => {
    window.history.replaceState(null, '', '/?f=1&anuncio=boe%3AX1')
    fetchListing.mockResolvedValue(anuncioBase)
    const user = userEvent.setup()
    render(
      <main>
        <Paginas />
      </main>,
    )
    expect(await screen.findByRole('article')).toBeTruthy()
    expect(montaListado).not.toHaveBeenCalled()
    await user.click(screen.getByRole('button', { name: /Volver al listado/ }))
    await vi.waitFor(() => expect(screen.queryByRole('article')).toBeNull())
    expect(montaListado).toHaveBeenCalled()
    expect(window.location.search).toBe('?f=1')
    expect(document.activeElement).toBe(document.querySelector('main'))
  })
})
