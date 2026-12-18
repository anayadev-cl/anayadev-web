# anayadev-web

Sitio principal de **anayadev** — *Inteligencia que conecta* — con CMS propio.

Monorepo: `api/` (FastAPI) + `web/` (React + Vite + Tailwind). La landing es 100%
responsiva y todo su contenido (secciones, productos, ajustes e imágenes) se
administra desde el panel **`/admin`** sin tocar código.

## Requisitos (WSL)

- [`uv`](https://docs.astral.sh/uv/) (Python 3.12+)
- Node 22 + npm

## Arranque rápido

```bash
# 1) backend (puerto 8100)
cd api
cp .env.example .env     # opcional: define tu usuario/clave admin
uv sync
uv run uvicorn app.main:app --reload --port 8100

# 2) frontend (puerto 5173, en otra terminal)
cd web
npm install
npm run dev
```

Abre http://localhost:5173 — la página carga el contenido desde la API (el
proxy de Vite reenvía `/api` y `/media` al 8100).

## Panel de contenido (CMS)

- URL: http://localhost:5173/admin
- Usuario por defecto: `admin`
- Clave por defecto: `anayadev2026` (cámbiala en `api/.env` con
  `ANAYADEV_ADMIN_CLAVE` **antes del primer arranque**; la clave queda guardada
  en la base de datos, cambiarla después no la rota)

Desde el panel puedes:

- **Secciones**: crear/editar/ocultar/reordenar los bloques de la página
  (hero, circuito, productos, proceso, contacto y texto libre), con títulos,
  subtítulos, imágenes, botones e ítems.
- **Productos**: administrar la familia ZIA (nombre, eslogan, descripción,
  estado —producción/desarrollo/próximamente—, características, imagen y
  enlace). El sufijo `-zia` se pinta automáticamente con el degradado de
  marca en cualquier producto nuevo.
- **Contenido Calenzia**: textos, ítems del asistente, planes por persona,
  bolsas extra, WhatsApp y privacidad de la página `/calenzia`. Se edita como
  borrador y se publica recién cuando se pulsa **Publicar cambios**.
- **Mensajes**: todo lo que llega por el formulario de contacto, con
  contador de no leídos, marcar leído/eliminar y responder por correo.
- **Solicitudes beta**: solicitudes del formulario «Solicitar acceso a la
  beta» (modo beta de Calenzia), con contador de no leídas, marcar leída y
  eliminar.
- **Compras**: solicitudes del checkout de Calenzia, reenvío manual al
  webhook de onboarding, y catálogos del checkout (módulos con precio y
  límite, rubros) totalmente editables.
- **Pagos**: catálogo de métodos de pago que ve el cliente en su solicitud
  aprobada (tipo, nombre, orden, activo, instrucciones públicas y datos
  privados que nunca se publican).
- **Chatbot**: reglas de palabras clave → respuesta y botones de sugerencia
  del asistente virtual.
- **Ajustes**: correo de contacto, WhatsApp, redes, respuesta de respaldo
  del chatbot, modo de venta de Calenzia (`beta` o `checkout`) y webhook de
  onboarding (URL + secreto).
- **Medios**: subir imágenes y copiar su URL para usarlas en secciones y
  productos.

## Chatbot

El asistente flotante responde por reglas editables desde el panel
(palabras clave → respuesta + sugerencias) y cae a la respuesta de respaldo
cuando no entiende. Diseñado para reemplazar el motor por IA generativa más
adelante sin tocar la interfaz.

## Modo de venta de Calenzia (beta / checkout)

En `/admin` → **Ajustes** → **Modo de venta de Calenzia** se elige cómo se
venden los planes:

- **`beta`** (por defecto): los botones de compra de `/calenzia` llevan a
  `/solicitar-acceso`, el formulario «Solicitar acceso a la beta» (nombre,
  negocio, rubro, comuna, correo, teléfono, cuántas personas atienden y si
  usa WhatsApp). Cada solicitud se guarda en el CMS (**Solicitudes beta**) y
  se notifica por correo a `contacto@anayadev.cl`; `/comprar` redirige al
  mismo formulario. Tiene rate limit por IP y honeypot contra spam.
- **`checkout`**: se mantiene el flujo actual de compra descrito abajo.

## Comprar Calenzia (checkout)

`/comprar` es el ciclo completo: datos del negocio (slug, rubro, entidad) →
administrador → selección de módulos → envío de la solicitud. **Todavía no
hay pago en línea**: el cliente no paga nada al enviar; el pedido queda
registrado en Compras y se envía al webhook de Calenzia
(`POST /api/v1/publico/onboarding/comprar` con header `X-Webhook-Secret`,
contrato 8.58 del schema `OnboardingCompraRequest` de agenda-api:
`negocio`, `contacto`, `edicion`, `nro_trabajadores`, `modulos` como códigos
y `respuestas`). Calenzia crea la **solicitud** en estado `solicitada` y
responde con `solicitud_id`, `token` (credencial del landing
`/mi-solicitud/{token}`) y `sugerencias`, que quedan guardados en la compra;
el superadmin de Calenzia la revisa, aprueba y registra el pago (S29).
Países, precios, rubros y módulos del checkout se toman EN VIVO de la API
pública de Calenzia (settings `ANAYADEV_CALENZIA_*`, sobrescribibles desde
Ajustes). La URL y el secreto del webhook se configuran en Ajustes (la URL
se deriva de la API de Calenzia si queda vacía); sin ellos, la solicitud
queda marcada para activación manual y el equipo la revisa. Cuando integres
la pasarela real (Webpay), el botón de envío ya cierra en este flujo.

