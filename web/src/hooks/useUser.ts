import { use } from 'react'
import { UserContext, type UserContextValue } from '../context/userContextValue'

export function useUser(): UserContextValue {
  const ctx = use(UserContext)
  if (!ctx) throw new Error('useUser debe usarse dentro de <UserProvider>')
  return ctx
}
