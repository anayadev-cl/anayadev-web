"""Envío por Resend simulado: contacto y beta notifican a contacto@anayadev.cl."""

import json
from collections.abc import Iterator
from types import SimpleNamespace

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app import correo
from app.bd import Base
from app.esquemas import SolicitudBetaPeticion
from app.modelos import SolicitudBeta
from app.rutas import publico


class _RespuestaFalsa:
    status = 200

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


def test_resend_contacto_usa_api_key_remitente_y_destino(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(correo.ajustes, "resend_api_key", "re_test_key")
    monkeypatch.setattr(correo.ajustes, "smtp_host", "")
    monkeypatch.setattr(correo.ajustes, "email_nombre", "anayadev.cl")
    capturado: list = []

    def _urlopen(peticion, timeout=15):
        capturado.append(peticion)
        return _RespuestaFalsa()

    monkeypatch.setattr(correo.urllib.request, "urlopen", _urlopen)

    assert correo.enviar_correo_contacto("Ana", "ana@demo.cl", "Hola") is True
    peticion = capturado[0]
    assert peticion.full_url == "https://api.resend.com/emails"
    assert peticion.get_header("Authorization") == "Bearer re_test_key"
    cuerpo = json.loads(peticion.data.decode("utf-8"))
    assert "contacto@anayadev.cl" in cuerpo["from"]
    assert cuerpo["to"] == ["contacto@anayadev.cl"]
    assert cuerpo["reply_to"] == "ana@demo.cl"
    assert "Hola" in cuerpo["text"]
    assert "Hola" in cuerpo["html"]


def test_resend_beta_notifica_contacto(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(correo.ajustes, "resend_api_key", "re_test_key")
    monkeypatch.setattr(correo.ajustes, "smtp_host", "")
    capturado: list = []

    def _urlopen(peticion, timeout=15):
        capturado.append(peticion)
        return _RespuestaFalsa()

    monkeypatch.setattr(correo.urllib.request, "urlopen", _urlopen)
    solicitud = SimpleNamespace(
        nombre="Ana",
        negocio="Peluquería Sol",
        rubro="Peluquería",
        comuna="Providencia",
        correo="ana@demo.cl",
        telefono="+56 9 1234 5678",
        personas_atienden=3,
        usa_whatsapp=True,
    )

    assert correo.enviar_correo_beta(solicitud) is True
    cuerpo = json.loads(capturado[0].data.decode("utf-8"))
    assert cuerpo["to"] == ["contacto@anayadev.cl"]
    assert "Peluquería Sol" in cuerpo["text"]
    assert "Usa WhatsApp: Sí" in cuerpo["text"]


def test_formulario_beta_guarda_aunque_resend_falle(
    sesion: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(correo.ajustes, "resend_api_key", "re_test_key")
    monkeypatch.setattr(correo.ajustes, "smtp_host", "")

    def _urlopen_falla(_peticion, timeout=15):
        raise OSError("sin red")

    monkeypatch.setattr(correo.urllib.request, "urlopen", _urlopen_falla)
    peticion = SimpleNamespace(client=SimpleNamespace(host="beta-resend-falla"))

    respuesta = publico.solicitar_acceso_beta(
        SolicitudBetaPeticion(
            nombre="Ana",
            negocio="Clínica Sur",
            rubro="Clínica",
            comuna="Ñuñoa",
            correo="ana@clinica.cl",
            telefono="+56 9 5555 5555",
            personas_atienden=2,
            usa_whatsapp=False,
        ),
        peticion,
        sesion,
    )
    assert respuesta.estado == "recibida"
    assert sesion.get(SolicitudBeta, respuesta.id) is not None
