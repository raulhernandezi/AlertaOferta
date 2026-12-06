from pathlib import Path

import pytest

from pisos_baratos.config import Config
from pisos_baratos.filters.geo import Geo, Municipio
from pisos_baratos.filters.market import Market, Ref
from pisos_baratos.filters.pipeline import Pipeline

FIXTURES = Path(__file__).parent / "fixtures"


def fixture(path: str) -> str:
    return (FIXTURES / path).read_text(encoding="utf-8")


@pytest.fixture
def cfg() -> Config:
    return Config()


@pytest.fixture
def geo() -> Geo:
    return Geo(
        [
            Municipio("45165", "Talavera de la Reina", "45", 84757, False),
            Municipio("45168", "Toledo", "45", 86000, True),
            Municipio("45187", "Villafranca de los Caballeros", "45", 5000, False),
            Municipio("45081", "Illescas", "45", 32000, False),
            Municipio("28127", "Rozas de Madrid, Las", "28", 99448, False),
            Municipio("28058", "Fuenlabrada", "28", 190000, False),
            Municipio("28014", "Arganda del Rey", "28", 58000, False),
            Municipio("40194", "Segovia", "40", 50000, True),
            Municipio("45161", "Seseña", "45", 30000, False),
            Municipio("28092", "Móstoles", "28", 210000, False),
        ]
    )


@pytest.fixture
def market() -> Market:
    return Market(
        oficial={
            "45165": Ref(1239.0, "MIVAU T2A2026"),
            "45081": Ref(1833.5, "MIVAU T2A2026"),
            "28058": Ref(2919.6, "MIVAU T2A2026"),
            "prov:45": Ref(1833.5, "MIVAU mediana"),
        },
        manual={"cp:45600": Ref(1000.0, "manual")},
    )


@pytest.fixture
def pipeline(cfg, geo, market) -> Pipeline:
    return Pipeline(cfg, geo, market)
