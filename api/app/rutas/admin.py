import re
from copy import deepcopy
from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from ..bd import get_sesion
from ..config import ajustes
from ..esquemas import (
    CompraRespuesta,
    ContenidoProductoAdmin,
    ContenidoProductoGuardar,
    LoginPeticion,
    LoginRespuesta,
    MensajeContactoRespuesta,
    MetodoPagoAdmin,
    MetodoPagoGuardar,
    ModuloCheckoutAdmin,
    ModuloCheckoutGuardar,
    NecesidadCheckoutAdmin,
    NecesidadCheckoutGuardar,
    ProductoActualizar,
    ProductoCrear,
    ProductoRespuesta,
    RespuestaChatbotAdmin,
    RespuestaChatbotGuardar,
    RubroCheckoutAdmin,
    RubroCheckoutGuardar,
    SeccionActualizar,
    SeccionCrear,
    SeccionRespuesta,
    SolicitudBetaAdmin,
)
from ..modelos import (
    Ajuste,
    Compra,
    ContenidoProducto,
    MensajeContacto,
    MetodoPago,
    ModuloCheckout,
    NecesidadCheckout,
    Producto,
    RespuestaChatbot,
    RubroCheckout,
    Seccion,
    SolicitudBeta,
    Usuario,
)
from ..seguridad import admin_actual, crear_token, verificar_clave
from ..webhook import enviar_webhook_onboarding

router = APIRouter()

EXTENSIONES_PERMITIDAS = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".svg"}


# ---------------------------------------------------------------- autenticación


@router.post("/login", response_model=LoginRespuesta)
def login(peticion: LoginPeticion, sesion: Session = Depends(get_sesion)):
    usuario = (
        sesion.query(Usuario)
        .filter(Usuario.usuario == peticion.usuario)
        .first()
    )
    if usuario is None or not verificar_clave(peticion.clave, usuario.clave_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Usuario o clave incorrectos",
        )
    return LoginRespuesta(access_token=crear_token(usuario.usuario))


@router.get("/me")
def quien_soy(usuario: Usuario = Depends(admin_actual)):
    return {"usuario": usuario.usuario}


# -------------------------------------------------------------------- secciones


@router.get("/secciones", response_model=list[SeccionRespuesta])
def listar_secciones(
    sesion: Session = Depends(get_sesion), _: Usuario = Depends(admin_actual)
):
    return (
        sesion.query(Seccion).order_by(Seccion.orden, Seccion.id).all()
    )


@router.post("/secciones", response_model=SeccionRespuesta, status_code=201)
def crear_seccion(
    cuerpo: SeccionCrear,
    sesion: Session = Depends(get_sesion),
    _: Usuario = Depends(admin_actual),
):
    if cuerpo.slug:
        existente = sesion.query(Seccion).filter(Seccion.slug == cuerpo.slug).first()
        if existente:
            raise HTTPException(422, "Ya existe una sección con ese slug")
    seccion = Seccion(**cuerpo.model_dump())
    sesion.add(seccion)
    sesion.commit()
    sesion.refresh(seccion)
    return seccion


@router.put("/secciones/{seccion_id}", response_model=SeccionRespuesta)
def actualizar_seccion(
    seccion_id: int,
    cuerpo: SeccionActualizar,
    sesion: Session = Depends(get_sesion),
    _: Usuario = Depends(admin_actual),
):
    seccion = sesion.get(Seccion, seccion_id)
    if seccion is None:
        raise HTTPException(404, "Sección inexistente")
    if cuerpo.slug and cuerpo.slug != seccion.slug:
        existente = (
            sesion.query(Seccion).filter(Seccion.slug == cuerpo.slug).first()
        )
        if existente:
            raise HTTPException(422, "Ya existe una sección con ese slug")
    for campo, valor in cuerpo.model_dump().items():
        setattr(seccion, campo, valor)
    sesion.commit()
    sesion.refresh(seccion)
    return seccion


@router.delete("/secciones/{seccion_id}", status_code=204)
def eliminar_seccion(
    seccion_id: int,
    sesion: Session = Depends(get_sesion),
    _: Usuario = Depends(admin_actual),
):
    seccion = sesion.get(Seccion, seccion_id)
    if seccion is None:
        raise HTTPException(404, "Sección inexistente")
    sesion.delete(seccion)
    sesion.commit()


