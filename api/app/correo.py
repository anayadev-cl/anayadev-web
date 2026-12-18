"""Envío de correos transaccionales del sitio.

El envío principal es la API HTTP de Resend (clave `ANAYADEV_RESEND_API_KEY`,
remitente `contacto@anayadev.cl`; el dominio `anayadev.cl` está verificado).
El fallback SMTP (`ANAYADEV_SMTP_*`) queda disponible para desarrollo o si
algún entorno todavía lo usa. Sin ninguno de los dos, el correo se registra en
el log y la función devuelve `False`: el formulario de contacto y la beta
guardan su registro en el CMS aunque el correo falle.

R-CORREO (2026-09-28): los correos pasan de texto plano a HTML con el layout
de marca (`correo_layout.py`, port del chrome de Calenzia). Todo envío lleva
versión HTML + texto plano (multipart/alternative para SMTP; `html`+`text`
para Resend) — el cliente sin HTML ve el texto, igual que antes.
"""

import json
import logging
import smtplib
import urllib.request
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.utils import formataddr

from .config import ajustes
from .correo_layout import envolver_html, envolver_texto

log = logging.getLogger("anayadev.correo")

# Dirección de contacto/remitente de los correos transaccionales del sitio.
# El dominio raíz `anayadev.cl` es el verificado en Resend (Calenzia ya envía
# desde notificaciones@/invitaciones@/seguridad@anayadev.cl), así que
# `contacto@anayadev.cl` es el From directo. Va además como Reply-To
# para que el destinatario responda a una casilla real.
EMAIL_CONTACTO = "contacto@anayadev.cl"
RESEND_API_URL = "https://api.resend.com/emails"


def _clave_resend() -> str:
    """API key de Resend: variable nueva o, por compatibilidad, SMTP_CLAVE `re_…`."""
    nueva = (ajustes.resend_api_key or "").strip()
    if nueva.startswith("re_"):
        return nueva
    legada = (ajustes.smtp_clave or "").strip()
    return legada if legada.startswith("re_") else ""


