"""Genera data/precios_mercado.csv con el valor tasado de vivienda libre (€/m²).

Fuente: Ministerio de Vivienda y Agenda Urbana, Boletín estadístico, tabla
"Valor tasado de vivienda libre de los municipios mayores de 25.000 habitantes" (trimestral).
Se usa la columna "con más de cinco años de antigüedad" (lo comparable a un piso para
reformar) y, si no hay dato, el total. Además se añade una fila "prov:<código>" con la
mediana de cada provincia como referencia aproximada para municipios sin dato.

Uso: uv run python scripts/build_precios.py   (requiere `xlrd`, incluido en el grupo dev)
"""

from __future__ import annotations

import csv
import io
import re
import statistics
import sys
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from pisos_baratos.filters.geo import Geo  # noqa: E402
from pisos_baratos.text import canonical_place  # noqa: E402

URL = "https://cdn.transportes.gob.es/estadistica/BoletinOnline2/35103500.xls"
FUENTE = "MIVAU valor tasado >5 años"


def latest_sheet(names: list[str]) -> str:
    def key(n: str) -> tuple[int, int]:
        m = re.match(r"T(\d)A(\d{4})", n.strip())
        return (int(m.group(2)), int(m.group(1))) if m else (0, 0)

    return max(names, key=key)


def main() -> None:
    import xlrd

    content = httpx.get(URL, timeout=120, follow_redirects=True).content
    book = xlrd.open_workbook(file_contents=content)
    sheet_name = latest_sheet(book.sheet_names())
    sh = book.sheet_by_name(sheet_name)
    periodo = sheet_name.strip()

    geo = Geo.load(ROOT / "data" / "municipios.csv")
    rows, por_prov = [], {}
    for r in range(sh.nrows):
        nombre = str(sh.cell_value(r, 2)).strip()
        if not nombre or nombre in ("Municipio",):
            continue
        mas5, total = sh.cell_value(r, 4), sh.cell_value(r, 5)
        valor = mas5 if isinstance(mas5, float) else total if isinstance(total, float) else None
        if valor is None:
            continue
        # La columna de provincia del Excel está desalineada (celdas combinadas): se resuelve
        # el municipio por nombre único entre las provincias cargadas.
        m = geo.unique_name.get(canonical_place(nombre))
        if m is None:
            continue
        rows.append(
            {
                "clave": m.ine_code,
                "municipio": m.nombre,
                "eur_m2": round(valor, 1),
                "fecha": periodo,
                "fuente": FUENTE,
            }
        )
        por_prov.setdefault(m.provincia, []).append(valor)

    for prov, vals in sorted(por_prov.items()):
        rows.append(
            {
                "clave": f"prov:{prov}",
                "municipio": f"mediana provincia {prov}",
                "eur_m2": round(statistics.median(vals), 1),
                "fecha": periodo,
                "fuente": FUENTE + " (mediana provincial)",
            }
        )

    out = ROOT / "data" / "precios_mercado.csv"
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=["clave", "municipio", "eur_m2", "fecha", "fuente"])
    w.writeheader()
    w.writerows(rows)
    out.write_text(buf.getvalue(), encoding="utf-8")
    print(f"{periodo}: {len(rows)} filas → {out}")
    con_dato = {r["clave"] for r in rows}
    faltan = [
        m.nombre
        for m in geo.by_code.values()
        if m.poblacion >= 25000 and m.ine_code not in con_dato
    ]
    if faltan:
        print(
            "Municipios > 25.000 hab. sin dato (¿nombre distinto en el Excel?):", ", ".join(faltan)
        )


if __name__ == "__main__":
    main()
