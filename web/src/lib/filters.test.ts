import { describe, expect, it } from 'vitest'
import {
  aplicarFiltros,
  contarActivos,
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
      provincia: 'Madrid',
      municipio: 'Las Rozas',
      precioMin: 1000,
      precioMax: 90000,
      descuentoMin: 25,
      habitaciones: 2,
      soloCesionRemate: true,
      texto: 'reformar & vender',
    }
    const qs = serializarFiltros(filtros, 'descuento')
    expect(parseFiltros(`?${qs}`)).toEqual({ filtros, orden: 'descuento' })
  })

  it('ignora valores inválidos', () => {
    const { filtros, orden } = parseFiltros('?tipo=otro&fuente=idealista&pmax=abc&hab=-2&orden=raro')
    expect(filtros).toEqual(FILTROS_VACIOS)
    expect(orden).toBe('fecha')
  })

  it('cuenta los filtros activos', () => {
    expect(contarActivos(FILTROS_VACIOS)).toBe(0)
    expect(contarActivos({ ...FILTROS_VACIOS, texto: '  ', habitaciones: 0, tipo: 'venta' })).toBe(2)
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
})
