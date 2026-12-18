import logging
import re
import unicodedata
from pathlib import Path
from typing import cast
from uuid import uuid4

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from sqlalchemy.orm import Session

from .. import calenzia as integracion_calenzia
from .. import paises as catalogo_paises
from ..bd import get_sesion
from ..config import ajustes
from ..correo import (
    enviar_correo_beta,
    enviar_correo_cliente,
    enviar_correo_compra,
    enviar_correo_contacto,
)
from ..esquemas import (
    ChatbotPeticion,
    ChatbotRespuesta,
    CompraPeticion,
    CompraRespuesta,
    ContactoPeticion,
    ContactoRespuesta,
    MetodoPagoPublico,
    PlanSimularPeticion,
    SolicitudBetaPeticion,
    SolicitudBetaRespuesta,
)
from ..limites import permitido
from ..modelos import (
    Ajuste,
    Compra,
    ContenidoProducto,
    MensajeContacto,
    MetodoPago,
    NecesidadCheckout,
    Producto,
    RespuestaChatbot,
    RubroCheckout,
    Seccion,
    SolicitudBeta,
)
from ..webhook import enviar_webhook_onboarding

log = logging.getLogger("anayadev.publico")

router = APIRouter()

CLAVES_AJUSTES_PUBLICAS = frozenset(
    {
        "email_contacto",
        "whatsapp",
        "instagram",
        "footer_eslogan",
        "calenzia_modo_venta",
        "modal_activo",
        "modal_producto_slug",
        "modal_titulo",
        "modal_texto",
        "modal_cta_texto",
        "modal_cta_url",
        "modal_version",
    }
)

EXTENSIONES_PERMITIDAS = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".svg", ".pdf", ".doc", ".docx", ".xls", ".xlsx", ".txt", ".csv"}


def _url_calenzia(sesion: Session) -> str | None:
    ajuste = sesion.query(Ajuste).filter(Ajuste.clave == "calenzia_api_url").first()
    valor = (ajuste.valor if ajuste else "").strip()
    return valor or (ajustes.calenzia_api_url or "").strip() or None


def _url_paises(valores: dict[str, str]) -> str | None:
    return (valores.get("calenzia_paises_url") or "").strip() or (
        ajustes.calenzia_paises_url or ""
    ).strip() or None


def _url_precios(valores: dict[str, str]) -> str | None:
    return (valores.get("calenzia_precios_url") or "").strip() or (
        ajustes.calenzia_precios_url or ""
    ).strip() or None


def _rubros_para_checkout(sesion: Session) -> list[dict]:
    url = _url_calenzia(sesion)
    if url:
        rubros = integracion_calenzia.obtener_rubros(url)
        if rubros:
            return rubros
    return [
        {"codigo": r.codigo, "nombre": r.nombre}
        for r in sesion.query(RubroCheckout)
        .filter(RubroCheckout.activo.is_(True))
        .order_by(RubroCheckout.orden, RubroCheckout.id)
        .all()
    ]


def _normalizar(texto: str) -> str:
    sin_acentos = "".join(
        c for c in unicodedata.normalize("NFD", texto) if unicodedata.category(c) != "Mn"
    )
    return sin_acentos.lower().strip()


@router.get("/contenido")
def contenido_publico(sesion: Session = Depends(get_sesion)):
    secciones = (
        sesion.query(Seccion)
        .filter(Seccion.visible.is_(True))
        .order_by(Seccion.orden, Seccion.id)
        .all()
    )
    productos = (
        sesion.query(Producto)
        .filter(Producto.visible.is_(True))
        .order_by(Producto.orden, Producto.id)
        .all()
    )
    ajustes_cms: dict[str, str] = {
        str(a.clave): str(a.valor) for a in sesion.query(Ajuste).all()
    }
    contenidos: dict[str, object] = {
        str(c.producto_slug): c.publicado
        for c in sesion.query(ContenidoProducto)
        .filter(ContenidoProducto.estado == "publicado")
        .all()
        if c.publicado is not None
    }
    ajustes_publicos: dict[str, str] = {
        clave: valor
        for clave, valor in ajustes_cms.items()
        if clave in CLAVES_AJUSTES_PUBLICAS
    }
    ajustes_publicos.setdefault("calenzia_modo_venta", "beta")
    return {
        "secciones": [
            {
                "id": s.id,
                "slug": s.slug,
                "tipo": s.tipo,
                "titulo": s.titulo,
                "subtitulo": s.subtitulo,
                "texto": s.texto,
                "imagen_url": s.imagen_url,
                "datos": s.datos or {},
                "orden": s.orden,
                "visible": s.visible,
            }
            for s in secciones
        ],
        "productos": [
            {
                "id": p.id,
                "slug": p.slug,
                "nombre": p.nombre,
                "eslogan": p.eslogan,
                "descripcion": p.descripcion,
                "estado": p.estado,
                "caracteristicas": p.caracteristicas or [],
                "imagen_url": p.imagen_url,
                "url": p.url,
                "muestra_planes": bool(p.muestra_planes),
                "demo_url": p.demo_url,
                "contenido": contenidos.get(str(p.slug)),
                "orden": p.orden,
                "visible": p.visible,
            }
            for p in productos
        ],
        "ajustes": ajustes_publicos,
    }


