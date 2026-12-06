import { useCallback, useEffect, useMemo, useState, type ReactNode } from 'react'
import { fetchUsuarios } from '../lib/usuarios'
import { guardarNombre, leerNombreGuardado } from '../lib/user'
import { UserContext } from './userContextValue'

export function UserProvider({ children }: { children: ReactNode }) {
  const [guardado, setGuardado] = useState<string | null>(leerNombreGuardado)
  const [usuarios, setUsuarios] = useState<string[] | null>(null)
  const [errorUsuarios, setErrorUsuarios] = useState<string | null>(null)
  const [intento, setIntento] = useState(0)

  useEffect(() => {
    let vigente = true
    fetchUsuarios().then(
      (lista) => {
        if (!vigente) return
        setUsuarios(lista)
        setErrorUsuarios(null)
      },
      (e: unknown) => {
        if (!vigente) return
        setUsuarios(null)
        setErrorUsuarios(e instanceof Error ? e.message : 'Error desconocido')
      },
    )
    return () => {
      vigente = false
    }
  }, [intento])

  const recargarUsuarios = useCallback(() => {
    setErrorUsuarios(null)
    setIntento((n) => n + 1)
  }, [])

  // Un nombre guardado que ya no está en la tabla se ignora (hay que volver a elegir).
  const name =
    usuarios !== null && guardado !== null && usuarios.includes(guardado) ? guardado : null

  const setName = useCallback(
    (nombre: string) => {
      if (usuarios === null || !usuarios.includes(nombre)) return 'Elige un usuario de la lista.'
      guardarNombre(nombre)
      setGuardado(nombre)
      return null
    },
    [usuarios],
  )

  const clearName = useCallback(() => {
    guardarNombre(null)
    setGuardado(null)
  }, [])

  const value = useMemo(
    () => ({ name, usuarios, errorUsuarios, recargarUsuarios, setName, clearName }),
    [name, usuarios, errorUsuarios, recargarUsuarios, setName, clearName],
  )
  return <UserContext value={value}>{children}</UserContext>
}