La configuración completa del checkout y los pasos de despliegue están en
[`docs/deploy.md`](docs/deploy.md).

## Seguimiento de la solicitud (landing)

`/mi-solicitud/{token}` es la vista pública de solo lectura de la solicitud
(la misma pantalla a la que apunta el enlace «ver mi solicitud» al terminar
el checkout). Consume el endpoint público de Calenzia
`GET /api/v1/publico/onboarding/solicitud/{token}` (proxied por este API, sin
auth: la credencial es el propio token). Según el estado muestra: revisión
(sin montos, con la glosa como código de solicitud y las sugerencias del
motor de reglas), plan aprobado/activo (total de la primera factura, métodos
de pago activos y la glosa destacada con botón copiar) o rechazada/expirada
(mensaje sobrio). Los métodos de pago se administran en el panel **Pagos**
(`GET /publico/pagos` expone solo tipo, nombre e instrucciones públicas).

## Formulario de contacto y correo (Resend)

El formulario de la sección "Conversemos" guarda cada mensaje en la base de
datos (visibles en el panel admin) y lo reenvía por correo a
`contacto@anayadev.cl`; el formulario de la beta hace lo mismo con las
solicitudes. El envío usa la API HTTP de Resend con la clave de
`ANAYADEV_RESEND_API_KEY` y remitente `contacto@anayadev.cl` (dominio
`anayadev.cl` verificado). Si el envío falla, el mensaje o la solicitud igual
queda guardado en el CMS; en desarrollo, sin clave ni SMTP, el correo se
registra en el log del API. `ANAYADEV_SMTP_*` queda como fallback opcional.

## API

- `GET /api/v1/publico/contenido` — secciones, productos (con su contenido
  publicado si existe), ajustes visibles y modo de venta de Calenzia.
- `POST /api/v1/publico/contacto` — recibe mensajes del formulario.
- `POST /api/v1/publico/beta` — recibe solicitudes de acceso a la beta.
- `POST /api/v1/publico/chatbot` — responde según las reglas del panel.
- `GET /api/v1/publico/checkout` — catálogo público del checkout (módulos y rubros).
- `GET /api/v1/publico/pagos` — métodos de pago activos (solo campos públicos).
- `GET /api/v1/publico/onboarding/solicitud/{token}` — proxy de la solicitud del cliente (landing).
- `POST /api/v1/publico/compras` y `POST /api/v1/publico/compras/{id}/pagar` — ciclo de compra.
- `POST /api/v1/admin/login` — obtiene el token JWT del panel.
- CRUD bajo `/api/v1/admin/*` (secciones, productos, mensajes, compras,
  chatbot, checkout/modulos, checkout/rubros, ajustes, medios).
- `GET /salud` — health check.
- Documentación interactiva: http://localhost:8100/docs

## Estructura

```
anayadev-web/
├── api/
│   ├── app/
│   │   ├── main.py        # app FastAPI, CORS, estáticos /media
│   │   ├── bd.py          # SQLAlchemy (SQLite local)
│   │   ├── modelos.py     # Seccion, Producto, Ajuste, Usuario
│   │   ├── esquemas.py    # schemas Pydantic
│   │   ├── seguridad.py   # hash de clave + JWT
│   │   ├── seed.py        # contenido inicial del sitio
│   │   └── rutas/         # publico.py y admin.py
│   ├── uploads/           # imágenes subidas desde el CMS
│   └── data/              # base SQLite (generada, gitignored)
└── web/
    ├── public/            # logos de anayadev
    └── src/
        ├── componentes/   # landing pública (secciones por tipo)
        ├── paginas/       # Publica.tsx y admin/ (panel CMS)
        └── lib/           # cliente API y tipos
```

## Producción

- El frontend se compila con `npm run build` (salida en `web/dist/`).
- En producción sirve `dist/` detrás de Caddy/Nginx en el mismo dominio que la
  API, o define `VITE_API_URL` apuntando al backend y ajusta
  `ANAYADEV_CORS_ORIGENES`.
- El `Caddyfile` del repo sirve `web/dist`, proxya `/api`, `/media` y
  `/salud` al API local y redirige con 301 `www.anayadev.cl` → `anayadev.cl`.
- La base de datos es SQLite en `api/data/anayadev.db`; para producción con
  más tráfico migra a PostgreSQL cambiando `ANAYADEV_BASE_DATOS_URL`.
- Pasos de despliegue, variables y rollback en [`docs/deploy.md`](docs/deploy.md).
