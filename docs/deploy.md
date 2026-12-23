# Despliegue de anayadev-web en el droplet (Docker Compose)

Guía para desplegar la rama del sitio (por ejemplo `feat/sitio-beta-calenzia`)
en el droplet `anayadev-web` (`/opt/anayadev-web`). **Producción corre con
Docker Compose**, no con systemd: los servicios `api` y `caddy` viven en
`docker-compose.prod.yml`, y el `Caddyfile` del repo es el que se monta dentro
del contenedor. No guardes secretos en este archivo ni en el repositorio.

## Arquitectura de producción

- **`api`**: imagen construida con `./api/Dockerfile` (Python 3.12 + `uv.lock`),
  escucha en `api:8100` dentro de la red del compose. Monta:
  - `./api/data` → `/app/data` (SQLite `anayadev.db`);
  - `./api/uploads` → `/app/uploads` (imágenes subidas).
- **`caddy`**: imagen `caddy:2-alpine`, publica `80` y `443`, monta:
  - `./Caddyfile` → `/etc/caddy/Caddyfile` (solo lectura);
  - `./web/dist` → `/srv/web` (solo lectura; `root * /srv/web`).
  - Proxya `/api`, `/media` y `/salud` a `api:8100`, `/monitor*` a
    `kalshi-monitor:8000` con `basic_auth`, y redirige `www.anayadev.cl` con
    301 a `anayadev.cl`.
- El `Caddyfile` usa `{$MONITOR_BASIC_AUTH_HASH}` para no versionar el hash de
  `basic_auth`. El usuario es `monitor` salvo que definas
  `MONITOR_BASIC_AUTH_USER`.

## 0. Antes de tocar nada

Entra al droplet y confirma el directorio, el remoto, el commit actual y el
estado de los contenedores (anota el SHA para volver atrás):

```bash
cd /opt/anayadev-web
git remote -v
git status --short
git rev-parse HEAD
docker compose -f docker-compose.prod.yml ps
```

`origin` debe apuntar a `anayadev-cl/anayadev-web.git` (no a `calenzia`).
Anota el SHA que devuelve `git rev-parse HEAD`.

Respalda el Caddyfile actual (si todavía no es el versionado) y la base SQLite
en un paso separado, con la API detenida (ver § 6):

```bash
cp /opt/anayadev-web/Caddyfile "/opt/anayadev-web/Caddyfile.bak-$(date +%F-%H%M)"
```

## 1. Reemplaza el PAT de GitHub por uno fine-grained de solo lectura

El clon inicial se hizo con un PAT clásico. Revócalo y reemplázalo antes o
después del pull, pero no dejes el PAT viejo activo en el droplet:

1. En GitHub, entra a **Settings → Developer settings → Personal access
   tokens → Tokens (classic)** y revoca el PAT que se usó para clonar
   `anayadev-web`.
2. Crea un PAT fine-grained en **Tokens (beta) → Generate new token**:
   - **Resource owner:** `anayadev-cl`.
   - **Repository access:** *Only select repositories* → `anayadev-web`.
   - **Repository permissions:** `Contents: Read-only` (el resto en *No
     access*; `Metadata` queda en lectura automáticamente).
   - Ponle una expiración y un nombre claro (ej. `droplet-anayadev-web`).
3. En el droplet, quita cualquier token incrustado en la URL del remoto y
   deja el remoto limpio:

```bash
cd /opt/anayadev-web
git remote set-url origin https://github.com/anayadev-cl/anayadev-web.git
git remote -v
```

`git remote -v` no debe mostrar `ghp_`, `github_pat_` ni `x-access-token` en
la URL.

4. Configura la credencial para que el próximo `git fetch` pida el PAT nuevo
   (sin dejarlo en la URL del remoto):

```bash
cd /opt/anayadev-web
git config --local credential.helper store
chmod 600 ~/.git-credentials 2>/dev/null || true
git fetch origin
```

Cuando pida usuario escribe `x-access-token` y cuando pida contraseña pega el
PAT fine-grained nuevo. El archivo `~/.git-credentials` queda con permisos
`600`; si prefieres, usa un credential helper del sistema.

## 2. Pull de la rama

```bash
cd /opt/anayadev-web
git fetch origin
git checkout feat/sitio-beta-calenzia
git pull --ff-only origin feat/sitio-beta-calenzia
```