@router.post("/contacto", response_model=ContactoRespuesta, status_code=201)
def recibir_contacto(
    cuerpo: ContactoPeticion,
    peticion: Request,
    sesion: Session = Depends(get_sesion),
):
    ip = peticion.client.host if peticion.client else "desconocida"
    if cuerpo.sitio_web.strip():
        raise HTTPException(422, "El mensaje no es válido")
    if not permitido(f"contacto:{ip}", 4, 600):
        raise HTTPException(429, "Demasiados mensajes. Intenta más tarde.")

    nombre = cuerpo.nombre.strip()
    correo = cuerpo.correo.strip()
    mensaje = cuerpo.mensaje.strip()

    if not nombre:
        raise HTTPException(422, "El nombre es obligatorio")
    if len(nombre) > 200:
        raise HTTPException(422, "El nombre es demasiado largo")
    if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", correo) or len(correo) > 300:
        raise HTTPException(422, "El correo no es válido")
    if not mensaje:
        raise HTTPException(422, "El mensaje es obligatorio")
    if len(mensaje) > 4000:
        raise HTTPException(422, "El mensaje es demasiado largo")

    registro = MensajeContacto(nombre=nombre, correo=correo, mensaje=mensaje)
    sesion.add(registro)
    sesion.commit()
    sesion.refresh(registro)

    # El mensaje ya quedó guardado en el CMS; un fallo del correo no rompe la
    # respuesta al visitante.
    try:
        enviar_correo_contacto(nombre, correo, mensaje)
    except Exception:
        log.exception("Fallo inesperado al notificar el mensaje de contacto")
    return ContactoRespuesta(estado="recibido", id=cast(int, registro.id))


@router.post("/beta", response_model=SolicitudBetaRespuesta, status_code=201)
def solicitar_acceso_beta(
    cuerpo: SolicitudBetaPeticion,
    peticion: Request,
    sesion: Session = Depends(get_sesion),
):
    """Formulario «Solicitar acceso a la beta» (modo beta del checkout).

    Guarda la solicitud en el CMS y notifica a contacto@anayadev.cl. Tiene
    rate limit por IP + honeypot; si el correo falla, la solicitud queda
    guardada igual.
    """
    ip = peticion.client.host if peticion.client else "desconocida"
    if cuerpo.sitio_web.strip():
        raise HTTPException(422, "La solicitud no es válida")
    if not permitido(f"beta:{ip}", 5, 600):
        raise HTTPException(429, "Demasiadas solicitudes. Intenta más tarde.")

    nombre = cuerpo.nombre.strip()
    negocio = cuerpo.negocio.strip()
    rubro = cuerpo.rubro.strip()
    comuna = cuerpo.comuna.strip()
    correo = cuerpo.correo.strip()
    telefono = cuerpo.telefono.strip()

    if not nombre:
        raise HTTPException(422, "El nombre es obligatorio")
    if len(nombre) > 200:
        raise HTTPException(422, "El nombre es demasiado largo")
    if not negocio:
        raise HTTPException(422, "El nombre del negocio es obligatorio")
    if len(negocio) > 200:
        raise HTTPException(422, "El nombre del negocio es demasiado largo")
    if not rubro:
        raise HTTPException(422, "El rubro es obligatorio")
    if len(rubro) > 200:
        raise HTTPException(422, "El rubro es demasiado largo")
    if not comuna:
        raise HTTPException(422, "La comuna es obligatoria")
    if len(comuna) > 120:
        raise HTTPException(422, "La comuna es demasiado larga")
    if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", correo) or len(correo) > 300:
        raise HTTPException(422, "El correo no es válido")
    if not telefono:
        raise HTTPException(422, "El teléfono es obligatorio")
    if len(telefono) > 80:
        raise HTTPException(422, "El teléfono es demasiado largo")
    if cuerpo.personas_atienden < 1 or cuerpo.personas_atienden > 5000:
        raise HTTPException(422, "Indica cuántas personas atienden (entre 1 y 5000)")

    registro = SolicitudBeta(
        nombre=nombre,
        negocio=negocio,
        rubro=rubro,
        comuna=comuna,
        correo=correo,
        telefono=telefono,
        personas_atienden=cuerpo.personas_atienden,
        usa_whatsapp=bool(cuerpo.usa_whatsapp),
    )
    sesion.add(registro)
    sesion.commit()
    sesion.refresh(registro)

    try:
        enviar_correo_beta(registro)
    except Exception:
        log.exception("Fallo inesperado al notificar la solicitud beta")
    return SolicitudBetaRespuesta(estado="recibida", id=cast(int, registro.id))


