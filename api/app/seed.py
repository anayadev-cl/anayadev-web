"""Siembra inicial: admin, ajustes, secciones, productos y contenido editable.

Solo inserta lo que falta: si la tabla ya tiene datos, no toca nada. Los
datos existentes del CMS nunca se sobrescriben.
"""

import logging
from copy import deepcopy

from sqlalchemy import text
from sqlalchemy.orm import Session

from .bd import SesionLocal
from .config import ajustes
from .modelos import (
    Ajuste,
    ContenidoProducto,
    MetodoPago,
    ModuloCheckout,
    NecesidadCheckout,
    Producto,
    RespuestaChatbot,
    RubroCheckout,
    Seccion,
    Usuario,
)
from .seguridad import encriptar_clave

log = logging.getLogger("anayadev.seed")

AJUSTES_INICIALES = {
    "email_contacto": "hola@anayadev.cl",
    "whatsapp": "+56 9 0000 0000",
    "instagram": "@anayadev_cl",
    "footer_eslogan": "Inteligencia que conecta",
    "chatbot_fallback": (
        "Buena pregunta. Todavía estoy aprendiendo, pero puedes escribirnos "
        "a través del formulario de contacto y te respondemos de persona a "
        "persona."
    ),
    "webhook_onboarding_url": "",
    "webhook_onboarding_secreto": "",
    "calenzia_api_url": "",
    "calenzia_paises_url": "",
    "calenzia_precios_url": "",
    # Modo de venta de Calenzia: "beta" (formulario de solicitud de acceso)
    # o "checkout" (flujo actual de compra). Se cambia en Ajustes del CMS.
    "calenzia_modo_venta": "beta",
    "modal_activo": "0",
    "modal_producto_slug": "calenzia",
    "modal_titulo": "Conoce Calenzia",
    "modal_texto": (
        "Agenda, cobra y fideliza a tus clientes con IA. "
        "Descubre cómo Calenzia se adapta a tu negocio."
    ),
    "modal_cta_texto": "Ver Calenzia",
    "modal_cta_url": "/calenzia",
    "modal_version": "1",
}

SECCIONES_INICIALES = [
    {
        "slug": "hero",
        "tipo": "hero",
        "titulo": "Inteligencia que conecta",
        "subtitulo": (
            "Construimos productos de software potenciados con inteligencia "
            "artificial: herramientas personalizables que resuelven problemas "
            "reales de negocios, de Chile hacia Latinoamérica."
        ),
        "texto": "",
        "imagen_url": None,
        "datos": {
            "badge": "SaaS con IA en el core",
            "botones": [],
            "resumen": [
                "1 producto en producción",
                "1 producto en desarrollo",
                "IA en el núcleo de todo",
                "Hecho en Chile, rumbo a LATAM",
            ],
        },
        "orden": 0,
    },
    {
        "slug": "circuito",
        "tipo": "circuito",
        "titulo": "Un circuito, la familia ZIA",
        "subtitulo": (
            "Cada producto de anayadev nace con inteligencia artificial en su "
            "núcleo y con la personalización como regla: tu negocio no se "
            "adapta al software, el software se adapta a tu negocio."
        ),
        "texto": "",
        "imagen_url": None,
        "datos": {
            "items": [
                {
                    "titulo": "IA en el core",
                    "texto": (
                        "La inteligencia artificial no es un accesorio: está "
                        "dentro del flujo, agendando, atendiendo y aprendiendo "
                        "de cada negocio."
                    ),
                },
                {
                    "titulo": "Personalización profunda",
                    "texto": (
                        "Branding, vocabulario, módulos y flujos que se ajustan "
                        "al rubro de cada cliente, sin tocar el código."
                    ),
                },
                {
                    "titulo": "Servicio cercano",
                    "texto": (
                        "Trato directo con quien construye el producto: la "
                        "empresa crece, pero la conversación sigue siendo de "
                        "persona a persona."
                    ),
                },
                {
                    "titulo": "Familia ZIA",
                    "texto": (
                        "Calenzia, Soluzia… el sufijo zia firma cada producto "
                        "con su inteligencia: diferentes soluciones, una misma "
                        "inteligencia que conecta."
                    ),
                },
            ]
        },
        "orden": 1,
    },
    {
        "slug": "productos",
        "tipo": "productos",
        "titulo": "El catálogo",
        "subtitulo": (
            "La familia ZIA: los productos inteligentes de anayadev. "
            "Diferentes soluciones, una misma inteligencia que conecta."
        ),
        "texto": "",
        "imagen_url": None,
        "datos": {"badge": "Familia ZIA"},
        "orden": 2,
    },
    {
        "slug": "proceso",
        "tipo": "proceso",
        "titulo": "Cómo construimos",
        "subtitulo": (
            "Un proceso corto entre la idea y el producto vivo, con la "
            "inteligencia artificial integrada desde el primer día."
        ),
        "texto": "",
        "imagen_url": None,
        "datos": {
            "items": [
                {
                    "titulo": "Escuchar",
                    "texto": (
                        "Entendemos el problema real del negocio antes de "
                        "escribir una línea de código."
                    ),
                },
                {
                    "titulo": "Diseñar con IA",
                    "texto": (
                        "Definimos dónde la inteligencia artificial aporta de "
                        "verdad: como motor, no como demo."
                    ),
                },
                {
                    "titulo": "Construir",
                    "texto": (
                        "Stack moderno y robusto — FastAPI, React y PostgreSQL — "
                        "pensado para escalar contigo."
                    ),
                },
                {
                    "titulo": "Acompañar",
                    "texto": (
                        "Después del lanzamiento seguimos cerca: el producto "
                        "evoluciona junto a tu negocio."
                    ),
                },
            ]
        },
        "orden": 3,
    },
    {
        "slug": "contacto",
        "tipo": "contacto",
        "titulo": "Conversemos",
        "subtitulo": (
            "El chat es nuestro canal directo: atiende tanto a futuros "
            "clientes como a quienes ya usan Calenzia. Puedes adjuntar "
            "documentos y te respondemos de persona a persona."
        ),
        "texto": "",
        "imagen_url": None,
        "datos": {},
        "orden": 4,
    },
]

