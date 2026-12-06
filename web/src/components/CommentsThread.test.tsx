import { cleanup, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

const api = vi.hoisted(() => ({
  fetchConteos: vi.fn(),
  fetchComentarios: vi.fn(),
  anadirComentario: vi.fn(),
  borrarComentario: vi.fn(),
}))
vi.mock('../lib/comments', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../lib/comments')>()),
  ...api,
}))
vi.mock('../lib/supabase', () => ({ supabase: {} }))

import { CommentsProvider } from '../context/CommentsContext'
import { UserContext } from '../context/userContextValue'
import CommentCount from './CommentCount'
import CommentsThread from './CommentsThread'
import type { Comentario } from '../lib/comments'

const fila = (id: number, user: string, body: string): Comentario => ({
  id,
  user_name: user,
  source: 'boe',
  source_id: '1',
  body,
  created_at: new Date().toISOString(),
})

function montar() {
  return render(
    <UserContext
      value={{
        name: 'Ana',
        usuarios: ['Ana'],
        errorUsuarios: null,
        recargarUsuarios: () => {},
        setName: () => null,
        clearName: () => {},
      }}
    >
      <CommentsProvider>
        <CommentCount source="boe" sourceId="1" />
        <CommentsThread source="boe" sourceId="1" />
      </CommentsProvider>
    </UserContext>,
  )
}

beforeEach(() => {
  Object.values(api).forEach((m) => m.mockReset())
  api.fetchConteos.mockResolvedValue(new Map([['boe:1', 2]]))
  api.fetchComentarios.mockResolvedValue([
    fila(1, 'Luis', '<b>hola</b>'),
    fila(2, 'Ana', 'mío'),
  ])
})
afterEach(cleanup)

describe('comentarios', () => {
  it('muestra el hilo como texto y el contador sin peticiones extra', async () => {
    montar()
    expect(await screen.findByText('<b>hola</b>')).toBeTruthy()
    expect(document.querySelector('.comentario-texto b')).toBeNull()
    expect(screen.getByText('2 comentarios')).toBeTruthy()
    expect(api.fetchConteos).toHaveBeenCalledTimes(1)
  })

  it('muestra estado vacío', async () => {
    api.fetchComentarios.mockResolvedValue([])
    montar()
    expect(await screen.findByText(/Aún no hay comentarios/)).toBeTruthy()
  })

  it('muestra error de carga y reintenta', async () => {
    api.fetchComentarios.mockRejectedValueOnce(new Error('red'))
    montar()
    await userEvent.click(await screen.findByRole('button', { name: 'Reintentar' }))
    expect(await screen.findByText('mío')).toBeTruthy()
  })

  it('valida vacío y límite de caracteres', async () => {
    montar()
    await screen.findByText('mío')
    await userEvent.click(screen.getByRole('button', { name: 'Publicar' }))
    expect(screen.getByRole('alert').textContent).toMatch(/Escribe un comentario/)
    expect(api.anadirComentario).not.toHaveBeenCalled()
    const area = screen.getByLabelText('Añadir un comentario')
    await userEvent.click(area)
    await userEvent.paste('x'.repeat(2001))
    expect(screen.getByText('2001 / 2000')).toBeTruthy()
    expect((screen.getByRole('button', { name: 'Publicar' }) as HTMLButtonElement).disabled).toBe(
      true,
    )
  })

  it('publica de forma optimista y actualiza el contador', async () => {
    let resolver!: (c: Comentario) => void
    api.anadirComentario.mockReturnValue(new Promise<Comentario>((r) => (resolver = r)))
    montar()
    await screen.findByText('mío')
    await userEvent.type(screen.getByLabelText('Añadir un comentario'), 'nuevo')
    await userEvent.click(screen.getByRole('button', { name: 'Publicar' }))
    expect(screen.getByText('nuevo')).toBeTruthy()
    expect(screen.getByText('3 comentarios')).toBeTruthy()
    resolver(fila(3, 'Ana', 'nuevo'))
    expect(api.anadirComentario).toHaveBeenCalledWith('Ana', 'boe', '1', 'nuevo')
    await waitFor(() =>
      expect(screen.getAllByRole('button', { name: /Borrar comentario/ })).toHaveLength(2),
    )
  })

  it('revierte y conserva el texto si falla el alta', async () => {
    api.anadirComentario.mockRejectedValue(new Error('RLS'))
    montar()
    await screen.findByText('mío')
    await userEvent.type(screen.getByLabelText('Añadir un comentario'), 'nuevo')
    await userEvent.click(screen.getByRole('button', { name: 'Publicar' }))
    await waitFor(() => expect(screen.getByRole('alert').textContent).toMatch(/No se pudo publicar/))
    expect(screen.getByText('2 comentarios')).toBeTruthy()
    expect((screen.getByLabelText('Añadir un comentario') as HTMLTextAreaElement).value).toBe('nuevo')
  })

  it('solo ofrece borrar los propios y pide confirmación', async () => {
    api.borrarComentario.mockResolvedValue(undefined)
    montar()
    await screen.findByText('mío')
    expect(screen.getAllByRole('button', { name: /Borrar comentario/ })).toHaveLength(1)
    await userEvent.click(screen.getByRole('button', { name: 'Borrar comentario de Ana' }))
    expect(api.borrarComentario).not.toHaveBeenCalled()
    await userEvent.click(screen.getByRole('button', { name: 'Cancelar' }))
    await userEvent.click(screen.getByRole('button', { name: 'Borrar comentario de Ana' }))
    await userEvent.click(screen.getByRole('button', { name: 'Sí, borrar' }))
    expect(api.borrarComentario).toHaveBeenCalledWith(2)
    await waitFor(() => expect(screen.queryByText('mío')).toBeNull())
    expect(screen.getByText('1 comentario')).toBeTruthy()
  })

  it('revierte el borrado si falla', async () => {
    api.borrarComentario.mockRejectedValue(new Error('RLS'))
    montar()
    await screen.findByText('mío')
    await userEvent.click(screen.getByRole('button', { name: 'Borrar comentario de Ana' }))
    await userEvent.click(screen.getByRole('button', { name: 'Sí, borrar' }))
    await waitFor(() => expect(screen.getByRole('alert').textContent).toMatch(/No se pudo borrar/))
    const lista = screen.getAllByRole('listitem')
    expect(within(lista[1]).getByText('mío')).toBeTruthy()
    expect(screen.getByText('2 comentarios')).toBeTruthy()
  })
})
