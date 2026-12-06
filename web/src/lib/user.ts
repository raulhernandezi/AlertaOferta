export const CLAVE_USUARIO = 'pisos-baratos:user'

// localStorage puede no existir o lanzar (modo privado, cookies bloqueadas): nunca rompe la app.
export function leerNombreGuardado(): string | null {
  try {
    return localStorage.getItem(CLAVE_USUARIO)
  } catch {
    return null
  }
}

export function guardarNombre(nombre: string | null): void {
  try {
    if (nombre === null) localStorage.removeItem(CLAVE_USUARIO)
    else localStorage.setItem(CLAVE_USUARIO, nombre)
  } catch {
    // Sin almacenamiento: el usuario solo dura mientras la pestaña esté abierta.
  }
}
