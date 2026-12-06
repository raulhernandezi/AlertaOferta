import { createContext } from 'react'

export interface UserContextValue {
  /** Usuario identificado: siempre uno de `usuarios`; null si no hay ninguno válido. */
  name: string | null
  /** Lista cerrada cargada de Supabase; null mientras carga o si falló. */
  usuarios: string[] | null
  /** Mensaje si no se pudo cargar la lista de usuarios. */
  errorUsuarios: string | null
  recargarUsuarios: () => void
  /** Devuelve un mensaje de error si el nombre no está en la lista, o null si se guardó. */
  setName: (nombre: string) => string | null
  clearName: () => void
}

export const UserContext = createContext<UserContextValue | null>(null)