# Borradores nuevos de las reglas #2, #3 y #4 del chatbot (orden 1, 2 y 3).
# No se publican solos: Elie los revisa y publica desde /admin → Chatbot.
BORRADORES_CHATBOT = {
    1: {
        "respuesta": (
            "Calenzia es una agenda online para negocios de servicios en Chile, "
            "con un asistente de IA que agenda por la web y por WhatsApp, 24/7. "
            "Estamos en beta por invitación y durante la beta el acceso es sin "
            "costo.\n\n"
            "Si quieres postular a un cupo, completa el formulario en "
            "/solicitar-acceso y te contactamos."
        ),
        "sugerencias": [
            "Solicitar acceso a la beta",
            "¿Cuánto cuesta después de la beta?",
            "¿Qué planes tiene?",
        ],
    },
    2: {
        "respuesta": (
            "Durante la beta el acceso a Calenzia es sin costo: no hay compra ni "
            "pago en línea. Puedes solicitar acceso en /solicitar-acceso y te "
            "contactamos para coordinar tu cupo.\n\n"
            "Cuando termine la beta, los planes serán por persona que atiende: "
            "Básico $9.900/mes y Premium $17.900/mes, IVA incluido. Estos serán los "
            "precios al lanzamiento. El Básico incluye 100 Reservas IA, 20 "
            "informes, 10 campañas, 30 presupuestos y 5 imágenes por persona al "
            "mes; Premium incluye 250 Reservas IA, 60 informes, 30 campañas, 100 "
            "presupuestos y 15 imágenes. También podrás sumar bolsas extra que no "
            "vencen."
        ),
        "sugerencias": [
            "Solicitar acceso a la beta",
            "¿Qué planes tiene?",
            "Hablar con una persona",
        ],
    },
    3: {
        "respuesta": (
            "Calenzia tiene dos planes por persona que atiende: Básico "
            "($9.900/mes, IVA incluido) con 100 Reservas IA, 20 informes, 10 campañas, "
            "30 presupuestos y 5 imágenes; y Premium ($17.900/mes, IVA incluido) con 250 "
            "Reservas IA, 60 informes, 30 campañas, 100 presupuestos y 15 "
            "imágenes. Estos serán los precios al lanzamiento.\n\n"
            "Si necesitas más, puedes sumar bolsas extra que no vencen: Reservas "
            "IA de 100 ($7.900) o 500 ($29.900); informes de 10 ($1.200) o 30 "
            "($3.000); campañas de 10 ($500) o 30 ($1.200); presupuestos de 25 "
            "($900) o 100 ($3.000); e imágenes de 10 ($1.500) o 30 ($3.900).\n\n"
            "Durante la beta el acceso es sin costo. Postula en /solicitar-acceso."
        ),
        "sugerencias": [
            "Solicitar acceso a la beta",
            "¿Qué es Calenzia?",
            "Hablar con una persona",
        ],
    },
}