# -------------------------------------------------------------------- productos


SLUGS_RESERVADOS = frozenset(
    {
        "comprar",
        "solicitar-acceso",
        "mi-solicitud",
        "privacidad",
        "terminos",
        "eliminacion-datos",
        "admin",
    }
)
_SLUG_PRODUCTO_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


def _slug_producto(valor: str) -> str:
    slug = valor.strip().lower()
    if not slug:
        raise HTTPException(422, "El slug es obligatorio")
    if not _SLUG_PRODUCTO_RE.fullmatch(slug):
        raise HTTPException(
            422, "El slug solo admite minúsculas, números y guiones intermedios"
        )
    if slug in SLUGS_RESERVADOS:
        raise HTTPException(422, "Ese slug está reservado por una ruta del sitio")
    return slug


@router.get("/productos", response_model=list[ProductoRespuesta])
def listar_productos(
    sesion: Session = Depends(get_sesion), _: Usuario = Depends(admin_actual)
):
    return sesion.query(Producto).order_by(Producto.orden, Producto.id).all()


@router.post("/productos", response_model=ProductoRespuesta, status_code=201)
def crear_producto(
    cuerpo: ProductoCrear,
    sesion: Session = Depends(get_sesion),
    _: Usuario = Depends(admin_actual),
):
    datos = cuerpo.model_dump()
    datos["slug"] = _slug_producto(cuerpo.slug)
    existente = sesion.query(Producto).filter(Producto.slug == datos["slug"]).first()
    if existente:
        raise HTTPException(422, "Ya existe un producto con ese slug")
    producto = Producto(**datos)
    sesion.add(producto)
    sesion.commit()
    sesion.refresh(producto)
    return producto


@router.put("/productos/{producto_id}", response_model=ProductoRespuesta)
def actualizar_producto(
    producto_id: int,
    cuerpo: ProductoActualizar,
    sesion: Session = Depends(get_sesion),
    _: Usuario = Depends(admin_actual),
):
    producto = sesion.get(Producto, producto_id)
    if producto is None:
        raise HTTPException(404, "Producto inexistente")
    datos = cuerpo.model_dump()
    datos["slug"] = _slug_producto(cuerpo.slug)
    if datos["slug"] != producto.slug:
        existente = (
            sesion.query(Producto).filter(Producto.slug == datos["slug"]).first()
        )
        if existente:
            raise HTTPException(422, "Ya existe un producto con ese slug")
    for campo, valor in datos.items():
        setattr(producto, campo, valor)
    sesion.commit()
    sesion.refresh(producto)
    return producto


@router.delete("/productos/{producto_id}", status_code=204)
def eliminar_producto(
    producto_id: int,
    sesion: Session = Depends(get_sesion),
    _: Usuario = Depends(admin_actual),
):
    producto = sesion.get(Producto, producto_id)
    if producto is None:
        raise HTTPException(404, "Producto inexistente")
    sesion.delete(producto)
    sesion.commit()


# ---------------------------------------------------------------------- ajustes


@router.get("/ajustes")
def listar_ajustes(
    sesion: Session = Depends(get_sesion), _: Usuario = Depends(admin_actual)
):
    return {a.clave: a.valor for a in sesion.query(Ajuste).all()}


@router.put("/ajustes")
def actualizar_ajustes(
    cuerpo: dict[str, str],
    sesion: Session = Depends(get_sesion),
    _: Usuario = Depends(admin_actual),
):
    if "calenzia_modo_venta" in cuerpo and cuerpo["calenzia_modo_venta"] not in (
        "beta",
        "checkout",
    ):
        raise HTTPException(
            422, "El modo de venta de Calenzia debe ser 'beta' o 'checkout'"
        )
    existentes = {a.clave: a for a in sesion.query(Ajuste).all()}
    for clave, valor in cuerpo.items():
        if clave in existentes:
            existentes[clave].valor = valor
        else:
            sesion.add(Ajuste(clave=clave, valor=valor))
    sesion.commit()
    return {a.clave: a.valor for a in sesion.query(Ajuste).all()}


# -------------------------------------------------------------------- mensajes


@router.get("/mensajes", response_model=list[MensajeContactoRespuesta])
def listar_mensajes(
    sesion: Session = Depends(get_sesion), _: Usuario = Depends(admin_actual)
):
    return (
        sesion.query(MensajeContacto)
        .order_by(MensajeContacto.creado_en.desc(), MensajeContacto.id.desc())
        .all()
    )


