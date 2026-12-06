import { beforeEach, describe, expect, it, vi } from 'vitest'

const order = vi.hoisted(() => vi.fn())
vi.mock('./supabase', () => ({
  supabase: { from: () => ({ select: () => ({ order }) }) },
}))

import { fetchUsuarios } from './usuarios'

beforeEach(() => order.mockReset())

describe('fetchUsuarios', () => {
  it('devuelve los nombres en el orden recibido', async () => {
    order.mockResolvedValue({ data: [{ nombre: 'Jose' }, { nombre: 'Puga' }], error: null })
    expect(await fetchUsuarios()).toEqual(['Jose', 'Puga'])
  })

  it('lanza el mensaje de error de Supabase', async () => {
    order.mockResolvedValue({ data: null, error: { message: 'boom' } })
    await expect(fetchUsuarios()).rejects.toThrow('boom')
  })
})