@router.post("/chatbot", response_model=ChatbotRespuesta)
def responder_chatbot(
    cuerpo: ChatbotPeticion,
    peticion: Request,
    sesion: Session = Depends(get_sesion),
):
    ip = peticion.client.host if peticion.client else "desconocida"
    if not permitido(f"chatbot:{ip}", 40, 300):
        raise HTTPException(429, "Demasiados mensajes. Espera un momento.")

    mensaje = _normalizar(cuerpo.mensaje)
    if not mensaje:
        raise HTTPException(422, "El mensaje está vacío")

    reglas = (
        sesion.query(RespuestaChatbot)
        .filter(RespuestaChatbot.activo.is_(True))
        .order_by(RespuestaChatbot.orden, RespuestaChatbot.id)
        .all()
    )

    mejor: RespuestaChatbot | None = None
    mejor_coincidencias = 0
    for regla in reglas:
        claves = [
            _normalizar(c)
            for c in re.split(r"[,\n]", str(regla.palabras_clave))
            if c.strip()
        ]
        coincidencias = sum(1 for c in claves if c and c in mensaje)
        if coincidencias > mejor_coincidencias:
            mejor = regla
            mejor_coincidencias = coincidencias

    if mejor is None:
        fallback = (
            sesion.query(Ajuste).filter(Ajuste.clave == "chatbot_fallback").first()
        )
        return ChatbotRespuesta(
            respuesta=str(fallback.valor)
            if fallback and fallback.valor
            else "Todavía estoy aprendiendo. Escríbenos por el formulario de contacto y te respondemos pronto."
        )

    return ChatbotRespuesta(
        respuesta=str(mejor.respuesta),
        sugerencias=[str(s) for s in cast(list, mejor.sugerencias or [])],
    )


@router.post("/chatbot/adjunto", response_model=ChatbotRespuesta)
async def chatbot_con_adjunto(
    peticion: Request,
    mensaje: str = Form(default=""),
    correo: str = Form(default=""),
    sitio_web: str = Form(default=""),
    archivo: UploadFile | None = File(default=None),
    sesion: Session = Depends(get_sesion),
):
    ip = peticion.client.host if peticion.client else "desconocida"
    if sitio_web.strip():
        raise HTTPException(422, "El mensaje no es válido")
    if not permitido(f"chatbot-adjunto:{ip}", 6, 600):
        raise HTTPException(429, "Demasiados mensajes. Intenta más tarde.")

    texto = mensaje.strip()
    correo_limpio = correo.strip()
    if correo_limpio and not re.match(
        r"^[^@\s]+@[^@\s]+\.[^@\s]+$", correo_limpio
    ):
        raise HTTPException(422, "El correo no es válido")

    ruta_adjunto = None
    nombre_archivo = None
    if archivo is not None and archivo.filename:
        extension = Path(archivo.filename or "").suffix.lower()
        if extension not in EXTENSIONES_PERMITIDAS:
            raise HTTPException(422, "Formato de archivo no permitido")
        contenido = await archivo.read()
        if len(contenido) > 10 * 1024 * 1024:
            raise HTTPException(422, "El archivo supera los 10 MB")
        nombre_archivo = archivo.filename
        nombre = f"{uuid4().hex[:10]}{extension}"
        ajustes.directorio_uploads.mkdir(parents=True, exist_ok=True)
        (ajustes.directorio_uploads / nombre).write_bytes(contenido)
        ruta_adjunto = f"/media/{nombre}"

    detalle = texto if texto else "(solo adjunto)"
    if ruta_adjunto:
        detalle = f"{detalle}\nAdjunto: {nombre_archivo} ({ruta_adjunto})"

    registro = MensajeContacto(
        nombre="Chat del sitio",
        correo=correo_limpio or "sin correo",
        mensaje=detalle,
    )
    sesion.add(registro)
    sesion.commit()
    sesion.refresh(registro)
    try:
        enviar_correo_contacto("Chat del sitio", correo_limpio or "sin correo", detalle)
    except Exception:
        log.exception("Fallo inesperado al notificar el adjunto del chat")

    if correo_limpio:
        respuesta = (
            "¡Recibido! Tu mensaje" + (" y tu archivo" if ruta_adjunto else "")
            + f" quedaron con nuestro equipo. Te responderemos a {correo_limpio}."
        )
    else:
        respuesta = (
            "¡Recibido! Tu mensaje" + (" y tu archivo" if ruta_adjunto else "")
            + " quedaron con nuestro equipo. Si quieres que te respondamos "
            "directo, deja tu correo en el campo junto al clip."
        )
    return ChatbotRespuesta(respuesta=respuesta)


@router.get("/checkout")
def catalogo_checkout(sesion: Session = Depends(get_sesion)):
    valores = {str(a.clave): str(a.valor) for a in sesion.query(Ajuste).all()}
    url = _url_calenzia(sesion)
    paises = catalogo_paises.obtener_paises(_url_paises(valores))

    modulos_calenzia = integracion_calenzia.obtener_modulos(url) if url else None
    iso_referencia = paises[0]["iso"] if paises else "CL"
    precios = catalogo_paises.obtener_precios_por_pais(
        _url_precios(valores), iso_referencia
    )
    disponibles = {m["codigo"]: m for m in (modulos_calenzia or [])}
    if modulos_calenzia is not None and precios is not None:
        # Solo conceptos contratables: módulos de Calenzia que tengan precio
        # (las ediciones `comunicacion`/`con_ia` no son módulos y no aplican).
        modulos_calenzia = [m for m in modulos_calenzia if m["codigo"] in precios]
    modulos_catalogo = [
        {
            "codigo": m["codigo"],
            "nombre": m["nombre"],
            "descripcion": m.get("descripcion") or "",
        }
        for m in (modulos_calenzia or [])
    ]

    necesidades = (
        sesion.query(NecesidadCheckout)
        .filter(NecesidadCheckout.activo.is_(True))
        .order_by(NecesidadCheckout.orden, NecesidadCheckout.id)
        .all()
    )
    rubros = _rubros_para_checkout(sesion)
    return {
        "necesidades": [
            {
                "id": n.id,
                "codigo": n.codigo,
                "etiqueta": n.etiqueta,
                "ayuda": n.ayuda,
                "modulos": [
                    str(c)
                    for c in cast(list, n.modulos or [])
                    if str(c) in disponibles
                ],
                "incluye": [
                    disponibles[str(c)]["nombre"]
                    for c in cast(list, n.modulos or [])
                    if str(c) in disponibles
                ],
            }
            for n in necesidades
        ],
        "rubros": rubros,
        "paises": paises,
        "modulos": modulos_catalogo,
    }