@router.patch("/mensajes/{mensaje_id}/leido", response_model=MensajeContactoRespuesta)
def marcar_mensaje(
    mensaje_id: int,
    cuerpo: dict,
    sesion: Session = Depends(get_sesion),
    _: Usuario = Depends(admin_actual),
):
    mensaje = sesion.get(MensajeContacto, mensaje_id)
    if mensaje is None:
        raise HTTPException(404, "Mensaje inexistente")
    mensaje.leido = bool(cuerpo.get("leido", True))
    sesion.commit()
    sesion.refresh(mensaje)
    return mensaje


@router.delete("/mensajes/{mensaje_id}", status_code=204)
def eliminar_mensaje(
    mensaje_id: int,
    sesion: Session = Depends(get_sesion),
    _: Usuario = Depends(admin_actual),
):
    mensaje = sesion.get(MensajeContacto, mensaje_id)
    if mensaje is None:
        raise HTTPException(404, "Mensaje inexistente")
    sesion.delete(mensaje)
    sesion.commit()


# --------------------------------------------------------- solicitudes beta


@router.get("/solicitudes-beta", response_model=list[SolicitudBetaAdmin])
def listar_solicitudes_beta(
    sesion: Session = Depends(get_sesion), _: Usuario = Depends(admin_actual)
):
    return (
        sesion.query(SolicitudBeta)
        .order_by(SolicitudBeta.creado_en.desc(), SolicitudBeta.id.desc())
        .all()
    )


@router.patch("/solicitudes-beta/{solicitud_id}/leido", response_model=SolicitudBetaAdmin)
def marcar_solicitud_beta(
    solicitud_id: int,
    cuerpo: dict,
    sesion: Session = Depends(get_sesion),
    _: Usuario = Depends(admin_actual),
):
    solicitud = sesion.get(SolicitudBeta, solicitud_id)
    if solicitud is None:
        raise HTTPException(404, "Solicitud beta inexistente")
    solicitud.leido = bool(cuerpo.get("leido", True))
    sesion.commit()
    sesion.refresh(solicitud)
    return solicitud


@router.delete("/solicitudes-beta/{solicitud_id}", status_code=204)
def eliminar_solicitud_beta(
    solicitud_id: int,
    sesion: Session = Depends(get_sesion),
    _: Usuario = Depends(admin_actual),
):
    solicitud = sesion.get(SolicitudBeta, solicitud_id)
    if solicitud is None:
        raise HTTPException(404, "Solicitud beta inexistente")
    sesion.delete(solicitud)
    sesion.commit()


# ------------------------------------------- contenido editable de productos


@router.get("/contenido-productos/{slug}", response_model=ContenidoProductoAdmin)
def obtener_contenido_producto(
    slug: str,
    sesion: Session = Depends(get_sesion),
    _: Usuario = Depends(admin_actual),
):
    contenido = (
        sesion.query(ContenidoProducto)
        .filter(ContenidoProducto.producto_slug == slug.strip().lower())
        .first()
    )
    if contenido is None:
        raise HTTPException(404, "Contenido de producto inexistente")
    return contenido


@router.put("/contenido-productos/{slug}", response_model=ContenidoProductoAdmin)
def guardar_contenido_producto(
    slug: str,
    cuerpo: ContenidoProductoGuardar,
    sesion: Session = Depends(get_sesion),
    _: Usuario = Depends(admin_actual),
):
    """Guarda el borrador editable; el público no cambia hasta publicar."""
    slug_limpio = slug.strip().lower()
    if not slug_limpio:
        raise HTTPException(422, "El slug es obligatorio")
    contenido = (
        sesion.query(ContenidoProducto)
        .filter(ContenidoProducto.producto_slug == slug_limpio)
        .first()
    )
    if contenido is None:
        contenido = ContenidoProducto(
            producto_slug=slug_limpio,
            estado="borrador",
            borrador=deepcopy(cuerpo.borrador),
            publicado=None,
        )
        sesion.add(contenido)
    else:
        contenido.borrador = deepcopy(cuerpo.borrador)
    sesion.commit()
    sesion.refresh(contenido)
    return contenido


