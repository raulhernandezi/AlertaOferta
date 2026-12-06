import { cleanup, render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

const api = vi.hoisted(() => ({
  fetchFavoritos: vi.fn(),
  anadirFavorito: vi.fn(),
  quitarFavorito: vi.fn(),
}))
vi.mock('../lib/favorites', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../lib/favorites')>()),
  ...api,
}))
vi.mock('../lib/supabase', () => ({ supabase: {} }))

import { FavoritesProvider } from '../context/FavoritesContext'
import FavoritedBy from './FavoritedBy'
import FavoriteButton from './FavoriteButton'
import { agruparFavoritos } from '../lib/favorites'

function montar() {
  return render(
    <FavoritesProvider usuario="Ana">
      <FavoriteButton source="boe" sourceId="1" />
      <FavoritedBy source="boe" sourceId="1" />
    </FavoritesProvider>,
  )
}

beforeEach(() => {
  Object.values(api).forEach((m) => m.mockReset())
  api.fetchFavoritos.mockResolvedValue(
    agruparFavoritos([{ user_name: 'Luis', source: 'boe', source_id: '1' }]),
  )
})
afterEach(cleanup)

describe('FavoriteButton', () => {
  it('carga los favoritos una vez y muestra quién lo tiene guardado', async () => {
    montar()
    expect(await screen.findByText('♥ Guardado por: Luis')).toBeTruthy()
    expect(api.fetchFavoritos).toHaveBeenCalledTimes(1)
  })

  it('guarda de forma optimista y llama a la API', async () => {
    let resolver!: () => void
    api.anadirFavorito.mockReturnValue(new Promise<void>((r) => (resolver = r)))
    montar()
    await screen.findByText('♥ Guardado por: Luis')
    await userEvent.click(screen.getByRole('button', { name: 'Guardar en favoritos' }))
    // Antes de que responda el servidor la UI ya refleja el cambio.
    expect(screen.getByRole('button', { name: 'Quitar de favoritos' })).toBeTruthy()
    expect(screen.getByText('♥ Guardado por: tú, Luis')).toBeTruthy()
    resolver()
    expect(api.anadirFavorito).toHaveBeenCalledWith('Ana', 'boe', '1')
  })

  it('revierte y avisa si falla el alta', async () => {
    api.anadirFavorito.mockRejectedValue(new Error('RLS'))
    montar()
    await screen.findByText('♥ Guardado por: Luis')
    await userEvent.click(screen.getByRole('button', { name: 'Guardar en favoritos' }))
    await waitFor(() => expect(screen.getByRole('alert').textContent).toMatch(/No se pudo/))
    expect(screen.getByRole('button', { name: 'Guardar en favoritos' })).toBeTruthy()
    expect(screen.getByText('♥ Guardado por: Luis')).toBeTruthy()
  })

  it('quita el favorito propio y revierte si falla la baja', async () => {
    api.fetchFavoritos.mockResolvedValue(
      agruparFavoritos([{ user_name: 'Ana', source: 'boe', source_id: '1' }]),
    )
    api.quitarFavorito.mockRejectedValue(new Error('RLS'))
    montar()
    await userEvent.click(await screen.findByRole('button', { name: 'Quitar de favoritos' }))
    await waitFor(() => expect(screen.getByRole('alert')).toBeTruthy())
    expect(screen.getByRole('button', { name: 'Quitar de favoritos' })).toBeTruthy()
    expect(api.quitarFavorito).toHaveBeenCalledWith('Ana', 'boe', '1')
  })
})
