import { FILTROS_FAVORITOS, type FiltroFavoritos } from '../lib/favorites'

/** Selector "todos / mis favoritos / favoritos de otros socios". Controlado desde fuera. */
export default function FavoritesFilter({
  valor,
  onChange,
}: {
  valor: FiltroFavoritos
  onChange: (v: FiltroFavoritos) => void
}) {
  return (
    <>
      <label htmlFor="filtro-favoritos">Mostrar</label>
      <select
        id="filtro-favoritos"
        value={valor}
        onChange={(e) => onChange(e.target.value as FiltroFavoritos)}
      >
        {FILTROS_FAVORITOS.map((f) => (
          <option key={f.valor} value={f.valor}>
            {f.etiqueta}
          </option>
        ))}
      </select>
    </>
  )
}