RESPUESTAS_CHATBOT_INICIALES = [
    {
        "palabras_clave": "hola, buenas, buenos dias, buenas tardes, hey",
        "respuesta": (
            "¡Hola! Soy el asistente virtual de anayadev. Puedo contarte sobre "
            "Calenzia, la familia ZIA o cómo comprar un producto para tu "
            "negocio. ¿Qué te gustaría saber?"
        ),
        "sugerencias": [
            "¿Qué es Calenzia?",
            "¿Cómo la adquiero?",
            "¿Qué es la familia ZIA?",
            "Hablar con una persona",
        ],
        "orden": 0,
    },
    {
        "palabras_clave": "calenzia, agenda, agendar, reservas, citas, calendario",
        "respuesta": (
            "Calenzia es nuestro SaaS de agendamiento con IA en el core: "
            "reservas en línea, panel de administración, recordatorios "
            "automáticos, integración con WhatsApp y mucho más. Cada negocio "
            "lo personaliza con su branding, vocabulario y módulos.\n\n"
            "Puedes probar el demo o comprarla para tu negocio desde el botón "
            "«Comprar Calenzia»."
        ),
        "sugerencias": ["¿Cómo la adquiero?", "¿Tiene demo?", "¿Qué módulos tiene?"],
        "orden": 1,
    },
    {
        "palabras_clave": "comprar, compra, compro, pago, pagar, precio, precios, cuanto cuesta, adquirir, adquiero, valor",
        "respuesta": (
            "Puedes adquirir Calenzia directo desde el sitio: presiona «Comprar "
            "Calenzia», responde unas preguntas sobre tu negocio y envía tu "
            "solicitud. Nuestro equipo la revisa, activa tu cuenta y te "
            "contacta por correo."
        ),
        "sugerencias": ["¿Qué módulos tiene?", "Hablar con una persona"],
        "orden": 2,
    },
    {
        "palabras_clave": "modulos, modulo, plan, planes",
        "respuesta": (
            "Al comprar eliges los módulos que tu negocio necesita: agenda, "
            "asistente IA, recordatorios por WhatsApp, campañas, presupuestos, "
            "inventario, reportes avanzados y más. Cada módulo suma al valor "
            "mensual y puedes empezar solo con lo esencial."
        ),
        "sugerencias": ["¿Cómo la adquiero?", "¿Qué es Calenzia?"],
        "orden": 3,
    },
    {
        "palabras_clave": "demo, probar, prueba",
        "respuesta": (
            "Claro: puedes recorrer Calenzia con datos de ejemplo en el demo "
            "público en agenda.anayadev.cl/demo, sin registrarte."
        ),
        "sugerencias": ["¿Cómo la adquiero?", "¿Qué módulos tiene?"],
        "orden": 4,
    },
    {
        "palabras_clave": "soluzia, soporte, mesa de ayuda, tickets, helpdesk",
        "respuesta": (
            "Soluzia es nuestra mesa de ayuda inteligente con IA: tickets, "
            "chat en tiempo real y respuestas basadas en el conocimiento de "
            "tu negocio. Está en desarrollo — pronto habrá más detalles."
        ),
        "sugerencias": ["¿Qué es la familia ZIA?", "Hablar con una persona"],
        "orden": 5,
    },
    {
        "palabras_clave": "zia, familia, productos, anayadev, empresa, quienes son",
        "respuesta": (
            "anayadev es nuestra marca, e «Inteligencia que conecta» su "
            "concepto. La familia ZIA reúne los productos con IA: Calenzia "
            "(CALENdario + zIA), Soluzia (SOLUción + zIA) y los que vendrán. "
            "Diferentes soluciones, una misma inteligencia que conecta."
        ),
        "sugerencias": ["¿Qué es Calenzia?", "¿Qué es Soluzia?"],
        "orden": 6,
    },
    {
        "palabras_clave": (
            "contacto, correo, email, whatsapp, humano, persona, hablar con, "
            "asesor, atencion, ayuda, consulta"
        ),
        "respuesta": (
            "Yo mismo puedo pasarte con el equipo: deja tu correo en el campo "
            "junto al clip y adjunta lo que necesites (documentos, "
            "pantallazos). También puedes escribirnos a hola@anayadev.cl o "
            "por WhatsApp. Te respondemos de persona a persona."
        ),
        "sugerencias": ["¿Qué es Calenzia?", "¿Cómo la adquiero?"],
        "orden": 7,
    },
    {
        "palabras_clave": (
            "soy cliente, tengo cuenta, mi cuenta, soporte, problema, "
            "no funciona, error, mi negocio, ya uso calenzia"
        ),
        "respuesta": (
            "Si ya usas Calenzia, este mismo chat es tu canal: deja tu correo "
            "junto al clip y adjunta lo que necesites (pantallazos, "
            "documentos). Nuestro equipo lo revisa y te responde directo."
        ),
        "sugerencias": ["Adjuntar un documento", "¿Qué es la familia ZIA?"],
        "orden": 8,
    },
    {
        "palabras_clave": (
            "adjuntar, adjunto, documento, archivo, pdf, imagen, pantallazo, "
            "screenshot, subir"
        ),
        "respuesta": (
            "Puedes adjuntar archivos con el clip de la barra del chat: "
            "documentos, imágenes y PDF. Si dejas tu correo junto al clip, te "
            "respondemos con todo el contexto."
        ),
        "sugerencias": ["Hablar con una persona"],
        "orden": 9,
    },
    {
        "palabras_clave": "gracias, excelente, perfecto, genial",
        "respuesta": "¡Gracias a ti! Cualquier otra duda, aquí estoy.",
        "sugerencias": ["¿Cómo la adquiero?", "¿Qué es la familia ZIA?"],
        "orden": 10,
    },
]

