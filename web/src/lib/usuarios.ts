import { supabase } from './supabase'

/** Fila de la tabla `usuarios` (ver supabase/schema.sql). */
export interface Usuario {
  nombre: string
}

/** Lista cerrada de usuarios, ordenada por nombre. Lanza si la consulta falla. */
export async function fetchUsuarios(): Promise<string[]> {
  const { data, error } = await supabase.from('usuarios').select('nombre').order('nombre')
  if (error) throw new Error(error.message)
  return ((data ?? []) as Usuario[]).map((u) => u.nombre)
}