@router.get("/checkout/precios")
def precios_checkout(pais: str, sesion: Session = Depends(get_sesion)):
    valores = {str(a.clave): str(a.valor) for a in sesion.query(Ajuste).all()}
    paises = catalogo_paises.obtener_paises(_url_paises(valores))
    pais_datos = catalogo_paises.buscar_pais(paises, pais)
    if pais_datos is None:
        raise HTTPException(422, "El país seleccionado no existe")

    precios = catalogo_paises.obtener_precios_por_pais(
        _url_precios(valores), pais_datos["iso"]
    )
    if precios is None:
        raise HTTPException(502, "No se pudieron obtener los precios para ese país")

    return {
        "pais": pais_datos,
        "modulos": [
            {"modulo_codigo": concepto, "monto_minor": monto}
            for concepto, monto in precios.items()
        ],
    }


@router.get("/planes/catalogo")
def catalogo_planes(pais_iso: str = "CL", sesion: Session = Depends(get_sesion)):
    """Catálogo del motor de planes de Calenzia (proxy, Frente planes).

    La web calcula CERO precios: pinta este catálogo y el resultado de
    `/planes/simular`. 502 si Calenzia no responde (igual que /checkout).
    """
    url = _url_calenzia(sesion)
    if not url:
        raise HTTPException(502, "No pudimos obtener los planes. Intenta más tarde.")
    datos = integracion_calenzia.obtener_catalogo_planes(url, pais_iso)
    if datos is None:
        raise HTTPException(502, "No pudimos obtener los planes. Intenta más tarde.")
    return datos


@router.post("/planes/simular")
def simular_plan(
    cuerpo: PlanSimularPeticion, sesion: Session = Depends(get_sesion)
):
    """Corre el motor de planes (proxy a Calenzia). Devuelve el desglose exacto."""
    url = _url_calenzia(sesion)
    if not url:
        raise HTTPException(502, "No pudimos calcular tu plan. Intenta más tarde.")
    datos = integracion_calenzia.simular_plan(url, cuerpo.model_dump())
    if datos is None:
        raise HTTPException(502, "No pudimos calcular tu plan. Intenta más tarde.")
    return datos


@router.get("/pagos", response_model=list[MetodoPagoPublico])
def metodos_pago_publicos(sesion: Session = Depends(get_sesion)):
    """Métodos de pago activos para el landing.

    Solo `tipo`, `nombre` e `instrucciones_publicas` — `datos_privados`
    (credenciales futuras) nunca sale de acá.
    """
    return (
        sesion.query(MetodoPago)
        .filter(MetodoPago.activo.is_(True))
        .order_by(MetodoPago.orden, MetodoPago.id)
        .all()
    )


@router.get("/onboarding/solicitud/{token}")
def ver_solicitud_publica(token: str, sesion: Session = Depends(get_sesion)):
    """La solicitud de compra vista por su dueño, por el token del landing.

    Proxy de solo lectura del endpoint público de Calenzia
    `GET /publico/onboarding/solicitud/{token}` (contrato 8.58, sin auth:
    la credencial es el propio token). Se devuelve el JSON de Calenzia sin
    transformarlo, enriquecido con `modulos_nombre` (código → nombre del
    catálogo de Calenzia) para que el landing muestre los módulos legibles;
    si un código no está en el catálogo, el landing cae al código.
    """
    token_limpio = token.strip()
    if not token_limpio or len(token_limpio) > 100:
        raise HTTPException(404, "No encontramos ninguna solicitud con ese enlace.")
    url = _url_calenzia(sesion)
    if not url:
        raise HTTPException(502, "No pudimos consultar tu solicitud. Intenta más tarde.")
    codigo, solicitud = integracion_calenzia.obtener_solicitud_publica(url, token_limpio)
    if codigo == 404:
        raise HTTPException(404, "No encontramos ninguna solicitud con ese enlace.")
    if solicitud is None:
        raise HTTPException(502, "No pudimos consultar tu solicitud. Intenta más tarde.")

    modulos_calenzia = integracion_calenzia.obtener_modulos(url)
    nombres = {m["codigo"]: m["nombre"] for m in (modulos_calenzia or [])}
    return {**solicitud, "modulos_nombre": nombres}