MODULOS_CHECKOUT_INICIALES = [
    ("agenda", "Agenda", "Agenda y calendario de citas para tu equipo.", 0, None),
    ("agendamiento_publico", "Agendamiento público", "Tus clientes reservan en línea desde tu propia página.", 0, None),
    ("whatsapp", "Recordatorios WhatsApp", "Recordatorios y conversaciones por WhatsApp.", 0, 500),
    ("campanas", "Campañas", "Marketing y comunicaciones masivas a tus clientes.", 0, 2000),
    ("presupuestos", "Presupuestos", "Envía presupuestos y haz seguimiento.", 0, None),
    ("inventario", "Inventario", "Controla productos y stock.", 0, None),
    ("reportes_avanzados", "Reportes avanzados", "Métricas y reportes del negocio.", 0, None),
    ("encuestas", "Encuestas", "Encuestas de satisfacción a tus clientes.", 0, None),
    ("branding_avanzado", "Branding avanzado", "Personaliza la plataforma con tu marca a fondo.", 0, None),
    ("sobrecupos", "Sobrecupos", "Agendar fuera del horario estricto.", 0, None),
]

RUBROS_CHECKOUT_INICIALES = [
    ("terapias", "Terapias y salud"),
    ("belleza", "Belleza y estética"),
    ("servicios", "Servicios profesionales"),
    ("otros", "Otro rubro"),
]

NECESIDADES_CHECKOUT_INICIALES = [
    (
        "reservas_online",
        "¿Quieres que tus clientes reserven solos, sin llamarte?",
        "Tus clientes eligen su hora desde tu propia página, a cualquier hora.",
        ["agenda", "agendamiento_publico"],
    ),
    (
        "whatsapp",
        "¿Quieres recordatorios automáticos por WhatsApp?",
        "Tus clientes recuerdan su hora sin que tengas que hacer nada.",
        ["whatsapp"],
    ),
    (
        "crecimiento",
        "¿Quieres llegar a más clientes con campañas?",
        "Promociones y mensajes masivos a tu cartera de clientes.",
        ["campanas"],
    ),
]

