import { useCallback, useMemo, useState, type ReactNode } from 'react'
import { guardarNombre, leerNombreGuardado, normalizarNombre } from '../lib/user'
import { UserContext } from './userContextValue'

export function UserProvider({ children }: { children: ReactNode }) {
  const [name, setNameState] = useState<string | null>(leerNombreGuardado)

  const setName = useCallback((crudo: string) => {
    const r = normalizarNombre(crudo)
    if (!r.ok) return r.error
    guardarNombre(r.nombre)
    setNameState(r.nombre)
    return null
  }, [])

  const clearName = useCallback(() => {
    guardarNombre(null)
    setNameState(null)
  }, [])

  const value = useMemo(() => ({ name, setName, clearName }), [name, setName, clearName])
  return <UserContext value={value}>{children}</UserContext>
}
