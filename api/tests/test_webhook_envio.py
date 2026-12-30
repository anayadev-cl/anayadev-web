"""Verifica el contrato del webhook de compra: URL, método y X-Webhook-Secret."""

import json
from collections.abc import Iterator
from types import SimpleNamespace

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.bd import Base
from app.modelos import Ajuste
from app.webhook import enviar_webhook_onboarding


class _RespuestaFalsa:
    status = 200

    def __init__(self, cuerpo: dict):
        self._cuerpo = json.dumps(cuerpo).encode("utf-8")

    def read(self) -> bytes:
        return self._cuerpo

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False


@pytest.fixture
def sesion() -> Iterator[Session]:
    motor = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(motor)
    Sesion = sessionmaker(bind=motor)
    db = Sesion()
    try:
        yield db
    finally:
        db.close()
        motor.dispose()


def test_webhook_onboarding_post_con_header_y_respuesta(
    sesion: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    sesion.add(
        Ajuste(
            clave="webhook_onboarding_url",
            valor="https://api.agenda.anayadev.cl/api/v1/publico/onboarding/comprar",
        )
    )
    sesion.add(Ajuste(clave="webhook_onboarding_secreto", valor="secreto-prueba"))
    sesion.commit()
    capturado: list = []

    def _urlopen(peticion, timeout=20):
        capturado.append(peticion)
        return _RespuestaFalsa({"solicitud_id": "sol_1", "token": "tok_1", "estado": "solicitada"})

    monkeypatch.setattr("app.webhook.urllib.request.urlopen", _urlopen)
    compra = SimpleNamespace(
        codigo="abc123",
        datos={
            "slug": "demo",
            "nombre_empresa": "Demo SpA",
            "rubro_codigo": "belleza",
            "pais": "CL",
            "admin_nombre": "Ana",
            "admin_correo": "ana@demo.cl",
            "nro_trabajadores": 2,
            "plan_codigo": "basico",
            "periodicidad_codigo": "mensual",
            "addons": [],
        },
        modulos=[],
    )

    estado, _ = enviar_webhook_onboarding(compra, sesion)

    assert estado == "enviada"
    peticion = capturado[0]
    assert peticion.full_url == (
        "https://api.agenda.anayadev.cl/api/v1/publico/onboarding/comprar"
    )
    assert peticion.get_method() == "POST"
    assert peticion.get_header("X-webhook-secret") == "secreto-prueba"
    assert compra.datos["calenzia"]["token"] == "tok_1"