def _enviar_por_resend(
    asunto: str,
    cuerpo_html: str,
    cuerpo_texto: str,
    destino: str,
    reply_to: str | None = None,
) -> bool:
    """Envía vía la API HTTP de Resend (https://resend.com/docs/api-reference/emails/send-email)."""
    clave = _clave_resend()
    if not clave:
        return False
    datos: dict = {
        "from": formataddr((ajustes.email_nombre, EMAIL_CONTACTO)),
        "to": [destino],
        "subject": asunto,
        "html": cuerpo_html,
        "text": cuerpo_texto,
    }
    if reply_to:
        datos["reply_to"] = reply_to
    peticion = urllib.request.Request(
        RESEND_API_URL,
        data=json.dumps(datos).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {clave}",
            "Content-Type": "application/json",
            "User-Agent": "anayadev-web/1.0",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(peticion, timeout=15) as respuesta:
            log.info(
                "Correo enviado por Resend (%s) a %s: %s",
                respuesta.status,
                destino,
                asunto,
            )
            return True
    except Exception:
        log.exception("No se pudo enviar el correo por Resend: %s", asunto)
        return False


def _enviar_por_smtp(
    asunto: str,
    cuerpo_html: str,
    cuerpo_texto: str,
    destinatario: str,
    reply_to: str | None = None,
) -> bool:
    if not ajustes.smtp_host:
        return False
    remitente = EMAIL_CONTACTO
    correo_mime = MIMEMultipart("alternative")
    correo_mime["Subject"] = asunto
    correo_mime["From"] = formataddr((ajustes.email_nombre, remitente))
    correo_mime["To"] = destinatario
    if reply_to:
        correo_mime["Reply-To"] = reply_to
    correo_mime.attach(MIMEText(cuerpo_texto, "plain", "utf-8"))
    correo_mime.attach(MIMEText(cuerpo_html, "html", "utf-8"))

    try:
        with smtplib.SMTP(ajustes.smtp_host, ajustes.smtp_puerto, timeout=10) as servidor:
            if ajustes.smtp_tls:
                servidor.starttls()
            if ajustes.smtp_usuario and ajustes.smtp_clave:
                servidor.login(ajustes.smtp_usuario, ajustes.smtp_clave)
            servidor.send_message(correo_mime)
        return True
    except Exception:
        log.exception("No se pudo enviar el correo %s por SMTP", asunto)
        return False


def _enviar(
    asunto: str,
    cuerpo_html: str,
    cuerpo_texto: str,
    destino: str | None = None,
    reply_to: str | None = None,
) -> bool:
    destinatario = destino or ajustes.email_destino or EMAIL_CONTACTO
    if _clave_resend():
        if _enviar_por_resend(asunto, cuerpo_html, cuerpo_texto, destinatario, reply_to):
            return True
    if ajustes.smtp_host:
        if _enviar_por_smtp(asunto, cuerpo_html, cuerpo_texto, destinatario, reply_to):
            return True
    log.info(
        "[CORREO %s] Sin proveedor configurado o envío fallido — mensaje registrado:\n%s",
        asunto,
        cuerpo_texto,
    )
    return False


def _enviar_con_layout(
    asunto: str,
    cuerpo_texto: str,
    *,
    destino: str | None = None,
    reply_to: str | None = None,
    cuerpo_html: str | None = None,
) -> bool:
    """Convierte el texto (párrafos separados por línea en blanco) a HTML con
    el layout de marca y envía html+texto."""
    html = cuerpo_html or _texto_a_html(cuerpo_texto)
    return _enviar(
        asunto,
        envolver_html(html, titulo=asunto),
        envolver_texto(cuerpo_texto),
        destino=destino,
        reply_to=reply_to,
    )


def _texto_a_html(cuerpo_texto: str) -> str:
    """Texto plano → párrafos HTML simples (para correos internos).

    Orden IMPORTANTE: primero se escapan `&`, `<`, `>` y RECIÉN DESPUÉS los
    saltos de línea se vuelven `<br>`. Al revés (como estaba) el `<br>` recién
    insertado se escapaba a `&lt;br&gt;` y el cliente de correo lo mostraba
    LITERAL en el cuerpo — el bug del onboarding.
    """

    def _parrafo(texto: str) -> str:
        escapado = (
            texto.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        )
        return escapado.replace("\n", "<br>")

    return "".join(
        f"<p>{_parrafo(parrafo)}</p>" for parrafo in cuerpo_texto.split("\n\n")
    )


def enviar_correo_contacto(nombre: str, correo: str, mensaje: str) -> bool:
    cuerpo_texto = (
        "Nuevo mensaje desde el sitio anayadev.cl\n"
        "----------------------------------------\n\n"
        f"Nombre: {nombre}\n"
        f"Correo: {correo}\n\n"
        f"{mensaje}\n"
    )
    return _enviar_con_layout(
        f"[anayadev.cl] Mensaje de {nombre}",
        cuerpo_texto,
        destino=EMAIL_CONTACTO,
        reply_to=correo,
    )


def enviar_correo_beta(solicitud) -> bool:
    """Notifica a contacto@anayadev.cl una solicitud de acceso a la beta."""
    usa_whatsapp = "Sí" if bool(solicitud.usa_whatsapp) else "No"
    cuerpo_texto = (
        "Nueva solicitud de acceso a la beta de Calenzia\n"
        "------------------------------------------------\n\n"
        f"Nombre: {solicitud.nombre}\n"
        f"Negocio: {solicitud.negocio}\n"
        f"Rubro: {solicitud.rubro}\n"
        f"Comuna: {solicitud.comuna}\n"
        f"Correo: {solicitud.correo}\n"
        f"Teléfono: {solicitud.telefono}\n"
        f"Personas que atienden: {solicitud.personas_atienden}\n"
        f"Usa WhatsApp: {usa_whatsapp}\n\n"
        "La solicitud quedó guardada en el panel del CMS (Solicitudes beta).\n"
    )
    return _enviar_con_layout(
        f"[anayadev.cl] Solicitud beta: {solicitud.negocio}",
        cuerpo_texto,
        destino=EMAIL_CONTACTO,
        reply_to=solicitud.correo,
    )


def enviar_correo_compra(compra) -> bool:
    datos = compra.datos or {}
    modulos = "\n".join(
        f"- {m.get('nombre', m.get('modulo_codigo', '?'))}"
        + (f" (límite {m['limite_mensual']})" if m.get("limite_mensual") else "")
        for m in (compra.modulos or [])
    ) or "(sin módulos)"
    total = datos.get("total_monto") or f"{compra.total_clp} CLP"
    # Checkout nuevo (modelo de planes): mostrar Plan + periodicidad + add-ons.
    es_plan = "plan_codigo" in datos
    plan_nombre = datos.get("plan_nombre") or datos.get("plan_codigo") or "Personalizado"
    periodicidad = datos.get("periodicidad_codigo") or "—"
    addons_txt = ", ".join(datos.get("addons") or []) or "—"
    meses = int(datos.get("meses") or 1)
    total_mensual = datos.get("total_mensual_monto") or total
    pago = (
        f"Pago del período ({meses} {'mes' if meses == 1 else 'meses'}): {total}\n"
        f"Equivalente mensual: {total_mensual}\n"
        if es_plan
        else f"Total mensual: {total}\n"
    )
    seleccion = (
        f"Plan: {plan_nombre}\n"
        f"Periodicidad: {periodicidad}\n"
        f"Add-ons: {addons_txt}\n"
        f"Edición (compat): {datos.get('edicion') or 'comunicacion'}\n"
        if es_plan
        else f"Edición: {datos.get('edicion') or 'comunicacion'}\nMódulos:\n{modulos}\n"
    )
    cuerpo_texto = (
        "Nueva solicitud de compra en anayadev.cl\n"
        "------------------------------------------\n\n"
        f"Código: {compra.codigo.upper()}\n"
        f"Negocio: {datos.get('nombre_empresa', '')}\n"
        f"Slug: agenda.anayadev.cl/{datos.get('slug', '')}\n"
        f"País: {datos.get('pais', 'CL')}\n"
        f"Rubro: {datos.get('rubro_nombre', '')}\n"
        f"Equipo: {datos.get('equipo_personas') or '-'}\n"
        f"{seleccion}"
        f"Trabajadores: {datos.get('nro_trabajadores', '-')}\n"
        f"Admin: {datos.get('admin_nombre', '')} ({datos.get('admin_correo', '')})\n"
        f"Teléfono: {datos.get('admin_telefono') or '-'}\n"
        f"{datos.get('etiqueta_id_fiscal', 'RUT')}: {datos.get('id_fiscal') or '-'}\n\n"
        f"{pago}\n"
        "Revisa el panel Compras del CMS para reenviarla a Calenzia o "
        "activarla manualmente.\n"
    )
    return _enviar_con_layout(
        f"[anayadev.cl] Nueva compra: {datos.get('nombre_empresa', '')}",
        cuerpo_texto,
        reply_to=EMAIL_CONTACTO,
    )


def enviar_correo_cliente(compra) -> bool:
    datos = compra.datos or {}
    modulos = "\n".join(
        f"- {m.get('nombre', m.get('modulo_codigo', '?'))}"
        for m in (compra.modulos or [])
    ) or "(sin módulos)"
    total = datos.get("total_monto") or f"{compra.total_clp} CLP"
    es_plan = "plan_codigo" in datos
    plan_nombre = datos.get("plan_nombre") or datos.get("plan_codigo") or "Personalizado"
    periodicidad = datos.get("periodicidad_codigo") or "—"
    addons_txt = ", ".join(datos.get("addons") or []) or "—"
    meses = int(datos.get("meses") or 1)
    total_mensual = datos.get("total_mensual_monto") or total
    pago = (
        f"Pago del período ({meses} {'mes' if meses == 1 else 'meses'}) estimado: {total}\n"
        f"Equivalente mensual: {total_mensual}\n"
        if es_plan
        else f"Total mensual estimado: {total}\n"
    )
    seleccion = (
        f"Plan: {plan_nombre}\nPeriodicidad: {periodicidad}\n"
        f"Add-ons: {addons_txt}\n\n"
        if es_plan
        else f"Módulos solicitados:\n{modulos}\n\n"
    )
    cuerpo_texto = (
        "¡Gracias por solicitar Calenzia!\n"
        "--------------------------------\n\n"
        f"Hola {datos.get('admin_nombre', '')}: recibimos tu solicitud para "
        f"{datos.get('nombre_empresa', '')}.\n\n"
        "Esto es lo que quedó registrado:\n\n"
        f"Tu página: agenda.anayadev.cl/{datos.get('slug', '')}\n"
        f"País: {datos.get('pais', 'CL')}\n"
        f"Rubro: {datos.get('rubro_nombre', '')}\n"
        f"Equipo: {datos.get('equipo_personas') or '-'}\n"
        f"{seleccion}"
        f"{pago}\n"
        "Nuestro equipo revisará tu solicitud y te contactará a este correo "
        "para confirmar el paquete final, ajustar los límites a tu equipo y "
        "coordinar la activación y el pago. No pagas nada todavía.\n\n"
        "Si tienes dudas, responde este correo o escríbenos a "
        f"{EMAIL_CONTACTO}.\n\n"
        "— equipo anayadev\n"
    )
    nombre_empresa = datos.get("nombre_empresa", "")
    return _enviar_con_layout(
        f"Recibimos tu solicitud de Calenzia ({nombre_empresa})",
        cuerpo_texto,
        destino=datos.get("admin_correo", ""),
        reply_to=EMAIL_CONTACTO,
    )