@router.post("/onboarding/solicitud/{token}/cobros/{cobro_id}/voucher")
def subir_voucher_solicitud(
    token: str,
    cobro_id: str,
    archivo: UploadFile = File(...),
    sesion: Session = Depends(get_sesion),
):
    """Adjunta el comprobante desde el landing (A.3), proxy a Calenzia.

    El landing de `anayadev-web` no puede llamar a Calenzia directo (CORS):
    este proxy reenvía el multipart al endpoint público por token de la
    solicitud. No guarda nada local: el comprobante vive en Calenzia.
    """
    url = _url_calenzia(sesion)
    if not url:
        raise HTTPException(502, "No pudimos subir tu comprobante. Intenta más tarde.")

    contenido = archivo.file.read()
    codigo, datos = integracion_calenzia.subir_voucher_solicitud(
        url, token, cobro_id, contenido, archivo.filename or "comprobante"
    )
    if codigo == 200 and isinstance(datos, dict):
        return datos

    detalle = (datos or {}).get("detail") if isinstance(datos, dict) else None
    codigo_salida = codigo if codigo in (404, 409, 410, 422, 502) else 502
    raise HTTPException(
        codigo_salida,
        detalle if isinstance(detalle, str) else "No pudimos subir tu comprobante.",
    )


@router.post("/onboarding/solicitud/{token}/cobros/{cobro_id}/abonos")
def subir_abono_solicitud(
    token: str,
    cobro_id: str,
    monto: int = Form(...),
    archivo: UploadFile = File(...),
    sesion: Session = Depends(get_sesion),
):
    """Declara UN abono (monto + comprobante) desde el landing, proxy a Calenzia.

    Abonos: cada transferencia es un abono pendiente de validación. La
    respuesta trae `pagado_total`/`saldo` para que el cliente vea cuánto
    falta. No guarda nada local: el abono vive en Calenzia.
    """
    url = _url_calenzia(sesion)
    if not url:
        raise HTTPException(502, "No pudimos registrar tu abono. Intenta más tarde.")

    contenido = archivo.file.read()
    codigo, datos = integracion_calenzia.subir_abono_solicitud(
        url, token, cobro_id, monto, contenido, archivo.filename or "comprobante"
    )
    if codigo == 200 and isinstance(datos, dict):
        return datos

    detalle = (datos or {}).get("detail") if isinstance(datos, dict) else None
    codigo_salida = codigo if codigo in (404, 409, 410, 422, 502) else 502
    raise HTTPException(
        codigo_salida,
        detalle if isinstance(detalle, str) else "No pudimos registrar tu abono.",
    )


@router.post("/onboarding/solicitud/{token}/cobros/{cobro_id}/flow")
def iniciar_pago_flow_solicitud(
    token: str,
    cobro_id: str,
    sesion: Session = Depends(get_sesion),
):
    """Inicia el pago Flow desde el landing `/mi-solicitud`, proxy a Calenzia.

    Reusa el flujo de pago del contexto 1 (el mismo del landing de
    suspendidos): devuelve la URL de checkout de Flow para redirigir al
    pagador. No guarda nada local; la orden y su confirmación viven en
    Calenzia.
    """
    token_limpio = token.strip()
    if not token_limpio or len(token_limpio) > 100:
        raise HTTPException(404, "No encontramos ninguna solicitud con ese enlace.")
    url = _url_calenzia(sesion)
    if not url:
        raise HTTPException(502, "No pudimos iniciar tu pago. Intenta más tarde.")

    codigo, datos = integracion_calenzia.iniciar_pago_flow_solicitud(
        url, token_limpio, cobro_id
    )
    if codigo == 200 and isinstance(datos, dict):
        return datos

    detalle = (datos or {}).get("detail") if isinstance(datos, dict) else None
    codigo_salida = codigo if codigo in (404, 409, 410, 422, 502) else 502
    raise HTTPException(
        codigo_salida,
        detalle if isinstance(detalle, str) else "No pudimos iniciar tu pago.",
    )


@router.post("/onboarding/solicitud/{token}/aceptar")
def aceptar_plan_solicitud(token: str, sesion: Session = Depends(get_sesion)):
    """El cliente acepta el plan propuesto (proxy a Calenzia, onboarding-aceptacion).

    Sin login: la credencial es el token de la solicitud. No guarda nada local.
    """
    token_limpio = token.strip()
    if not token_limpio or len(token_limpio) > 100:
        raise HTTPException(404, "No encontramos ninguna solicitud con ese enlace.")
    url = _url_calenzia(sesion)
    if not url:
        raise HTTPException(502, "No pudimos aceptar tu plan. Intenta más tarde.")

    codigo, datos = integracion_calenzia.aceptar_plan_solicitud(url, token_limpio)
    if codigo == 200 and isinstance(datos, dict):
        return datos

    detalle = (datos or {}).get("detail") if isinstance(datos, dict) else None
    codigo_salida = codigo if codigo in (404, 409, 410, 422, 502) else 502
    raise HTTPException(
        codigo_salida,
        detalle if isinstance(detalle, str) else "No pudimos aceptar tu plan.",
    )


