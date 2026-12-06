import { describe, expect, it, vi } from 'vitest'

vi.mock('./supabase', () => ({ supabase: {} }))

import {
  contarComentarios,
  esPropio,
  fechaRelativa,
  validarComentario,
  COMENTARIO_MAX,
} from './comments'

describe('comentarios (lib)', () => {
  it('valida longitud tras recortar', () => {
    expect(validarComentario('   ').ok).toBe(false)
    expect(validarComentario(' hola ')).toEqual({ ok: true, texto: 'hola' })
    expect(validarComentario('a'.repeat(COMENTARIO_MAX)).ok).toBe(true)
    expect(validarComentario('a'.repeat(COMENTARIO_MAX + 1)).ok).toBe(false)
  })

  it('cuenta por anuncio', () => {
    const m = contarComentarios([
      { source: 'boe', source_id: '1' },
      { source: 'boe', source_id: '1' },
      { source: 'solvia', source_id: '9' },
    ])
    expect(m.get('boe:1')).toBe(2)
    expect(m.get('solvia:9')).toBe(1)
  })

  it('distingue al autor', () => {
    expect(esPropio({ user_name: 'Ana' }, 'Ana')).toBe(true)
    expect(esPropio({ user_name: 'Ana' }, 'Luis')).toBe(false)
  })

  it('formatea fechas relativas en español', () => {
    const ahora = new Date('2026-12-06T12:00:00Z')
    expect(fechaRelativa('2026-12-06T11:59:30Z', ahora)).toBe('ahora mismo')
    expect(fechaRelativa('2026-12-06T09:00:00Z', ahora)).toBe('hace 3 horas')
    expect(fechaRelativa('2026-12-05T12:00:00Z', ahora)).toBe('ayer')
    expect(fechaRelativa('2026-11-01T12:00:00Z', ahora)).toMatch(/noviembre/)
    expect(fechaRelativa('no-es-fecha', ahora)).toBe('')
  })
})