Si `git checkout` falla porque hay cambios locales sin confirmar, revísalos
antes de continuar: no uses `reset --hard` sobre trabajo que no respaldaste.
Los archivos `docker-compose.prod.yml`, `Caddyfile` y `api/Dockerfile` ya
están versionados en el repo.

## 3. Dependencias, front y variables de entorno

El front se compila en el host porque `caddy` sirve `./web/dist` como volumen
estático; la API se construye como imagen Docker con `uv.lock` congelado.

```bash
cd /opt/anayadev-web/web
npm ci
npm run build
```

El build deja el front en `/opt/anayadev-web/web/dist` y debe terminar en
verde (`tsc` + `vite build`).

### `api/.env` (solo nombres)

Agrega o revisa estas variables en `/opt/anayadev-web/api/.env` (no las subas
a git; permisos `600`):

- `ANAYADEV_RESEND_API_KEY` — API key de Resend (empieza con `re_`; no la
  escribas en este documento). El dominio `anayadev.cl` ya está verificado y
  el remitente es `contacto@anayadev.cl`.
- `ANAYADEV_EMAIL_DESTINO` — opcional; por defecto
  `contacto@anayadev.cl`.
- `ANAYADEV_CORS_ORIGENES` — orígenes permitidos; en producción debe incluir
  `https://anayadev.cl`.
- `ANAYADEV_SECRETO_JWT` — secreto de firma de tokens del panel admin (cambia
  el valor por defecto en producción).
- `ANAYADEV_ADMIN_USUARIO` / `ANAYADEV_ADMIN_CLAVE` — solo se usan en el
  primer arranque de una BD vacía; cambiarlos después no rota la clave
  guardada.
- `ANAYADEV_SMTP_*` — opcionales; si no hay `ANAYADEV_RESEND_API_KEY` se
  intenta SMTP y, si tampoco hay, el correo se registra en el log (el
  formulario igual queda guardado en el CMS).
- `ANAYADEV_CALENZIA_*` — opcionales; por defecto apuntan a la API pública de
  Calenzia.

### `.env` de la raíz (solo para Compose/Caddy)

`docker-compose.prod.yml` pasa a Caddy el hash de `basic_auth` desde una
variable de entorno. Crea o actualiza `/opt/anayadev-web/.env` (**no** lo
commitees; `chmod 600`):

- `MONITOR_BASIC_AUTH_HASH` — hash bcrypt de la contraseña de `/monitor*`.
  Si ya existe en el Caddyfile del servidor, cópialo desde allí; si no,
  genéralo una vez sin guardar la contraseña en el repo:
  ```bash
  docker run --rm caddy:2-alpine caddy hash-password
  ```
  Los hashes bcrypt contienen `$`: en el `.env` déjalo entre comillas simples
  (`MONITOR_BASIC_AUTH_HASH='$2a$14$...'`) para que Compose no lo interprete
  como variable.
- `MONITOR_BASIC_AUTH_USER` — opcional; por defecto `monitor`. Usa aquí el
  usuario que espera el monitor si es distinto.

Compose lee ese `.env` automáticamente al ejecutarse desde
`/opt/anayadev-web`. Verifica la configuración sin levantar nada:

```bash
cd /opt/anayadev-web
docker compose -f docker-compose.prod.yml config >/dev/null && echo "compose OK"
```

## 4. Caddyfile alineado con producción

El `Caddyfile` del repo sirve:

- `anayadev.cl` con SPA en `/srv/web`, `reverse_proxy api:8100` para
  `/api/*`, `/media/*` y `/salud`;
- `handle_path /monitor*` con `basic_auth` y `reverse_proxy
  kalshi-monitor:8000`;
- `www.anayadev.cl` con `redir https://anayadev.cl{uri} permanent` (301).

El contenedor de Caddy debe resolver `kalshi-monitor:8000` en la red de
Docker. Si el monitor no está conectado a la red del compose, conéctalo sin
reiniciar el stack:

```bash
docker network ls
# Localiza la red del proyecto (normalmente anayadev-web_default) y conecta
# el contenedor kalshi-monitor si hace falta:
# docker network connect <red> kalshi-monitor
```

