import { createContext } from 'react'

export interface UserContextValue {
  name: string | null
  /** Devuelve un mensaje de error si el nombre no es válido, o null si se guardó. */
  setName: (nombre: string) => string | null
  clearName: () => void
}

export const UserContext = createContext<UserContextValue | null>(null)