@router.post("/onboarding/solicitud/{token}/pedir-cambios")
def pedir_cambios_plan_solicitud(token: str, sesion: Session = Depends(get_sesion)):
    """El cliente pide conversar antes de aceptar (proxy a Calenzia).

    Sin login: la credencial es el token de la solicitud. No guarda nada local.
    """
    token_limpio = token.strip()
    if not token_limpio or len(token_limpio) > 100:
        raise HTTPException(404, "No encontramos ninguna solicitud con ese enlace.")
    url = _url_calenzia(sesion)
    if not url:
        raise HTTPException(502, "No pudimos enviar tu pedido. Intenta más tarde.")

    codigo, datos = integracion_calenzia.pedir_cambios_plan_solicitud(url, token_limpio)
    if codigo == 200 and isinstance(datos, dict):
        return datos

    detalle = (datos or {}).get("detail") if isinstance(datos, dict) else None
    codigo_salida = codigo if codigo in (404, 409, 410, 422, 502) else 502
    raise HTTPException(
        codigo_salida,
        detalle if isinstance(detalle, str) else "No pudimos enviar tu pedido.",
    )


_PATRON_SLUG = re.compile(r"^[a-z][a-z0-9]*(-[a-z0-9]+)*$")

_EDICIONES_VALIDAS = ("comunicacion", "con_ia")


@router.get("/slug-disponible")
def consultar_slug_disponible(slug: str, sesion: Session = Depends(get_sesion)):
    candidato = slug.strip().lower()
    if not _PATRON_SLUG.match(candidato):
        raise HTTPException(422, "Formato de slug inválido")

    url = _url_calenzia(sesion)
    if url:
        disponible = integracion_calenzia.slug_disponible(url, candidato)
        if disponible is not None:
            return {"slug": candidato, "disponible": disponible}

    local = (
        sesion.query(Compra)
        .filter(
            Compra.estado.in_(["pendiente_pago", "pagada", "enviada"]),
        )
        .all()
    )
    ocupado = any(
        (c.datos or {}).get("slug") == candidato for c in local  # type: ignore[call-overload]
    )
    return {"slug": candidato, "disponible": not ocupado}