@router.post("/contenido-productos/{slug}/publicar", response_model=ContenidoProductoAdmin)
def publicar_contenido_producto(
    slug: str,
    sesion: Session = Depends(get_sesion),
    _: Usuario = Depends(admin_actual),
):
    """Publica el borrador actual en la página pública del producto."""
    contenido = (
        sesion.query(ContenidoProducto)
        .filter(ContenidoProducto.producto_slug == slug.strip().lower())
        .first()
    )
    if contenido is None:
        raise HTTPException(404, "Contenido de producto inexistente")
    if not contenido.borrador:
        raise HTTPException(422, "El borrador está vacío")
    contenido.publicado = deepcopy(contenido.borrador)
    contenido.estado = "publicado"
    sesion.commit()
    sesion.refresh(contenido)
    return contenido


@router.post("/contenido-productos/{slug}/despublicar", response_model=ContenidoProductoAdmin)
def despublicar_contenido_producto(
    slug: str,
    sesion: Session = Depends(get_sesion),
    _: Usuario = Depends(admin_actual),
):
    """Vuelve a borrador sin perder el contenido publicado como respaldo."""
    contenido = (
        sesion.query(ContenidoProducto)
        .filter(ContenidoProducto.producto_slug == slug.strip().lower())
        .first()
    )
    if contenido is None:
        raise HTTPException(404, "Contenido de producto inexistente")
    contenido.estado = "borrador"
    sesion.commit()
    sesion.refresh(contenido)
    return contenido


# --------------------------------------------------------------------- chatbot


@router.get("/chatbot", response_model=list[RespuestaChatbotAdmin])
def listar_chatbot(
    sesion: Session = Depends(get_sesion), _: Usuario = Depends(admin_actual)
):
    return sesion.query(RespuestaChatbot).order_by(RespuestaChatbot.orden, RespuestaChatbot.id).all()


@router.post("/chatbot", response_model=RespuestaChatbotAdmin, status_code=201)
def crear_chatbot(
    cuerpo: RespuestaChatbotGuardar,
    sesion: Session = Depends(get_sesion),
    _: Usuario = Depends(admin_actual),
):
    regla = RespuestaChatbot(**cuerpo.model_dump())
    sesion.add(regla)
    sesion.commit()
    sesion.refresh(regla)
    return regla


@router.put("/chatbot/{regla_id}", response_model=RespuestaChatbotAdmin)
def actualizar_chatbot(
    regla_id: int,
    cuerpo: RespuestaChatbotGuardar,
    sesion: Session = Depends(get_sesion),
    _: Usuario = Depends(admin_actual),
):
    regla = sesion.get(RespuestaChatbot, regla_id)
    if regla is None:
        raise HTTPException(404, "Regla inexistente")
    for campo, valor in cuerpo.model_dump().items():
        setattr(regla, campo, valor)
    sesion.commit()
    sesion.refresh(regla)
    return regla


@router.post("/chatbot/{regla_id}/publicar", response_model=RespuestaChatbotAdmin)
def publicar_borrador_chatbot(
    regla_id: int,
    sesion: Session = Depends(get_sesion),
    _: Usuario = Depends(admin_actual),
):
    """Copia el borrador de una regla a la respuesta pública del chatbot."""
    regla = sesion.get(RespuestaChatbot, regla_id)
    if regla is None:
        raise HTTPException(404, "Regla inexistente")
    if not regla.borrador_respuesta:
        raise HTTPException(422, "La regla no tiene borrador para publicar")
    regla.respuesta = regla.borrador_respuesta
    regla.sugerencias = regla.borrador_sugerencias or []
    regla.borrador_respuesta = None
    regla.borrador_sugerencias = None
    sesion.commit()
    sesion.refresh(regla)
    return regla


@router.delete("/chatbot/{regla_id}", status_code=204)
def eliminar_chatbot(
    regla_id: int,
    sesion: Session = Depends(get_sesion),
    _: Usuario = Depends(admin_actual),
):
    regla = sesion.get(RespuestaChatbot, regla_id)
    if regla is None:
        raise HTTPException(404, "Regla inexistente")
    sesion.delete(regla)
    sesion.commit()


# --------------------------------------------------------------------- compras


