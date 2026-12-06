import { describe, expect, it, vi } from 'vitest'

vi.mock('./supabase', () => ({ supabase: {} }))

import {
  aplicarFiltros,
  contarActivos,
  fusionarEnQuery,
  PROVINCIAS,
  selectListados,
  FILTROS_VACIOS,
  parseFiltros,
  serializarFiltros,
} from './filters'

describe('parseFiltros / serializarFiltros', () => {
  it('query vacía = filtros vacíos y orden por fecha', () => {
    expect(parseFiltros('')).toEqual({ filtros: FILTROS_VACIOS, orden: 'fecha' })
    expect(serializarFiltros(FILTROS_VACIOS, 'fecha')).toBe('')
  })

  it('ida y vuelta de todos los filtros y el orden', () => {
    const filtros = {
      tipo: 'subasta' as const,
      fuente: 'boe',
      provincia: '28',
      municipio: 'Las Rozas de Madrid',
      precioMin: 1000,
      precioMax: 90000,
      descuentoMin: 25,
      habitaciones: 2,
      soloCesionRemate: true,
      texto: 'reformar & vender',
      favoritos: 'otros' as const,
    }
    const qs = serializarFiltros(filtros, 'descuento')
    expect(parseFiltros(`?${qs}`)).toEqual({ filtros, orden: 'descuento' })
  })

  it('ignora valores inválidos', () => {
    const { filtros, orden } = parseFiltros('?tipo=otro&fuente=idealista&pmax=abc&hab=-2&orden=raro')
    expect(filtros).toEqual(FILTROS_VACIOS)
    expect(orden).toBe('fecha')
  })

  it('provincia y municipio solo se aceptan si existen en los datos', () => {
    expect(PROVINCIAS.map((p) => p.codigo)).toEqual(['05', '16', '19', '28', '40', '45'])
    expect(PROVINCIAS.find((p) => p.codigo === '05')?.municipios).toContain('La Adrada')
    expect(parseFiltros('?provincia=05&municipio=La%20Adrada').filtros).toMatchObject({
      provincia: '05',
      municipio: 'La Adrada',
    })
    // Municipio de otra provincia, provincia inexistente o municipio sin provincia: se descartan.
    expect(parseFiltros('?provincia=28&municipio=La%20Adrada').filtros.municipio).toBe('')
    expect(parseFiltros('?provincia=99').filtros.provincia).toBe('')
    expect(parseFiltros('?municipio=Getafe').filtros.municipio).toBe('')
  })

  it('un 0 numérico equivale a no filtrar', () => {
    const { filtros } = parseFiltros('?desc=0&hab=0')
    expect(filtros.descuentoMin).toBeNull()
    expect(filtros.habitaciones).toBeNull()
    expect(contarActivos({ ...FILTROS_VACIOS, descuentoMin: 0 })).toBe(0)
    expect(serializarFiltros({ ...FILTROS_VACIOS, descuentoMin: 0 }, 'fecha')).toBe('')
  })

  it('cuenta los filtros activos', () => {
    expect(contarActivos(FILTROS_VACIOS)).toBe(0)
    expect(contarActivos({ ...FILTROS_VACIOS, texto: '  ', habitaciones: 2, tipo: 'venta' })).toBe(2)
  })
})

describe('fusionarEnQuery', () => {
  it('conserva parámetros ajenos y solo reescribe los propios', () => {
    const qs = fusionarEnQuery(
      '?anuncio=boe:1&tipo=venta&q=viejo&orden=precio',
      { ...FILTROS_VACIOS, fuente: 'boe' },
      'fecha',
    )
    expect(new URLSearchParams(qs).get('anuncio')).toBe('boe:1')
    expect(new URLSearchParams(qs).get('fuente')).toBe('boe')
    expect(qs).not.toMatch(/tipo|q=|orden/)
  })
})

describe('aplicarFiltros', () => {
  function espia() {
    const llamadas: [string, unknown[]][] = []
    const q = new Proxy({} as Record<string, unknown>, {
      get: (_, m: string) => (...a: unknown[]) => {
        llamadas.push([m, a])
        return q
      },
    })
    return { q: q as never, llamadas }
  }

  it('sin filtros no añade condiciones', () => {
    const { q, llamadas } = espia()
    aplicarFiltros(q, FILTROS_VACIOS)
    expect(llamadas).toEqual([])
  })

  it('el texto se sanea para no romper la sintaxis de .or()', () => {
    const { q, llamadas } = espia()
    aplicarFiltros(q, { ...FILTROS_VACIOS, texto: 'a,b(c)%' })
    expect(llamadas).toEqual([
      ['or', ['title.ilike.%a b c%,description.ilike.%a b c%,municipio.ilike.%a b c%']],
    ])
  })

  it('venta usa is_auction = false', () => {
    const { q, llamadas } = espia()
    aplicarFiltros(q, { ...FILTROS_VACIOS, tipo: 'venta' })
    expect(llamadas).toEqual([['eq', ['is_auction', false]]])
  })

  it('provincia y municipio filtran por igualdad exacta', () => {
    const { q, llamadas } = espia()
    aplicarFiltros(q, { ...FILTROS_VACIOS, provincia: '05', municipio: 'La Adrada' })
    expect(llamadas).toEqual([
      ['eq', ['provincia', '05']],
      ['eq', ['municipio', 'La Adrada']],
    ])
  })

  it('favoritos: se aplica con usuario y se ignora sin él', () => {
    const f = { ...FILTROS_VACIOS, favoritos: 'mios' as const }
    const con = espia()
    aplicarFiltros(con.q, f, 'Ana')
    expect(con.llamadas).toEqual([['eq', ['favorites.user_name', 'Ana']]])
    expect(selectListados(f, 'Ana')).toContain('favorites!inner')
    const sin = espia()
    aplicarFiltros(sin.q, f)
    expect(sin.llamadas).toEqual([])
    expect(selectListados(f)).toBe('*')
  })
})
