import { cleanup, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import App from './App'
import { UserProvider } from './context/UserContext'
import { CLAVE_USUARIO } from './lib/user'

vi.mock('./lib/supabase', () => ({ supabase: {} }))
const fetchUsuarios = vi.hoisted(() => vi.fn())
vi.mock('./lib/usuarios', () => ({ fetchUsuarios }))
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
  fetchUsuarios.mockReset()
  fetchUsuarios.mockResolvedValue(['Jose', 'Puga', 'Raúl H', 'Raúl J'])
  window.scrollTo = vi.fn() as unknown as typeof window.scrollTo
})
afterEach(() => {
  cleanup()
  vi.restoreAllMocks()
})

describe('identificación por lista cerrada de usuarios', () => {
  it('sin usuario no se entra a la app y se ofrecen los de la tabla', async () => {
    montar()
    expect(await screen.findByRole('radio', { name: 'Jose' })).toBeTruthy()
    expect(screen.getAllByRole('radio').map((r) => (r as HTMLInputElement).value)).toEqual([
      'Jose',
      'Puga',
      'Raúl H',
      'Raúl J',
    ])
    expect(screen.queryByText('listado')).toBeNull()
    expect(montaListings).not.toHaveBeenCalled()
  })

  it('no hay campo de texto libre y sin elegir no se entra', async () => {
    const user = userEvent.setup()
    montar()
    await screen.findByRole('radio', { name: 'Jose' })
    expect(screen.queryByRole('textbox')).toBeNull()
    await user.click(screen.getByRole('button', { name: 'Entrar' }))
    expect((await screen.findByRole('alert')).textContent).toMatch(/Elige un usuario/)
    expect(localStorage.getItem(CLAVE_USUARIO)).toBeNull()
    expect(montaListings).not.toHaveBeenCalled()
  })

  it('elegir un usuario entra, persiste y sobrevive a recargar', async () => {
    const user = userEvent.setup()
    const { unmount } = montar()
    await user.click(await screen.findByRole('radio', { name: 'Raúl H' }))
    await user.click(screen.getByRole('button', { name: 'Entrar' }))
    expect(screen.getByText('Hola, Raúl H')).toBeTruthy()
    expect(screen.getByText('listado')).toBeTruthy()
    expect(localStorage.getItem(CLAVE_USUARIO)).toBe('Raúl H')

    unmount()
    montar()
    expect(await screen.findByText('Hola, Raúl H')).toBeTruthy()
  })

  it('mientras carga la lista no se monta la app aunque haya usuario guardado', async () => {
    localStorage.setItem(CLAVE_USUARIO, 'Jose')
    let resolver: (v: string[]) => void = () => {}
    fetchUsuarios.mockReturnValue(new Promise<string[]>((r) => (resolver = r)))
    montar()
    expect(screen.getByText('Cargando usuarios…')).toBeTruthy()
    expect(montaListings).not.toHaveBeenCalled()
    resolver(['Jose'])
    expect(await screen.findByText('Hola, Jose')).toBeTruthy()
  })

  it('un usuario guardado que ya no está en la tabla vuelve a pedirse', async () => {
    localStorage.setItem(CLAVE_USUARIO, 'Ana')
    montar()
    expect(await screen.findByRole('radio', { name: 'Jose' })).toBeTruthy()
    expect(screen.queryByText('Hola, Ana')).toBeNull()
    expect(montaListings).not.toHaveBeenCalled()
  })

  it('cambiar usuario precarga el actual, permite cancelar y guarda el nuevo', async () => {
    localStorage.setItem(CLAVE_USUARIO, 'Puga')
    const user = userEvent.setup()
    montar()
    expect(await screen.findByText('Hola, Puga')).toBeTruthy()

    await user.click(screen.getByRole('button', { name: 'Cambiar usuario' }))
    expect((screen.getByRole('radio', { name: 'Puga' }) as HTMLInputElement).checked).toBe(true)

    await user.click(screen.getByRole('button', { name: 'Cancelar' }))
    expect(screen.getByText('Hola, Puga')).toBeTruthy()

    await user.click(screen.getByRole('button', { name: 'Cambiar usuario' }))
    await user.click(screen.getByRole('radio', { name: 'Raúl J' }))
    await user.click(screen.getByRole('button', { name: 'Guardar' }))
    expect(screen.getByText('Hola, Raúl J')).toBeTruthy()
    expect(localStorage.getItem(CLAVE_USUARIO)).toBe('Raúl J')
  })

  it('el foco va al título al abrir el selector y vuelve al botón al cancelar o guardar', async () => {
    localStorage.setItem(CLAVE_USUARIO, 'Puga')
    const user = userEvent.setup()
    montar()
    await screen.findByText('Hola, Puga')
    const boton = screen.getByRole('button', { name: 'Cambiar usuario' })

    await user.click(boton)
    expect(document.activeElement).toBe(screen.getByRole('heading', { name: 'Cambiar de usuario' }))
    await user.click(screen.getByRole('button', { name: 'Cancelar' }))
    expect(document.activeElement).toBe(boton)

    await user.click(boton)
    await user.click(screen.getByRole('radio', { name: 'Jose' }))
    await user.click(screen.getByRole('button', { name: 'Guardar' }))
    expect(document.activeElement).toBe(screen.getByRole('button', { name: 'Cambiar usuario' }))
  })

  it('en la pantalla inicial el foco va al título', async () => {
    montar()
    expect(await screen.findByRole('heading', { name: '¿Quién eres?' })).toBe(document.activeElement)
  })

  it('si falla la carga muestra el error y permite reintentar', async () => {
    fetchUsuarios.mockRejectedValueOnce(new Error('sin conexión'))
    const user = userEvent.setup()
    montar()
    expect((await screen.findByRole('alert')).textContent).toMatch(/sin conexión/)
    expect(montaListings).not.toHaveBeenCalled()
    await user.click(screen.getByRole('button', { name: 'Reintentar' }))
    expect(await screen.findByRole('radio', { name: 'Jose' })).toBeTruthy()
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
    await user.click(await screen.findByRole('radio', { name: 'Jose' }))
    await user.click(screen.getByRole('button', { name: 'Entrar' }))
    expect(screen.getByText('Hola, Jose')).toBeTruthy()
  })
})