No hace falta editar `/etc/caddy/Caddyfile`: el compose monta el `Caddyfile`
del repo. Para validar cambios de configuración se usa el propio contenedor
(ver § 6).

## 5. Flujo de deploy con Docker

El orden recomendado es: detener la API, copiar la BD, reconstruir el front y
la imagen de la API, levantar los servicios y recrear Caddy si cambió su
configuración o variables.

```bash
cd /opt/anayadev-web

# 1) Detener la API y copiar la base SQLite (copia consistente)
docker compose -f docker-compose.prod.yml stop api
mkdir -p api/data
cp api/data/anayadev.db "api/data/anayadev.db.bak-$(date +%F-%H%M)"

# 2) Construir el front y la imagen de la API
cd web
npm ci
npm run build
cd ..
docker compose -f docker-compose.prod.yml build api

# 3) Levantar los servicios
docker compose -f docker-compose.prod.yml up -d

# 4) Recrear Caddy para que tome Caddyfile/.env (los certificados viven en el volumen caddy_data)
docker compose -f docker-compose.prod.yml up -d --force-recreate caddy

# 5) Ver estado
docker compose -f docker-compose.prod.yml ps
```

Notas:

- El front es estático: al reconstruir `web/dist`, Caddy lo sirve sin
  reiniciar el contenedor (el volumen está montado).
- Si solo cambiaron textos/contenido del CMS o el front, aún así conviene
  correr el flujo completo para mantener `api` y `caddy` alineados con el
  `docker-compose.prod.yml` versionado.
- Los datos de SQLite y los uploads viven en `api/data` y `api/uploads` del
  host, por lo que recrear contenedores no los borra.
- La API crea/actualiza tablas y seed de forma aditiva al arrancar
  (`Base.metadata.create_all` + `seed.sembrar`).

## 6. Verificación

```bash
cd /opt/anayadev-web
docker compose -f docker-compose.prod.yml ps
docker compose -f docker-compose.prod.yml logs api --tail=100
docker compose -f docker-compose.prod.yml logs caddy --tail=100
```

1. **Salud del API y redirección 301:**

```bash
curl -fsS https://anayadev.cl/salud
curl -sI https://www.anayadev.cl/ | head -n 5
```

La segunda debe responder `HTTP/2 301` (o `HTTP/1.1 301 Moved Permanently`)
con `location: https://anayadev.cl/`. Prueba también
`curl -sI http://www.anayadev.cl/` si el DNS/HTTP llega al droplet.

2. **Monitor protegido:** `/monitor/` sin credenciales debe responder `401`,
   y con las credenciales configuradas debe llegar a `kalshi-monitor:8000`.

3. **Modo beta activo y borrador de Calenzia sin publicar:**

```bash
curl -fsS https://anayadev.cl/api/v1/publico/contenido \
  | python3 -c "import json,sys; d=json.load(sys.stdin); print(d['ajustes'].get('calenzia_modo_venta')); print([(p['slug'], bool(p.get('contenido'))) for p in d['productos']])"
```

Debe imprimir `beta` y para `calenzia` debe aparecer `False` mientras el
contenido siga como borrador. Los secretos (`webhook_onboarding_secreto`) no
deben aparecer en la respuesta pública.

4. **CMS:** entra a `https://anayadev.cl/admin`, revisa
   **Contenido Calenzia → Borrador**, edita si hace falta y recién entonces
   pulsa **Publicar cambios**. En **Chatbot**, las reglas #2, #3 y #4 traen
   un **borrador propuesto** que puedes revisar y publicar con **Publicar
   borrador**. En **Ajustes → Venta de Calenzia** revisa que **Modo de venta
   de Calenzia** esté en `beta`; en modo beta los botones de compra llevan a
   `/solicitar-acceso` y `/comprar` redirige al mismo formulario. El párrafo
   propuesto para que `/privacidad` mencione el formulario beta está en
   `docs/textos-propuestos.md`.

5. **Formulario beta:** abre `https://anayadev.cl/solicitar-acceso`, envía una
   solicitud de prueba y confirma que:
   - aparece en `/admin` → **Solicitudes beta**, y
   - llega el correo a `contacto@anayadev.cl`.

   Si no llega el correo, revisa los logs del contenedor:

```bash
docker compose -f docker-compose.prod.yml logs api --tail=100
```

