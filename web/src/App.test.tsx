import { cleanup, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import App from './App'
import { UserProvider } from './context/UserContext'
import { CLAVE_USUARIO } from './lib/user'

vi.mock('./lib/supabase', () => ({ supabase: {} }))
const montaListings = vi.hoisted(() => vi.fn())
vi.mock('./components/ListingsList', () => ({
  default: () => {
    montaListings()
    return <p>listado</p>
  },
}))

vi.mock('./components/ListingDetailHost', () => ({ default: () => null }))

function montar() {
  return render(
    <UserProvider>
      <App />
    </UserProvider>,
  )
}

beforeEach(() => {
  localStorage.clear()
  montaListings.mockClear()
  window.scrollTo = vi.fn() as unknown as typeof window.scrollTo
})
afterEach(() => {
  cleanup()
  vi.restoreAllMocks()
})

describe('identificación por nombre', () => {
  it('sin nombre no se entra a la app', () => {
    montar()
    expect(screen.getByLabelText('Tu nombre')).toBeTruthy()
    expect(screen.queryByText('listado')).toBeNull()
    expect(montaListings).not.toHaveBeenCalled()
  })

  it('Enter envía, normaliza el nombre y persiste al recargar', async () => {
    const user = userEvent.setup()
    const { unmount } = montar()
    await user.type(screen.getByLabelText('Tu nombre'), '  Raúl   H  {Enter}')
    expect(screen.getByText('Hola, Raúl H')).toBeTruthy()
    expect(screen.getByText('listado')).toBeTruthy()
    expect(localStorage.getItem(CLAVE_USUARIO)).toBe('Raúl H')

    unmount()
    montar()
    expect(screen.getByText('Hola, Raúl H')).toBeTruthy()
    expect(screen.queryByLabelText('Tu nombre')).toBeNull()
  })

  it.each([
    ['vacío', ''],
    ['solo espacios', '    '],
  ])('rechaza nombre %s', async (_, texto) => {
    const user = userEvent.setup()
    montar()
    if (texto) await user.type(screen.getByLabelText('Tu nombre'), texto)
    await user.click(screen.getByRole('button', { name: 'Entrar' }))
    expect((await screen.findByRole('alert')).textContent).toMatch(/Escribe tu nombre/)
    expect(localStorage.getItem(CLAVE_USUARIO)).toBeNull()
    expect(montaListings).not.toHaveBeenCalled()
  })

  it('rechaza más de 50 caracteres y acepta exactamente 50', async () => {
    const user = userEvent.setup()
    montar()
    const campo = screen.getByLabelText('Tu nombre')
    await user.type(campo, 'a'.repeat(51))
    await user.click(screen.getByRole('button', { name: 'Entrar' }))
    expect((await screen.findByRole('alert')).textContent).toMatch(/50 caracteres/)
    expect(localStorage.getItem(CLAVE_USUARIO)).toBeNull()

    await user.clear(campo)
    await user.type(campo, 'a'.repeat(50))
    await user.click(screen.getByRole('button', { name: 'Entrar' }))
    expect(localStorage.getItem(CLAVE_USUARIO)).toBe('a'.repeat(50))
  })

  it('cambiar nombre precarga el actual, permite cancelar y guarda el nuevo', async () => {
    localStorage.setItem(CLAVE_USUARIO, 'Ana')
    const user = userEvent.setup()
    montar()
    expect(screen.getByText('Hola, Ana')).toBeTruthy()

    await user.click(screen.getByRole('button', { name: 'Cambiar nombre' }))
    const campo = screen.getByLabelText<HTMLInputElement>('Tu nombre')
    expect(campo.value).toBe('Ana')

    await user.click(screen.getByRole('button', { name: 'Cancelar' }))
    expect(screen.getByText('Hola, Ana')).toBeTruthy()

    await user.click(screen.getByRole('button', { name: 'Cambiar nombre' }))
    await user.clear(screen.getByLabelText('Tu nombre'))
    await user.type(screen.getByLabelText('Tu nombre'), 'Luis{Enter}')
    expect(screen.getByText('Hola, Luis')).toBeTruthy()
    expect(localStorage.getItem(CLAVE_USUARIO)).toBe('Luis')
  })

  it('un nombre guardado inválido se ignora', () => {
    localStorage.setItem(CLAVE_USUARIO, '   ')
    montar()
    expect(screen.getByLabelText('Tu nombre')).toBeTruthy()
  })

  it('funciona aunque localStorage no esté disponible', async () => {
    vi.spyOn(Storage.prototype, 'getItem').mockImplementation(() => {
      throw new Error('bloqueado')
    })
    vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => {
      throw new Error('bloqueado')
    })
    const user = userEvent.setup()
    montar()
    await user.type(screen.getByLabelText('Tu nombre'), 'Eva{Enter}')
    expect(screen.getByText('Hola, Eva')).toBeTruthy()
  })
})