PRODUCTOS_INICIALES = [
    {
        "slug": "calenzia",
        "nombre": "Calenzia",
        "eslogan": "Tu agenda, con inteligencia",
        "descripcion": (
            "SaaS de agendamiento multitenant con IA en el core: reservas en "
            "línea, panel de administración, staff y clientes, todo en una "
            "plataforma que se adapta a cada negocio."
        ),
        "estado": "activo",
        "caracteristicas": [
            "Reservas en línea con wizard público",
            "Agente de IA que agienda y conversa",
            "Recordatorios automáticos por correo",
            "Integración con WhatsApp",
            "Campañas, presupuestos e inventario",
            "Branding y vocabulario por negocio",
        ],
        "imagen_url": "/calenzia1.png",
        "url": "https://agenda.anayadev.cl",
        "muestra_planes": True,
        "demo_url": None,
        "orden": 0,
    },
    {
        "slug": "soluzia",
        "nombre": "Soluzia",
        "eslogan": "La solución, con inteligencia",
        "descripcion": (
            "Mesa de ayuda inteligente con IA para equipos de soporte. "
            "Actualmente en desarrollo: pronto habrá más detalles."
        ),
        "estado": "en_desarrollo",
        "caracteristicas": [
            "Mesa de ayuda con tickets",
            "Chat en tiempo real",
            "Respuestas basadas en el conocimiento de tu negocio",
        ],
        "imagen_url": None,
        "url": None,
        "muestra_planes": False,
        "demo_url": None,
        "orden": 1,
    },
    {
        "slug": "proximamente",
        "nombre": "Lo que viene",
        "eslogan": "Más piezas del circuito en camino",
        "descripcion": (
            "Estamos diseñando los próximos productos de la familia anayadev. "
            "Si tu negocio tiene una necesidad sin resolver, quizás sea el "
            "siguiente nodo."
        ),
        "estado": "proximamente",
        "caracteristicas": [
            "Nuevas herramientas para nuevos rubros",
            "Siempre con IA en el core",
            "Personalizables desde el día uno",
        ],
        "imagen_url": None,
        "url": None,
        "muestra_planes": False,
        "demo_url": None,
        "orden": 2,
    },
]


# Contenido editable de la página de Calenzia. Se siembra como BORRADOR
# (el endpoint público no lo muestra hasta que se publique desde /admin).
CONTENIDO_CALENZIA_INICIAL = {
    "version": 2,
    "hero": {
        "sello": "Beta por invitación",
        "descripcion": (
            "Calenzia es una agenda online con un asistente de IA que agenda por "
            "la web y por WhatsApp, 24/7. Está pensada para peluquerías, "
            "clínicas, centros de estética y otros negocios de servicios en Chile."
        ),
        "caracteristicas": [
            "Agenda online con asistente de IA por la web y por WhatsApp, 24/7",
            "Hecha para peluquerías, clínicas, centros de estética y negocios de servicios en Chile",
            "Tus clientes reservan solos con el asistente",
            "Tú mantienes el control: pausa el asistente y responde desde tu bandeja cuando quieras",
        ],
    },
    "asistente": {
        "titulo": "Lo que hace tu asistente de IA",
        "introduccion": (
            "Tu asistente atiende como parte de tu equipo: entiende lo que tu "
            "cliente necesita y lo ayuda a reservar sin que tengas que responder "
            "cada mensaje."
        ),
        "items": [
            {
                "titulo": "Entiende frases naturales",
                "texto": (
                    "Habla como tus clientes: entiende frases como “hora con "
                    "Andrés mañana en la tarde” y las convierte en una reserva real."
                ),
            },
            {
                "titulo": "Solo horas y profesionales reales",
                "texto": (
                    "Ofrece únicamente horas disponibles y profesionales que hacen "
                    "el servicio que pide tu cliente."
                ),
            },
            {
                "titulo": "Confirma antes de agendar",
                "texto": (
                    "Te muestra el resumen de la cita y pide confirmación antes de "
                    "reservar."
                ),
            },
            {
                "titulo": "Responde dudas de tus servicios",
                "texto": (
                    "Contesta preguntas sobre horarios, precios y profesionales de "
                    "tu negocio."
                ),
            },
            {
                "titulo": "Envía recordatorios",
                "texto": "Envía recordatorios de la cita para que tus clientes no la olviden.",
            },
            {
                "titulo": "Tú tienes el control",
                "texto": (
                    "Puedes pausar el bot cuando quieras y responder tú mismo desde "
                    "tu bandeja."
                ),
            },
        ],
    },
    "planes": {
        "titulo": "Planes por persona que atiende",
        "linea_beta": (
            "Durante la beta el acceso es sin costo. Estos serán los precios al "
            "lanzamiento."
        ),
        "subtitulo": (
            "Eliges el plan según cuántas personas atienden en tu negocio. Los "
            "precios son en pesos chilenos, por persona, al mes."
        ),
        "impuestos": "IVA incluido",
        "nota": "Cupos mensuales por persona. Precios IVA incluido.",
        "planes": [
            {
                "codigo": "basico",
                "nombre": "Básico",
                "precio_clp": 9900,
                "descripcion": (
                    "Para negocios que quieren ordenar su agenda y empezar a "
                    "atender con su asistente de IA."
                ),
                "cta_beta": "Solicitar acceso a la beta",
                "cta_checkout": "Ver Básico y comprar",
                "cupos": [
                    {"etiqueta": "Reservas IA", "cantidad": 100},
                    {"etiqueta": "Informes", "cantidad": 20},
                    {"etiqueta": "Campañas", "cantidad": 10},
                    {"etiqueta": "Presupuestos", "cantidad": 30},
                    {"etiqueta": "Imágenes", "cantidad": 5},
                ],
            },
            {
                "codigo": "premium",
                "nombre": "Premium",
                "precio_clp": 17900,
                "descripcion": (
                    "Para equipos que necesitan más volumen de reservas, informes, "
                    "campañas y presupuestos cada mes."
                ),
                "cta_beta": "Solicitar acceso a la beta",
                "cta_checkout": "Ver Premium y comprar",
                "cupos": [
                    {"etiqueta": "Reservas IA", "cantidad": 250},
                    {"etiqueta": "Informes", "cantidad": 60},
                    {"etiqueta": "Campañas", "cantidad": 30},
                    {"etiqueta": "Presupuestos", "cantidad": 100},
                    {"etiqueta": "Imágenes", "cantidad": 15},
                ],
            },
        ],
        "bolsas_titulo": "Bolsas extra que no vencen",
        "bolsas_nota": (
            "Si necesitas más, puedes sumar bolsas extra. No vencen: las usas "
            "cuando las necesites. Precios IVA incluido."
        ),
        "bolsas": [
            {
                "etiqueta": "Reservas IA",
                "opciones": [
                    {"cantidad": 100, "precio_clp": 7900},
                    {"cantidad": 500, "precio_clp": 29900},
                ],
            },
            {
                "etiqueta": "Informes",
                "opciones": [
                    {"cantidad": 10, "precio_clp": 1200},
                    {"cantidad": 30, "precio_clp": 3000},
                ],
            },
            {
                "etiqueta": "Campañas",
                "opciones": [
                    {"cantidad": 10, "precio_clp": 500},
                    {"cantidad": 30, "precio_clp": 1200},
                ],
            },
            {
                "etiqueta": "Presupuestos",
                "opciones": [
                    {"cantidad": 25, "precio_clp": 900},
                    {"cantidad": 100, "precio_clp": 3000},
                ],
            },
            {
                "etiqueta": "Imágenes",
                "opciones": [
                    {"cantidad": 10, "precio_clp": 1500},
                    {"cantidad": 30, "precio_clp": 3900},
                ],
            },
        ],
    },
    "whatsapp": {
        "titulo": "Conecta tu WhatsApp",
        "texto": (
            "Tu negocio conecta su propio número de WhatsApp en unos minutos "
            "desde Calenzia. Así tus clientes pueden agendar por WhatsApp con tu "
            "asistente, igual que por la web."
        ),
    },
    "privacidad": {
        "titulo": "Tus datos y los de tus clientes",
        "texto": (
            "El negocio es dueño de los datos de sus clientes. Calenzia los "
            "procesa por encargo y solo para operar la agenda y sus "
            "comunicaciones. Puedes revisar cómo cuidamos esa información en "
            "nuestros documentos legales."
        ),
        "enlaces": [
            {"texto": "Política de Privacidad", "href": "/privacidad"},
            {"texto": "Términos de Servicio", "href": "/terminos"},
        ],
    },
}