@router.post("/compras", response_model=CompraRespuesta, status_code=201)
def crear_compra(cuerpo: CompraPeticion, sesion: Session = Depends(get_sesion)):
    slug = cuerpo.slug.strip().lower()
    if not _PATRON_SLUG.match(slug):
        raise HTTPException(
            422,
            "El slug debe empezar con letra minúscula, contener solo letras "
            "minúsculas, dígitos o guiones, y no tener guiones al inicio, al "
            "final o consecutivos.",
        )
    if not cuerpo.nombre_empresa.strip():
        raise HTTPException(422, "El nombre del negocio es obligatorio")
    if cuerpo.tipo_entidad not in ("empresa", "persona_natural"):
        raise HTTPException(422, "Tipo de entidad inválido")
    if not cuerpo.admin_nombre.strip():
        raise HTTPException(422, "El nombre del administrador es obligatorio")
    if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", cuerpo.admin_correo.strip()):
        raise HTTPException(422, "El correo del administrador no es válido")

    edicion = (cuerpo.edicion or "comunicacion").strip().lower()
    if edicion not in _EDICIONES_VALIDAS:
        raise HTTPException(
            422, "La edición debe ser 'comunicacion' o 'con_ia'"
        )

    url = _url_calenzia(sesion)
    if url:
        disponible = integracion_calenzia.slug_disponible(url, slug)
        if disponible is False:
            raise HTTPException(
                409, "Ese nombre ya está en uso. Prueba con otro parecido."
            )

    rubro_codigo = cuerpo.rubro_codigo.strip().lower()
    rubros = _rubros_para_checkout(sesion)
    rubro = next((r for r in rubros if r["codigo"] == rubro_codigo), None)
    if rubro is None:
        raise HTTPException(422, "El rubro seleccionado no existe")

    modulos_calenzia = integracion_calenzia.obtener_modulos(url) if url else None
    if modulos_calenzia is None:
        raise HTTPException(
            502, "No pudimos verificar el catálogo de módulos de Calenzia. Intenta más tarde."
        )
    catalogo_por_codigo = {m["codigo"]: m for m in modulos_calenzia}

    necesidades_existentes = {
        str(n.codigo): n
        for n in sesion.query(NecesidadCheckout)
        .filter(NecesidadCheckout.activo.is_(True))
        .all()
    }
    codigos_seleccionados: dict[str, None] = {}
    for codigo_necesidad in cuerpo.necesidades:
        necesidad = necesidades_existentes.get(codigo_necesidad.strip().lower())
        if necesidad is None:
            raise HTTPException(422, f"La necesidad '{codigo_necesidad}' no existe")
        for codigo_modulo in cast(list, necesidad.modulos or []):
            if codigo_modulo == "ia":
                # Puente temporal (bloque 1): la IA ya no es un módulo sino la
                # edición `con_ia`; el módulo `ia` no existe en Calenzia 8.58.
                continue
            codigos_seleccionados[codigo_modulo] = None

    for codigo_modulo in cuerpo.modulos_extra:
        codigo = codigo_modulo.strip().lower()
        if not codigo:
            continue
        if codigo not in catalogo_por_codigo:
            raise HTTPException(
                422, f"El módulo '{codigo_modulo}' no existe o no está disponible"
            )
        codigos_seleccionados[codigo] = None

    for codigo_modulo in codigos_seleccionados:
        if codigo_modulo not in catalogo_por_codigo:
            raise HTTPException(
                422, f"El módulo '{codigo_modulo}' no existe en el catálogo de Calenzia"
            )

    valores = {str(a.clave): str(a.valor) for a in sesion.query(Ajuste).all()}
    paises = catalogo_paises.obtener_paises(_url_paises(valores))
    pais_datos = catalogo_paises.buscar_pais(paises, cuerpo.pais)
    if pais_datos is None:
        raise HTTPException(422, "El país seleccionado no existe")

    id_fiscal = (cuerpo.id_fiscal or "").strip() or None

    # --- Modelo de PLANES (checkout nuevo, aditivo) ---
    # El front manda SIEMPRE plan_codigo/periodicidad_codigo/addons (aunque
    # plan_codigo sea null para Personalizado). Si vienen esas claves, el precio
    # sale del MOTOR de Calenzia y se manda al webhook EXACTAMENTE la misma
    # tupla: lo mostrado = lo cobrado = lo aprovisionado. Sin esas claves se
    # conserva el flujo legacy (edicion + módulos).
    usa_plan = (
        "plan_codigo" in cuerpo.model_fields_set
        or "periodicidad_codigo" in cuerpo.model_fields_set
        or "addons" in cuerpo.model_fields_set
    )

    # Fiscales DIFERIDOS en el checkout de planes: el identificador se puede
    # completar al activar/facturar, así que no se exige por país en esta rama.
    # El flujo legacy conserva la regla de `id_fiscal_obligatorio`.
    if not usa_plan and pais_datos.get("id_fiscal_obligatorio") and not id_fiscal:
        raise HTTPException(
            422,
            f"El {pais_datos.get('etiqueta_id_fiscal', 'identificador fiscal')} es obligatorio",
        )

    # El checkout manda el número exacto de trabajadores que escribió el
    # dueño. El fallback a 1 solo cubre clientes viejos del formulario de
    # rangos, que no mandaban el número.
    nro_trabajadores = (
        cuerpo.nro_trabajadores if cuerpo.nro_trabajadores is not None else 1
    )

    if usa_plan:
        plan_codigo = (cuerpo.plan_codigo or "").strip().lower() or None
        periodicidad_codigo = (
            cuerpo.periodicidad_codigo or "mensual"
        ).strip().lower()
        addons = [a.strip().lower() for a in cuerpo.addons if a.strip()]

        catalogo = (
            integracion_calenzia.obtener_catalogo_planes(url, pais_datos["iso"])
            if url
            else None
        )
        if catalogo is None:
            raise HTTPException(
                502,
                "No pudimos verificar los planes de Calenzia. Intenta más tarde.",
            )
        codigos_plan = {p.get("codigo") for p in catalogo.get("planes", [])}
        if plan_codigo is not None and plan_codigo not in codigos_plan:
            raise HTTPException(422, "El plan seleccionado no existe")
        codigos_periodicidad = {
            p.get("codigo") for p in catalogo.get("periodicidades", [])
        }
        if periodicidad_codigo not in codigos_periodicidad:
            raise HTTPException(422, "La periodicidad seleccionada no existe")
        addons_validos = {
            f.get("codigo")
            for f in catalogo.get("funciones", [])
            if f.get("tipo") == "addon"
        }
        if any(a not in addons_validos for a in addons):
            raise HTTPException(422, "Hay un add-on que no existe")
        if plan_codigo is not None and addons:
            raise HTTPException(
                422, "Los add-ons solo aplican al plan Personalizado"
            )

        # Compat: la edición se deriva del plan (premium → con_ia).
        edicion = "con_ia" if plan_codigo == "premium" else "comunicacion"

        seleccion = {
            "plan_codigo": plan_codigo,
            "addons": addons,
            "nro_trabajadores": nro_trabajadores,
            "periodicidad_codigo": periodicidad_codigo,
            "pais_iso": pais_datos["iso"],
        }
        simulacion = (
            integracion_calenzia.simular_plan(url, seleccion) if url else None
        )
        if simulacion is None:
            raise HTTPException(
                502, "No pudimos calcular tu plan. Intenta más tarde."
            )
        total_mensual = int(simulacion.get("total") or 0)
        meses = max(int(simulacion.get("meses") or 1), 1)
        # El checkout cobra el período completo por adelantado (N meses).
        total_plan = int(simulacion.get("total_periodo") or total_mensual)
        total_monto_plan = catalogo_paises.formatear_monto(total_plan, pais_datos)
        total_mensual_monto = catalogo_paises.formatear_monto(
            total_mensual, pais_datos
        )
        plan_nombre = next(
            (
                p.get("nombre")
                for p in catalogo.get("planes", [])
                if p.get("codigo") == plan_codigo
            ),
            "Personalizado",
        )

        compra = Compra(
            codigo=uuid4().hex[:12],
            estado="pendiente_pago",
            datos={
                "slug": slug,
                "nombre_empresa": cuerpo.nombre_empresa.strip(),
                "tipo_entidad": cuerpo.tipo_entidad,
                "rubro_codigo": rubro_codigo,
                "rubro_nombre": rubro["nombre"],
                "pais": pais_datos["iso"],
                "moneda": pais_datos["moneda"],
                "locale": pais_datos["locale"],
                "decimales": pais_datos["decimales"],
                "simbolo_moneda": pais_datos["simbolo_moneda"],
                "etiqueta_id_fiscal": pais_datos["etiqueta_id_fiscal"],
                "prefijo_telefono": pais_datos["prefijo_telefono"],
                "id_fiscal": id_fiscal,
                "total_minor": total_plan,
                "total_monto": total_monto_plan,
                "total_mensual_minor": total_mensual,
                "total_mensual_monto": total_mensual_monto,
                "meses": meses,
                "timezone": "America/Santiago",
                "equipo_personas": (cuerpo.equipo_personas or "").strip() or None,
                "necesidades": [],
                "modulos_extra": [],
                "admin_nombre": cuerpo.admin_nombre.strip(),
                "admin_correo": cuerpo.admin_correo.strip(),
                "admin_telefono": (cuerpo.admin_telefono or "").strip() or None,
                "edicion": edicion,
                "nro_trabajadores": nro_trabajadores,
                "plan_codigo": plan_codigo,
                "plan_nombre": plan_nombre,
                "periodicidad_codigo": periodicidad_codigo,
                "addons": addons,
                "tramo_codigo": simulacion.get("tramo_codigo"),
                "descuento_pct": simulacion.get("descuento_pct"),
                "respuestas": dict(cuerpo.respuestas or {}),
            },
            modulos=[],
            total_clp=total_plan,
        )
        sesion.add(compra)
        sesion.commit()
        sesion.refresh(compra)
        enviar_correo_compra(compra)
        enviar_correo_cliente(compra)
        return compra

    precios = catalogo_paises.obtener_precios_por_pais(
        _url_precios(valores), pais_datos["iso"]
    )
    modulos_seleccionados = [
        {
            "modulo_codigo": codigo_modulo,
            "nombre": catalogo_por_codigo[codigo_modulo]["nombre"],
            "precio_mensual_clp": precios.get(codigo_modulo, 0)
            if precios is not None
            else 0,
            "limite_mensual": None,
        }
        for codigo_modulo in codigos_seleccionados
    ]
    # Pulido 1 (bug de dinero): el total debe calcularse IGUAL que el
    # checkout — (precio_edicion × nro_trabajadores) + Σ módulos. Antes solo
    # se sumaban los módulos y el correo "Recibimos tu solicitud" mostraba
    # un total menor que el que el cliente vio en /comprar.
    total_minor: int | None = None
    if precios is not None:
        total_modulos_minor = sum(m["precio_mensual_clp"] for m in modulos_seleccionados)
        total_edicion = precios.get(edicion, 0) * nro_trabajadores
        total_minor = total_modulos_minor + total_edicion
    total_monto = (
        catalogo_paises.formatear_monto(total_minor, pais_datos)
        if total_minor is not None
        else None
    )

    compra = Compra(
        codigo=uuid4().hex[:12],
        estado="pendiente_pago",
        datos={
            "slug": slug,
            "nombre_empresa": cuerpo.nombre_empresa.strip(),
            "tipo_entidad": cuerpo.tipo_entidad,
            "rubro_codigo": rubro_codigo,
            "rubro_nombre": rubro["nombre"],
            "pais": pais_datos["iso"],
            "moneda": pais_datos["moneda"],
            "locale": pais_datos["locale"],
            "decimales": pais_datos["decimales"],
            "simbolo_moneda": pais_datos["simbolo_moneda"],
            "etiqueta_id_fiscal": pais_datos["etiqueta_id_fiscal"],
            "prefijo_telefono": pais_datos["prefijo_telefono"],
            "id_fiscal": id_fiscal,
            "total_minor": total_minor,
            "total_monto": total_monto,
            "timezone": "America/Santiago",
            "equipo_personas": (cuerpo.equipo_personas or "").strip() or None,
            "necesidades": [n.strip().lower() for n in cuerpo.necesidades],
            "modulos_extra": [m.strip().lower() for m in cuerpo.modulos_extra],
            "admin_nombre": cuerpo.admin_nombre.strip(),
            "admin_correo": cuerpo.admin_correo.strip(),
            "admin_telefono": (cuerpo.admin_telefono or "").strip() or None,
            "edicion": edicion,
            "nro_trabajadores": nro_trabajadores,
            "respuestas": dict(cuerpo.respuestas or {}),
        },
        modulos=modulos_seleccionados,
        # Mismo total que el checkout (unidades menores, edición incluida).
        total_clp=total_minor if total_minor is not None else 0,
    )
    sesion.add(compra)
    sesion.commit()
    sesion.refresh(compra)
    enviar_correo_compra(compra)
    enviar_correo_cliente(compra)
    return compra


@router.post("/compras/{compra_id}/pagar", response_model=CompraRespuesta)
def pagar_compra(compra_id: int, sesion: Session = Depends(get_sesion)):
    compra = sesion.get(Compra, compra_id)
    if compra is None:
        raise HTTPException(404, "Compra inexistente")
    if compra.estado == "enviada":
        return compra

    estado, respuesta = enviar_webhook_onboarding(compra, sesion)
    compra.estado = estado  # type: ignore[assignment]
    compra.respuesta_webhook = respuesta  # type: ignore[assignment]
    sesion.commit()
    sesion.refresh(compra)
    return compra