@router.get("/compras", response_model=list[CompraRespuesta])
def listar_compras(
    sesion: Session = Depends(get_sesion), _: Usuario = Depends(admin_actual)
):
    return sesion.query(Compra).order_by(Compra.creado_en.desc(), Compra.id.desc()).all()


@router.get("/compras/{compra_id}", response_model=CompraRespuesta)
def detalle_compra(
    compra_id: int,
    sesion: Session = Depends(get_sesion),
    _: Usuario = Depends(admin_actual),
):
    compra = sesion.get(Compra, compra_id)
    if compra is None:
        raise HTTPException(404, "Compra inexistente")
    return compra


@router.post("/compras/{compra_id}/reenviar", response_model=CompraRespuesta)
def reenviar_compra(
    compra_id: int,
    sesion: Session = Depends(get_sesion),
    _: Usuario = Depends(admin_actual),
):
    compra = sesion.get(Compra, compra_id)
    if compra is None:
        raise HTTPException(404, "Compra inexistente")
    estado, respuesta = enviar_webhook_onboarding(compra, sesion)
    compra.estado = estado
    compra.respuesta_webhook = respuesta
    sesion.commit()
    sesion.refresh(compra)
    return compra


@router.delete("/compras/{compra_id}", status_code=204)
def eliminar_compra(
    compra_id: int,
    sesion: Session = Depends(get_sesion),
    _: Usuario = Depends(admin_actual),
):
    compra = sesion.get(Compra, compra_id)
    if compra is None:
        raise HTTPException(404, "Compra inexistente")
    sesion.delete(compra)
    sesion.commit()


# ------------------------------------------------------- checkout (módulos y rubros)


@router.get("/checkout/modulos", response_model=list[ModuloCheckoutAdmin])
def listar_modulos_checkout(
    sesion: Session = Depends(get_sesion), _: Usuario = Depends(admin_actual)
):
    return (
        sesion.query(ModuloCheckout)
        .order_by(ModuloCheckout.orden, ModuloCheckout.id)
        .all()
    )


@router.post("/checkout/modulos", response_model=ModuloCheckoutAdmin, status_code=201)
def crear_modulo_checkout(
    cuerpo: ModuloCheckoutGuardar,
    sesion: Session = Depends(get_sesion),
    _: Usuario = Depends(admin_actual),
):
    existente = (
        sesion.query(ModuloCheckout).filter(ModuloCheckout.codigo == cuerpo.codigo).first()
    )
    if existente:
        raise HTTPException(422, "Ya existe un módulo con ese código")
    modulo = ModuloCheckout(**cuerpo.model_dump())
    sesion.add(modulo)
    sesion.commit()
    sesion.refresh(modulo)
    return modulo


@router.put("/checkout/modulos/{modulo_id}", response_model=ModuloCheckoutAdmin)
def actualizar_modulo_checkout(
    modulo_id: int,
    cuerpo: ModuloCheckoutGuardar,
    sesion: Session = Depends(get_sesion),
    _: Usuario = Depends(admin_actual),
):
    modulo = sesion.get(ModuloCheckout, modulo_id)
    if modulo is None:
        raise HTTPException(404, "Módulo inexistente")
    if cuerpo.codigo != modulo.codigo:
        existente = (
            sesion.query(ModuloCheckout)
            .filter(ModuloCheckout.codigo == cuerpo.codigo)
            .first()
        )
        if existente:
            raise HTTPException(422, "Ya existe un módulo con ese código")
    for campo, valor in cuerpo.model_dump().items():
        setattr(modulo, campo, valor)
    sesion.commit()
    sesion.refresh(modulo)
    return modulo


@router.delete("/checkout/modulos/{modulo_id}", status_code=204)
def eliminar_modulo_checkout(
    modulo_id: int,
    sesion: Session = Depends(get_sesion),
    _: Usuario = Depends(admin_actual),
):
    modulo = sesion.get(ModuloCheckout, modulo_id)
    if modulo is None:
        raise HTTPException(404, "Módulo inexistente")
    sesion.delete(modulo)
    sesion.commit()


@router.get("/checkout/rubros", response_model=list[RubroCheckoutAdmin])
def listar_rubros_checkout(
    sesion: Session = Depends(get_sesion), _: Usuario = Depends(admin_actual)
):
    return (
        sesion.query(RubroCheckout).order_by(RubroCheckout.orden, RubroCheckout.id).all()
    )