def sembrar() -> None:
    sesion: Session = SesionLocal()
    try:
        columnas_nuevas = _asegurar_columnas_producto(sesion)
        _asegurar_columnas_chatbot(sesion)
        _sembrar_usuario(sesion)
        _sembrar_ajustes(sesion)
        _sembrar_secciones(sesion)
        _retirar_seccion_planes(sesion)
        _sembrar_productos(sesion)
        if columnas_nuevas:
            _backfill_productos(sesion)
        _sembrar_chatbot(sesion)
        _asegurar_borradores_chatbot(sesion)
        _sembrar_checkout_modulos(sesion)
        _sembrar_checkout_rubros(sesion)
        _sembrar_checkout_necesidades(sesion)
        _migrar_metodos_pago(sesion)
        _asegurar_contenido_calenzia(sesion)
        sesion.commit()
    finally:
        sesion.close()


def _diferencias(actual: object, nuevo: object, ruta: str = "") -> list[str]:
    """Devuelve las rutas donde el contenido existente difiere del inicial."""
    if isinstance(actual, dict) and isinstance(nuevo, dict):
        rutas: list[str] = []
        for clave in sorted(set(actual) | set(nuevo)):
            sub = f"{ruta}.{clave}" if ruta else str(clave)
            if clave not in actual or clave not in nuevo:
                rutas.append(sub)
            else:
                rutas.extend(_diferencias(actual[clave], nuevo[clave], sub))
        return rutas
    if isinstance(actual, list) and isinstance(nuevo, list):
        if len(actual) != len(nuevo):
            return [ruta or "lista"]
        rutas = []
        for i, (a, b) in enumerate(zip(actual, nuevo)):
            rutas.extend(_diferencias(a, b, f"{ruta}[{i}]"))
        return rutas
    return [] if actual == nuevo else [ruta or "valor"]


