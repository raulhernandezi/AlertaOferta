const euros = new Intl.NumberFormat('es-ES', {
  style: 'currency',
  currency: 'EUR',
  maximumFractionDigits: 0,
})
const numero = new Intl.NumberFormat('es-ES', { maximumFractionDigits: 0 })

export const formatEuros = (v: number) => euros.format(v)
export const formatNumero = (v: number) => numero.format(v)

/** `discount` llega como fracción (0.25 = 25 % bajo mercado). */
export const formatPorcentaje = (fraccion: number) => `${Math.round(fraccion * 100)} %`
