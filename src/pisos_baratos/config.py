"""Carga de config.yaml + .env."""

from __future__ import annotations

import os
from pathlib import Path

import yaml
from dotenv import load_dotenv
from pydantic import BaseModel, Field

ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = ROOT / "data"


class Criterios(BaseModel):
    precio_max: float = 90000
    precio_estrella: float = 85000
    descuento_min: float | None = 0.20
    aviso_bajada_precio: float = 0.05
    poblacion_min: int = 20000
    provincias: list[str] = Field(default_factory=lambda: ["28", "45", "19", "16", "40", "05"])


class Subastas(BaseModel):
    valor_max: float = 120000
    sumar_cargas: bool = True
    aplicar_descuento_min: bool = False


class FuenteBoe(BaseModel):
    activa: bool = True
    estados: list[str] = Field(default_factory=lambda: ["PU", "EJ"])


class FuentePisoscom(BaseModel):
    activa: bool = True
    max_paginas: int = 15
    paginas_sin_novedades: int = 2


class FuenteSolvia(BaseModel):
    activa: bool = True
    max_paginas: int = 30


class Fuentes(BaseModel):
    boe: FuenteBoe = FuenteBoe()
    pisoscom: FuentePisoscom = FuentePisoscom()
    solvia: FuenteSolvia = FuenteSolvia()


class HttpCfg(BaseModel):
    retardo_min: float = 2.0
    retardo_max: float = 5.0
    timeout: float = 30


class Config(BaseModel):
    criterios: Criterios = Criterios()
    subastas: Subastas = Subastas()
    fuentes: Fuentes = Fuentes()
    http: HttpCfg = HttpCfg()

    telegram_bot_token: str | None = None
    telegram_chat_id: str | None = None
    supabase_url: str | None = None
    supabase_service_key: str | None = None
    db_path: Path = DATA_DIR / "pisos.db"
    data_dir: Path = DATA_DIR

    @property
    def supabase_configured(self) -> bool:
        return bool(self.supabase_url and self.supabase_service_key)


def load_config(path: Path | None = None) -> Config:
    load_dotenv(ROOT / ".env")
    path = path or ROOT / "config.yaml"
    raw = yaml.safe_load(path.read_text(encoding="utf-8")) if path.exists() else {}
    cfg = Config.model_validate(raw or {})
    cfg.telegram_bot_token = os.getenv("TELEGRAM_BOT_TOKEN") or None
    cfg.telegram_chat_id = os.getenv("TELEGRAM_CHAT_ID") or None
    cfg.supabase_url = os.getenv("SUPABASE_URL") or None
    cfg.supabase_service_key = os.getenv("SUPABASE_SERVICE_KEY") or None
    return cfg