def _asegurar_contenido_calenzia(sesion: Session) -> None:
    """Crea el borrador inicial de Calenzia solo si no existe.

    Si ya hay contenido guardado (borrador o publicado), NO se sobrescribe:
    se registran las diferencias en el log para revisarlas en el CMS.
    """
    existente = (
        sesion.query(ContenidoProducto)
        .filter(ContenidoProducto.producto_slug == "calenzia")
        .first()
    )
    if existente is None:
        sesion.add(
            ContenidoProducto(
                producto_slug="calenzia",
                estado="borrador",
                borrador=deepcopy(CONTENIDO_CALENZIA_INICIAL),
                publicado=None,
            )
        )
        return
    actual = existente.borrador or existente.publicado or {}
    diferencias = _diferencias(actual, CONTENIDO_CALENZIA_INICIAL)
    if diferencias:
        log.warning(
            "Contenido de Calenzia ya existía con valores distintos; se conserva "
            "el del CMS y no se sobrescribe. Diferencias: %s",
            ", ".join(diferencias[:20]),
        )


# Campos sueltos de transferencia del ajuste antiguo: se migran a un único
# método del catálogo y después se eliminan (solo si el catálogo está vacío).
CLAVES_TRANSFERENCIA_VIEJAS = (
    ("transferencia_banco", "Banco"),
    ("transferencia_titular", "Titular"),
    ("transferencia_rut", "RUT"),
    ("transferencia_tipo_cuenta", "Tipo de cuenta"),
    ("transferencia_numero_cuenta", "Número de cuenta"),
    ("transferencia_correo", "Correo para el comprobante"),
)


def _migrar_metodos_pago(sesion: Session) -> None:
    """Migra los 6 ajustes viejos de transferencia a un registro del catálogo.

    Idempotente: solo actúa si el catálogo está vacío. Crea el método
    únicamente si alguno de los campos viejos tenía contenido (no se inventa
    un método vacío que el landing le mostraría a clientes reales); las 6
    claves viejas se eliminan SIEMPRE — quedaron reemplazadas por el catálogo.
    """
    if sesion.query(MetodoPago).count() > 0:
        return
    existentes = {a.clave: a.valor for a in sesion.query(Ajuste).all()}
    lineas = [
        f"{etiqueta}: {valor}"
        for clave, etiqueta in CLAVES_TRANSFERENCIA_VIEJAS
        if (valor := (existentes.get(clave) or "").strip())
    ]
    if lineas:
        sesion.add(
            MetodoPago(
                tipo="transferencia",
                nombre="Transferencia bancaria",
                instrucciones_publicas="\n".join(lineas),
                activo=True,
                orden=0,
            )
        )
    for clave, _ in CLAVES_TRANSFERENCIA_VIEJAS:
        ajuste = sesion.query(Ajuste).filter(Ajuste.clave == clave).first()
        if ajuste is not None:
            sesion.delete(ajuste)


def _sembrar_usuario(sesion: Session) -> None:
    if sesion.query(Usuario).count() > 0:
        return
    sesion.add(
        Usuario(
            usuario=ajustes.admin_usuario,
            clave_hash=encriptar_clave(ajustes.admin_clave),
        )
    )


def _sembrar_ajustes(sesion: Session) -> None:
    existentes = {a.clave for a in sesion.query(Ajuste).all()}
    for clave, valor in AJUSTES_INICIALES.items():
        if clave not in existentes:
            sesion.add(Ajuste(clave=clave, valor=valor))


def _sembrar_secciones(sesion: Session) -> None:
    if sesion.query(Seccion).count() > 0:
        return
    for datos in SECCIONES_INICIALES:
        sesion.add(Seccion(**datos))


def _asegurar_columnas_producto(sesion: Session) -> bool:
    """Agrega las columnas nuevas de `productos` en SQLite (idempotente)."""
    columnas = {
        fila[1]
        for fila in sesion.execute(text("PRAGMA table_info(productos)")).fetchall()
    }
    agrego_planes = False
    if "muestra_planes" not in columnas:
        sesion.execute(
            text(
                "ALTER TABLE productos ADD COLUMN muestra_planes "
                "BOOLEAN NOT NULL DEFAULT 0"
            )
        )
        agrego_planes = True
    if "demo_url" not in columnas:
        sesion.execute(
            text("ALTER TABLE productos ADD COLUMN demo_url VARCHAR(500)")
        )
    return agrego_planes


