export const NOMBRE_MAX = 50
export const CLAVE_USUARIO = 'pisos-baratos:user'

export type ResultadoNombre = { ok: true; nombre: string } | { ok: false; error: string }

/** Recorta, colapsa espacios y valida (1 a 50 caracteres, como el CHECK de la base). */
export function normalizarNombre(crudo: string): ResultadoNombre {
  const nombre = crudo.trim().replace(/\s+/g, ' ')
  if (nombre.length === 0) return { ok: false, error: 'Escribe tu nombre para continuar.' }
  if (nombre.length > NOMBRE_MAX) {
    return { ok: false, error: `El nombre no puede superar los ${NOMBRE_MAX} caracteres.` }
  }
  return { ok: true, nombre }
}

// localStorage puede no existir o lanzar (modo privado, cookies bloqueadas): nunca rompe la app.
export function leerNombreGuardado(): string | null {
  try {
    const guardado = localStorage.getItem(CLAVE_USUARIO)
    if (guardado === null) return null
    const r = normalizarNombre(guardado)
    return r.ok ? r.nombre : null
  } catch {
    return null
  }
}

export function guardarNombre(nombre: string | null): void {
  try {
    if (nombre === null) localStorage.removeItem(CLAVE_USUARIO)
    else localStorage.setItem(CLAVE_USUARIO, nombre)
  } catch {
    // Sin almacenamiento: el nombre solo dura mientras la pestaña esté abierta.
  }
}