@router.post("/checkout/rubros", response_model=RubroCheckoutAdmin, status_code=201)
def crear_rubro_checkout(
    cuerpo: RubroCheckoutGuardar,
    sesion: Session = Depends(get_sesion),
    _: Usuario = Depends(admin_actual),
):
    existente = (
        sesion.query(RubroCheckout).filter(RubroCheckout.codigo == cuerpo.codigo).first()
    )
    if existente:
        raise HTTPException(422, "Ya existe un rubro con ese código")
    rubro = RubroCheckout(**cuerpo.model_dump())
    sesion.add(rubro)
    sesion.commit()
    sesion.refresh(rubro)
    return rubro


@router.put("/checkout/rubros/{rubro_id}", response_model=RubroCheckoutAdmin)
def actualizar_rubro_checkout(
    rubro_id: int,
    cuerpo: RubroCheckoutGuardar,
    sesion: Session = Depends(get_sesion),
    _: Usuario = Depends(admin_actual),
):
    rubro = sesion.get(RubroCheckout, rubro_id)
    if rubro is None:
        raise HTTPException(404, "Rubro inexistente")
    if cuerpo.codigo != rubro.codigo:
        existente = (
            sesion.query(RubroCheckout)
            .filter(RubroCheckout.codigo == cuerpo.codigo)
            .first()
        )
        if existente:
            raise HTTPException(422, "Ya existe un rubro con ese código")
    for campo, valor in cuerpo.model_dump().items():
        setattr(rubro, campo, valor)
    sesion.commit()
    sesion.refresh(rubro)
    return rubro


@router.delete("/checkout/rubros/{rubro_id}", status_code=204)
def eliminar_rubro_checkout(
    rubro_id: int,
    sesion: Session = Depends(get_sesion),
    _: Usuario = Depends(admin_actual),
):
    rubro = sesion.get(RubroCheckout, rubro_id)
    if rubro is None:
        raise HTTPException(404, "Rubro inexistente")
    sesion.delete(rubro)
    sesion.commit()


@router.get("/checkout/necesidades", response_model=list[NecesidadCheckoutAdmin])
def listar_necesidades_checkout(
    sesion: Session = Depends(get_sesion), _: Usuario = Depends(admin_actual)
):
    return (
        sesion.query(NecesidadCheckout)
        .order_by(NecesidadCheckout.orden, NecesidadCheckout.id)
        .all()
    )


@router.post("/checkout/necesidades", response_model=NecesidadCheckoutAdmin, status_code=201)
def crear_necesidad_checkout(
    cuerpo: NecesidadCheckoutGuardar,
    sesion: Session = Depends(get_sesion),
    _: Usuario = Depends(admin_actual),
):
    existente = (
        sesion.query(NecesidadCheckout)
        .filter(NecesidadCheckout.codigo == cuerpo.codigo)
        .first()
    )
    if existente:
        raise HTTPException(422, "Ya existe una necesidad con ese código")
    necesidad = NecesidadCheckout(**cuerpo.model_dump())
    sesion.add(necesidad)
    sesion.commit()
    sesion.refresh(necesidad)
    return necesidad


@router.put(
    "/checkout/necesidades/{necesidad_id}", response_model=NecesidadCheckoutAdmin
)
def actualizar_necesidad_checkout(
    necesidad_id: int,
    cuerpo: NecesidadCheckoutGuardar,
    sesion: Session = Depends(get_sesion),
    _: Usuario = Depends(admin_actual),
):
    necesidad = sesion.get(NecesidadCheckout, necesidad_id)
    if necesidad is None:
        raise HTTPException(404, "Necesidad inexistente")
    if cuerpo.codigo != necesidad.codigo:
        existente = (
            sesion.query(NecesidadCheckout)
            .filter(NecesidadCheckout.codigo == cuerpo.codigo)
            .first()
        )
        if existente:
            raise HTTPException(422, "Ya existe una necesidad con ese código")
    for campo, valor in cuerpo.model_dump().items():
        setattr(necesidad, campo, valor)
    sesion.commit()
    sesion.refresh(necesidad)
    return necesidad