def _backfill_productos(sesion: Session) -> None:
    """Solo al crear la columna: Calenzia muestra planes; la demo queda vacía."""
    calenzia = sesion.query(Producto).filter(Producto.slug == "calenzia").first()
    if calenzia is not None:
        calenzia.muestra_planes = True


def _retirar_seccion_planes(sesion: Session) -> None:
    """Borra la sección suelta de planes y compacta los órdenes."""
    planes = (
        sesion.query(Seccion)
        .filter(Seccion.slug == "planes", Seccion.tipo == "planes")
        .first()
    )
    if planes is None:
        return
    orden = planes.orden
    sesion.delete(planes)
    for seccion in (
        sesion.query(Seccion).filter(Seccion.orden > orden).all()
    ):
        seccion.orden -= 1


def _sembrar_productos(sesion: Session) -> None:
    if sesion.query(Producto).count() > 0:
        return
    for datos in PRODUCTOS_INICIALES:
        sesion.add(Producto(**datos))


def _asegurar_columnas_chatbot(sesion: Session) -> None:
    """Agrega las columnas de borrador del chatbot en SQLite (idempotente)."""
    columnas = {
        fila[1]
        for fila in sesion.execute(text("PRAGMA table_info(chatbot_respuestas)")).fetchall()
    }
    if not columnas:
        return
    if "borrador_respuesta" not in columnas:
        sesion.execute(
            text("ALTER TABLE chatbot_respuestas ADD COLUMN borrador_respuesta TEXT")
        )
    if "borrador_sugerencias" not in columnas:
        sesion.execute(
            text("ALTER TABLE chatbot_respuestas ADD COLUMN borrador_sugerencias JSON")
        )


def _sembrar_chatbot(sesion: Session) -> None:
    if sesion.query(RespuestaChatbot).count() > 0:
        return
    for orden, datos in enumerate(RESPUESTAS_CHATBOT_INICIALES):
        borrador = BORRADORES_CHATBOT.get(orden, {})
        sesion.add(
            RespuestaChatbot(
                **{
                    **datos,
                    "orden": orden,
                    "borrador_respuesta": borrador.get("respuesta"),
                    "borrador_sugerencias": borrador.get("sugerencias"),
                }
            )
        )


def _asegurar_borradores_chatbot(sesion: Session) -> None:
    """Carga los borradores propuestos en reglas #2, #3 y #4 si no tienen uno.

    Nunca pisa la respuesta publicada ni un borrador ya guardado en el CMS.
    """
    for orden, borrador in BORRADORES_CHATBOT.items():
        regla = (
            sesion.query(RespuestaChatbot)
            .filter(RespuestaChatbot.orden == orden)
            .first()
        )
        if regla is None or regla.borrador_respuesta:
            continue
        regla.borrador_respuesta = borrador["respuesta"]
        regla.borrador_sugerencias = borrador["sugerencias"]


def _sembrar_checkout_modulos(sesion: Session) -> None:
    if sesion.query(ModuloCheckout).count() > 0:
        return
    for orden, (codigo, nombre, descripcion, precio, limite) in enumerate(
        MODULOS_CHECKOUT_INICIALES
    ):
        sesion.add(
            ModuloCheckout(
                codigo=codigo,
                nombre=nombre,
                descripcion=descripcion,
                precio_mensual_clp=precio,
                limite_estandar=limite,
                orden=orden,
            )
        )


def _sembrar_checkout_rubros(sesion: Session) -> None:
    if sesion.query(RubroCheckout).count() > 0:
        return
    for orden, (codigo, nombre) in enumerate(RUBROS_CHECKOUT_INICIALES):
        sesion.add(RubroCheckout(codigo=codigo, nombre=nombre, orden=orden))


def _sembrar_checkout_necesidades(sesion: Session) -> None:
    if sesion.query(NecesidadCheckout).count() > 0:
        return
    for orden, (codigo, etiqueta, ayuda, modulos) in enumerate(
        NECESIDADES_CHECKOUT_INICIALES
    ):
        sesion.add(
            NecesidadCheckout(
                codigo=codigo,
                etiqueta=etiqueta,
                ayuda=ayuda,
                modulos=modulos,
                orden=orden,
            )
        )