Debe aparecer `Correo enviado por Resend (200)` o el error correspondiente;
la solicitud debe seguir guardada en el CMS aunque Resend falle.

## 7. Configuración del checkout (para cuando se active; NO activarlo ahora)

El modo beta queda activo por defecto; no cambies **Modo de venta de
Calenzia** a `checkout` hasta que Calenzia esté lista para recibir compras.
Cuando lo actives, revisa en `/admin` → **Ajustes** que estos valores calcen
(se guardan en el CMS y sobreescriben los del `.env` si no están vacíos):

| Ajuste | Valor esperado |
|---|---|
| `calenzia_api_url` | Base de la API pública de Calenzia, sin barra final (ej. `https://api.agenda.anayadev.cl`). Se usa para catálogos, rubros, simulación de planes y para derivar el webhook si `webhook_onboarding_url` está vacío. |
| `webhook_onboarding_url` | `https://api.agenda.anayadev.cl/api/v1/publico/onboarding/comprar` (URL completa, sin barra final). Si queda vacío, el API la arma como `calenzia_api_url + /api/v1/publico/onboarding/comprar`. |
| `webhook_onboarding_secreto` | El mismo secreto configurado en Calenzia para el onboarding (`ONBOARDING_WEBHOOK_SECRET`). Se envía en el header `X-Webhook-Secret`. |

Contrato que usa el API (`api/app/webhook.py`):

- `POST {webhook_onboarding_url}` con `Content-Type: application/json` y
  header `X-Webhook-Secret: {secreto}`.
- Body con `negocio` (`slug`, `nombre`, `tipo_entidad`, `rubro_codigo`,
  `pais`, `idioma`, `timezone`), `contacto` (`correo`, `nombre`, `telefono`,
  `identificador_fiscal`, `tipo_identificador`), `edicion` (`comunicacion` o
  `con_ia`), `nro_trabajadores`, `plan_codigo`, `periodicidad_codigo`,
  `addons`, `modulos` y `respuestas`.
- La respuesta de Calenzia (`token`, `solicitud_id`, `estado`, `sugerencias`,
  etc.) se guarda en `compra.datos.calenzia`.

Antes de activar el checkout, haz una compra de prueba en modo `checkout`,
confirma que la solicitud aparece en Calenzia y que el enlace
`/mi-solicitud/{token}` funciona. Luego decide si quieres mantener
`calenzia_modo_venta=beta` o cambiarlo a `checkout`.

## 8. Cómo volver atrás

1. Recupera el SHA anterior que anotaste en el paso 0:

```bash
cd /opt/anayadev-web
git checkout <SHA_ANTERIOR>
```

2. Reconstruye el front y la imagen, detén la API y restaura la base SQLite:

```bash
cd /opt/anayadev-web/web && npm ci && npm run build
cd /opt/anayadev-web
docker compose -f docker-compose.prod.yml stop api
cp api/data/anayadev.db.bak-<FECHA> api/data/anayadev.db
docker compose -f docker-compose.prod.yml build api
docker compose -f docker-compose.prod.yml up -d
docker compose -f docker-compose.prod.yml up -d --force-recreate caddy
```

3. Si tocaste el Caddyfile o el `.env` de Compose, restaura el respaldo o el
   valor anterior y recrea Caddy:

```bash
cd /opt/anayadev-web
# Restaura Caddyfile.bak-<FECHA> o haz git checkout del Caddyfile versionado
docker compose -f docker-compose.prod.yml up -d --force-recreate caddy
```

4. Este cambio solo agrega tablas/ajustes nuevos de forma aditiva (no borra
   datos existentes). Si necesitaras revertir datos del CMS con la API
   detenida, restaura la copia de SQLite del paso 5 y levanta de nuevo:

```bash
cd /opt/anayadev-web
docker compose -f docker-compose.prod.yml stop api
cp api/data/anayadev.db.bak-<FECHA> api/data/anayadev.db
docker compose -f docker-compose.prod.yml up -d api
curl -fsS https://anayadev.cl/salud
```

   La variable `ANAYADEV_RESEND_API_KEY` puede quedarse en el `.env`; el
   código anterior la ignora. `MONITOR_BASIC_AUTH_HASH` también puede quedarse
   mientras el Caddyfile desplegado la siga usando.
