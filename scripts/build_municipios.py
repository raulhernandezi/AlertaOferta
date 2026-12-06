"""Genera data/municipios.csv con el padrón del INE (API JSON Tempus3).

Uso: uv run python scripts/build_municipios.py

Usa las provincias de config.yaml (criterios.provincias). El certificado de ine.es no envía
la CA intermedia de la FNMT; si la verificación TLS falla, se descarga esa intermedia de
la propia FNMT y se verifica contra la raíz del sistema (no se desactiva la verificación).
"""

from __future__ import annotations

import csv
import ssl
import sys
from pathlib import Path

import certifi
import httpx

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from pisos_baratos.config import load_config  # noqa: E402

API = "https://servicios.ine.es/wstempus/js/ES"
OPERACION_PADRON = 22  # Cifras Oficiales de Población de los Municipios Españoles
FNMT_INTERMEDIATE = "http://www.cert.fnmt.es/certs/ACCOMP.crt"
CAPITAL_BY_PROV = {
    "28": "28079",  # Madrid
    "45": "45168",  # Toledo
    "19": "19130",  # Guadalajara
    "16": "16078",  # Cuenca
    "40": "40194",  # Segovia
    "05": "05019",  # Ávila
}


def ine_client() -> httpx.Client:
    try:
        httpx.get(f"{API}/OPERACIONES_DISPONIBLES", timeout=30).raise_for_status()
        return httpx.Client(timeout=60)
    except httpx.ConnectError as exc:
        if "CERTIFICATE_VERIFY_FAILED" not in str(exc):
            raise
    der = httpx.get(FNMT_INTERMEDIATE, timeout=30).content
    ctx = ssl.create_default_context(cafile=certifi.where())
    ctx.load_verify_locations(cadata=der)
    return httpx.Client(timeout=60, verify=ctx)


def table_ids(client: httpx.Client) -> dict[str, int]:
    """Nombre de provincia → id de tabla 'X: Población por municipios y sexo'."""
    tablas = client.get(f"{API}/TABLAS_OPERACION/{OPERACION_PADRON}").json()
    out = {}
    for t in tablas:
        nombre = t["Nombre"].strip()
        if nombre.endswith("Población por municipios y sexo."):
            out[nombre.split(":")[0].strip()] = t["Id"]
    return out


def main() -> None:
    from pisos_baratos.filters.geo import PROVINCIAS

    cfg = load_config()
    client = ine_client()
    ids = table_ids(client)
    rows = []
    for prov in cfg.criterios.provincias:
        nombre_prov = PROVINCIAS.get(prov)
        if nombre_prov not in ids:
            sys.exit(f"No encuentro la tabla del padrón para la provincia {prov} ({nombre_prov})")
        series = client.get(
            f"{API}/DATOS_TABLA/{ids[nombre_prov]}", params={"nult": 1, "tip": "AM"}
        ).json()
        year = None
        for s in series:
            meta = {m["T3_Variable"]: m for m in s["MetaData"]}
            muni, sexo = meta.get("Municipios"), meta.get("Sexo")
            if not muni or not sexo or sexo["Nombre"] != "Total" or not s["Data"]:
                continue
            dato = s["Data"][0]
            year = dato["Anyo"]
            code = muni["Codigo"]
            rows.append(
                {
                    "ine_code": code,
                    "nombre": muni["Nombre"],
                    "provincia": code[:2],
                    "poblacion": int(dato["Valor"]),
                    "es_capital": "1" if CAPITAL_BY_PROV.get(code[:2]) == code else "0",
                }
            )
        print(f"{nombre_prov}: padrón {year}")
    rows.sort(key=lambda r: r["ine_code"])
    out = ROOT / "data" / "municipios.csv"
    with out.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    capitales = sum(r["es_capital"] == "1" for r in rows)
    grandes = sum(r["poblacion"] >= cfg.criterios.poblacion_min for r in rows)
    print(
        f"{len(rows)} municipios → {out} ({capitales} capitales, {grandes} ≥ {cfg.criterios.poblacion_min} hab.)"
    )


if __name__ == "__main__":
    main()
