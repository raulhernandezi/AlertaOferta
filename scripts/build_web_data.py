"""Genera web/src/data/municipios.json para los desplegables de provincia/municipio de la web.

El frontend no puede leer `data/` en runtime, así que se vuelca aquí un JSON estático a partir de
data/municipios.csv. Los valores salen en la MISMA forma en que el scraper los guarda en la tabla
`listings` (ver `filters/pipeline.py::_check_geo`):
  * `provincia`: código INE de 2 dígitos ("28"), no el nombre.
  * `municipio`: `pretty_place(nombre)` ("Adrada, La" -> "La Adrada").
Así el filtro de la web es una igualdad exacta con lo almacenado. El nombre de provincia (solo para
mostrar) sale de `filters/geo.py::PROVINCIAS`.

Uso: uv run python scripts/build_web_data.py   (re-ejecutar si cambia data/municipios.csv)
"""

from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from pisos_baratos.filters.geo import PROVINCIAS  # noqa: E402
from pisos_baratos.text import norm, pretty_place  # noqa: E402

CSV = ROOT / "data" / "municipios.csv"
OUT = ROOT / "web" / "src" / "data" / "municipios.json"


def build() -> list[dict]:
    por_provincia: dict[str, list[tuple[str, str]]] = {}
    with CSV.open(encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            por_provincia.setdefault(r["provincia"], []).append(
                (norm(r["nombre"]), pretty_place(r["nombre"]))
            )
    resultado = []
    for codigo in sorted(por_provincia, key=lambda c: norm(PROVINCIAS.get(c, c))):
        if codigo not in PROVINCIAS:
            raise SystemExit(f"Provincia {codigo} sin nombre en filters/geo.py::PROVINCIAS")
        nombres = [n for _, n in sorted(por_provincia[codigo])]
        if len(set(nombres)) != len(nombres):
            raise SystemExit(f"Municipios duplicados en la provincia {codigo}")
        resultado.append({"codigo": codigo, "nombre": PROVINCIAS[codigo], "municipios": nombres})
    return resultado


def main() -> None:
    data = build()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    total = sum(len(p["municipios"]) for p in data)
    print(f"{OUT.relative_to(ROOT)}: {len(data)} provincias, {total} municipios")


if __name__ == "__main__":
    main()