@router.delete("/checkout/necesidades/{necesidad_id}", status_code=204)
def eliminar_necesidad_checkout(
    necesidad_id: int,
    sesion: Session = Depends(get_sesion),
    _: Usuario = Depends(admin_actual),
):
    necesidad = sesion.get(NecesidadCheckout, necesidad_id)
    if necesidad is None:
        raise HTTPException(404, "Necesidad inexistente")
    sesion.delete(necesidad)
    sesion.commit()


# ------------------------------------------------------- métodos de pago


TIPOS_METODO_PAGO = ("transferencia", "paypal", "otro", "flow")


@router.get("/pagos", response_model=list[MetodoPagoAdmin])
def listar_metodos_pago(
    sesion: Session = Depends(get_sesion), _: Usuario = Depends(admin_actual)
):
    return (
        sesion.query(MetodoPago).order_by(MetodoPago.orden, MetodoPago.id).all()
    )


@router.post("/pagos", response_model=MetodoPagoAdmin, status_code=201)
def crear_metodo_pago(
    cuerpo: MetodoPagoGuardar,
    sesion: Session = Depends(get_sesion),
    _: Usuario = Depends(admin_actual),
):
    if cuerpo.tipo not in TIPOS_METODO_PAGO:
        raise HTTPException(422, "Tipo de método de pago inválido")
    if not cuerpo.nombre.strip():
        raise HTTPException(422, "El nombre del método es obligatorio")
    metodo = MetodoPago(**cuerpo.model_dump())
    sesion.add(metodo)
    sesion.commit()
    sesion.refresh(metodo)
    return metodo


@router.put("/pagos/{metodo_id}", response_model=MetodoPagoAdmin)
def actualizar_metodo_pago(
    metodo_id: int,
    cuerpo: MetodoPagoGuardar,
    sesion: Session = Depends(get_sesion),
    _: Usuario = Depends(admin_actual),
):
    metodo = sesion.get(MetodoPago, metodo_id)
    if metodo is None:
        raise HTTPException(404, "Método de pago inexistente")
    if cuerpo.tipo not in TIPOS_METODO_PAGO:
        raise HTTPException(422, "Tipo de método de pago inválido")
    if not cuerpo.nombre.strip():
        raise HTTPException(422, "El nombre del método es obligatorio")
    for campo, valor in cuerpo.model_dump().items():
        setattr(metodo, campo, valor)
    sesion.commit()
    sesion.refresh(metodo)
    return metodo


@router.delete("/pagos/{metodo_id}", status_code=204)
def eliminar_metodo_pago(
    metodo_id: int,
    sesion: Session = Depends(get_sesion),
    _: Usuario = Depends(admin_actual),
):
    metodo = sesion.get(MetodoPago, metodo_id)
    if metodo is None:
        raise HTTPException(404, "Método de pago inexistente")
    sesion.delete(metodo)
    sesion.commit()


# ----------------------------------------------------------------------- medios
@router.get("/medios")
def listar_medios(_: Usuario = Depends(admin_actual)):
    directorio = ajustes.directorio_uploads
    directorio.mkdir(parents=True, exist_ok=True)
    archivos = sorted(
        (a for a in directorio.iterdir() if a.is_file()),
        key=lambda a: a.stat().st_mtime,
        reverse=True,
    )
    return [
        {"nombre": a.name, "url": f"/media/{a.name}"}
        for a in archivos
    ]


@router.post("/medios", status_code=201)
async def subir_medio(
    archivo: UploadFile = File(...), _: Usuario = Depends(admin_actual)
):
    extension = Path(archivo.filename or "").suffix.lower()
    if extension not in EXTENSIONES_PERMITIDAS:
        raise HTTPException(422, "Formato no permitido")
    nombre = f"{uuid4().hex[:10]}{extension}"
    destino = ajustes.directorio_uploads / nombre
    contenido = await archivo.read()
    if len(contenido) > 10 * 1024 * 1024:
        raise HTTPException(422, "El archivo supera los 10 MB")
    destino.write_bytes(contenido)
    return {"nombre": nombre, "url": f"/media/{nombre}"}


@router.delete("/medios/{nombre}", status_code=204)
def eliminar_medio(nombre: str, _: Usuario = Depends(admin_actual)):
    if "/" in nombre or "\\" in nombre or ".." in nombre:
        raise HTTPException(422, "Nombre inválido")
    destino = ajustes.directorio_uploads / nombre
    if not destino.is_file():
        raise HTTPException(404, "Archivo inexistente")
    destino.unlink()
