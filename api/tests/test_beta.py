"""Tests del formulario beta, modo de venta y borrador del contenido CMS."""

from collections.abc import Iterator
from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app import seed
from app.bd import Base
from app.esquemas import ContenidoProductoGuardar, SolicitudBetaPeticion
from app.modelos import Ajuste, ContenidoProducto, Producto, SolicitudBeta
from app.rutas import admin, publico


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


def _peticion(ip: str = "beta-test-ip"):
    return SimpleNamespace(client=SimpleNamespace(host=ip))


def _datos_beta(**extra: object) -> SolicitudBetaPeticion:
    datos: dict = {
        "nombre": "Ana Pérez",
        "negocio": "Peluquería Sol",
        "rubro": "Peluquería",
        "comuna": "Providencia",
        "correo": "ana@peluqueriasol.cl",
        "telefono": "+56 9 1234 5678",
        "personas_atienden": 3,
        "usa_whatsapp": True,
    }
    datos.update(extra)
    return SolicitudBetaPeticion(**datos)


def test_solicitud_beta_guarda_y_notifica(
    sesion: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    enviados: list[SolicitudBeta] = []
    monkeypatch.setattr(publico, "enviar_correo_beta", lambda s: enviados.append(s) or True)

    respuesta = publico.solicitar_acceso_beta(
        _datos_beta(), _peticion("beta-ok-1"), sesion
    )

    assert respuesta.estado == "recibida"
    registro = sesion.get(SolicitudBeta, respuesta.id)
    assert registro is not None
    assert registro.negocio == "Peluquería Sol"
    assert registro.personas_atienden == 3
    assert registro.usa_whatsapp is True
    assert len(enviados) == 1


def test_solicitud_beta_si_correo_falla_igual_guarda(
    sesion: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    def _falla(_solicitud):
        raise RuntimeError("Resend caído")

    monkeypatch.setattr(publico, "enviar_correo_beta", _falla)

    respuesta = publico.solicitar_acceso_beta(
        _datos_beta(correo="fallo@demo.cl"), _peticion("beta-falla-1"), sesion
    )
    assert sesion.get(SolicitudBeta, respuesta.id) is not None


def test_solicitud_beta_valida_y_rate_limit(sesion: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(publico, "enviar_correo_beta", lambda _s: True)

    with pytest.raises(HTTPException) as error:
        publico.solicitar_acceso_beta(
            _datos_beta(correo="correo-invalido"), _peticion("beta-invalida-1"), sesion
        )
    assert error.value.status_code == 422

    with pytest.raises(HTTPException) as error:
        publico.solicitar_acceso_beta(
            _datos_beta(sitio_web="spam"), _peticion("beta-honeypot-1"), sesion
        )
    assert error.value.status_code == 422

    ip = "beta-rate-limit-unica"
    for _ in range(5):
        publico.solicitar_acceso_beta(_datos_beta(), _peticion(ip), sesion)
    with pytest.raises(HTTPException) as error:
        publico.solicitar_acceso_beta(_datos_beta(), _peticion(ip), sesion)
    assert error.value.status_code == 429


def test_admin_solicitudes_beta_lista_marca_y_elimina(
    sesion: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(publico, "enviar_correo_beta", lambda _s: True)
    creada = publico.solicitar_acceso_beta(
        _datos_beta(negocio="Clínica Norte"), _peticion("beta-admin-1"), sesion
    )
    usuario = SimpleNamespace(usuario="admin")

    lista = admin.listar_solicitudes_beta(sesion, usuario)
    assert [s.id for s in lista] == [creada.id]

    marcada = admin.marcar_solicitud_beta(creada.id, {"leido": True}, sesion, usuario)
    assert marcada.leido is True

    admin.eliminar_solicitud_beta(creada.id, sesion, usuario)
    assert sesion.query(SolicitudBeta).count() == 0


def test_modo_venta_beta_y_checkout(sesion: Session) -> None:
    # Sin clave guardada, el público recibe el modo beta por defecto.
    contenido = publico.contenido_publico(sesion)
    assert contenido["ajustes"]["calenzia_modo_venta"] == "beta"

    usuario = SimpleNamespace(usuario="admin")
    admin.actualizar_ajustes({"calenzia_modo_venta": "checkout"}, sesion, usuario)
    assert publico.contenido_publico(sesion)["ajustes"]["calenzia_modo_venta"] == "checkout"

    with pytest.raises(HTTPException) as error:
        admin.actualizar_ajustes({"calenzia_modo_venta": "otro"}, sesion, usuario)
    assert error.value.status_code == 422


def test_contenido_calenzia_borrador_no_se_publica_hasta_publicar(sesion: Session) -> None:
    sesion.add(
        Producto(
            slug="calenzia",
            nombre="Calenzia",
            eslogan="",
            descripcion="",
            estado="activo",
            caracteristicas=[],
        )
    )
    sesion.add(
        ContenidoProducto(
            producto_slug="calenzia",
            estado="borrador",
            borrador={"que_es": {"titulo": "Borrador", "texto": "No visible"}},
            publicado=None,
        )
    )
    sesion.commit()
    usuario = SimpleNamespace(usuario="admin")

    assert publico.contenido_publico(sesion)["productos"][0]["contenido"] is None

    publicado = admin.publicar_contenido_producto("calenzia", sesion, usuario)
    assert publicado.estado == "publicado"
    assert publico.contenido_publico(sesion)["productos"][0]["contenido"]["que_es"][
        "texto"
    ] == "No visible"

    # Cambiar el borrador no cambia lo publicado hasta volver a publicar.
    admin.guardar_contenido_producto(
        "calenzia",
        ContenidoProductoGuardar(borrador={"que_es": {"titulo": "Nuevo", "texto": "Editado"}}),
        sesion,
        usuario,
    )
    assert publico.contenido_publico(sesion)["productos"][0]["contenido"]["que_es"][
        "texto"
    ] == "No visible"

    admin.despublicar_contenido_producto("calenzia", sesion, usuario)
    assert publico.contenido_publico(sesion)["productos"][0]["contenido"] is None


def test_ajuste_publico_no_expone_secretos(sesion: Session) -> None:
    sesion.add(Ajuste(clave="webhook_onboarding_secreto", valor="secreto"))
    sesion.add(Ajuste(clave="calenzia_modo_venta", valor="beta"))
    sesion.commit()
    contenido = publico.contenido_publico(sesion)
    assert "webhook_onboarding_secreto" not in contenido["ajustes"]
    assert contenido["ajustes"]["calenzia_modo_venta"] == "beta"


def test_seed_crea_borrador_de_calenzia_y_no_sobrescribe_existente(
    sesion: Session,
) -> None:
    seed._asegurar_contenido_calenzia(sesion)
    sesion.commit()
    fila = (
        sesion.query(ContenidoProducto)
        .filter(ContenidoProducto.producto_slug == "calenzia")
        .one()
    )
    assert fila.estado == "borrador"
    assert fila.publicado is None
    assert fila.borrador["planes"]["planes"][0]["precio_clp"] == 9900

    # Si ya existe contenido del CMS con otro valor, no se pisa.
    fila.borrador = {"que_es": {"titulo": "Otro", "texto": "Personalizado"}}
    sesion.commit()
    seed._asegurar_contenido_calenzia(sesion)
    sesion.commit()
    sesion.refresh(fila)
    assert fila.borrador == {"que_es": {"titulo": "Otro", "texto": "Personalizado"}}
