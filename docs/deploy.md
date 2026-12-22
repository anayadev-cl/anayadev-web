# Despliegue de anayadev-web en el droplet

Guía para desplegar la rama `feat/sitio-beta-calenzia` en el droplet
`anayadev-web` (`/opt/anayadev-web`). No guardes secretos en este archivo ni
en el repositorio.

## 0. Antes de tocar nada

Entra al droplet y confirma el directorio, el remoto y el commit actual (lo
vas a necesitar para volver atrás):

```bash
cd /opt/anayadev-web
git remote -v
git status --short
git rev-parse HEAD
```

`origin` debe apuntar a `anayadev-cl/anayadev-web.git` (no a `calenzia`).
Anota el SHA que devuelve `git rev-parse HEAD`.

Respalda la base SQLite y el Caddyfile actuales:

```bash
cp api/data/anayadev.db "api/data/anayadev.db.bak-$(date +%F-%H%M)"
sudo cp /etc/caddy/Caddyfile "/etc/caddy/Caddyfile.bak-$(date +%F-%H%M)"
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

`git remote -v` no debe mostrar `ghp_`, `github_pat_` ni
`x-access-token` en la URL.

4. Configura la credencial para que el próximo `git fetch` pida el PAT nuevo
   (sin dejarlo en la URL del remoto):

```bash
git config --local credential.helper store
chmod 600 ~/.git-credentials 2>/dev/null || true
git fetch origin
```

Cuando pida usuario escribe `x-access-token` y cuando pida contraseña pega el
PAT fine-grained nuevo. El archivo `~/.git-credentials` queda con permisos
`600`; si prefieres, usa un credential helper del sistema en lugar de
`store`.

## 2. Pull de la rama

```bash
cd /opt/anayadev-web
git checkout feat/sitio-beta-calenzia
git pull --ff-only origin feat/sitio-beta-calenzia
```

Si `git checkout` falla porque hay cambios locales sin confirmar, revísalos
antes de continuar: no uses `reset --hard` sobre trabajo que no respaldaste.

## 3. Dependencias del API y build del front

```bash
cd /opt/anayadev-web/api
uv sync --frozen
```

```bash
cd /opt/anayadev-web/web
npm ci
npm run build
```

El build deja el front en `/opt/anayadev-web/web/dist`, que es lo que sirve
Caddy. Debe terminar en verde (`tsc` + `vite build`).

## 4. Variables nuevas en `.env` (solo nombres)

Agrega esta variable a `/opt/anayadev-web/api/.env` (el valor es tu API key
de Resend; no lo escribas en este documento ni en git):

- `ANAYADEV_RESEND_API_KEY`

La clave de Resend empieza con `re_` y el dominio `anayadev.cl` ya está
verificado en Resend; el remitente de los correos es
`contacto@anayadev.cl`. El formulario de contacto y el de la beta notifican a
`contacto@anayadev.cl`. Si el envío falla, el mensaje o la solicitud igual
queda guardado en el CMS.

`ANAYADEV_EMAIL_DESTINO` ya existía y ahora su valor por defecto es
`contacto@anayadev.cl`; si tu `.env` no lo define, no hace falta agregarlo.
Las variables SMTP (`ANAYADEV_SMTP_*`) siguen siendo opcionales.

Si el servicio del API se reinicia con systemd, recuerda que el archivo
`.env` queda fuera de git (`.gitignore`); no lo subas al repositorio.

## 5. Actualiza el Caddyfile (redirección 301 de www)

El repo trae un `Caddyfile` con el bloque nuevo:

```caddyfile
www.anayadev.cl {
	redir https://anayadev.cl{uri} permanent
}
```

Si el `/etc/caddy/Caddyfile` del droplet ya sirve `anayadev.cl`, **agrega
solo ese bloque** al archivo existente (no reemplaces otros dominios del
droplet). Si quieres usar el del repo, compáralo antes con el actual y copia
solo lo que corresponda; la ruta del front en el repo es
`/opt/anayadev-web/web/dist` y el API local `127.0.0.1:8100`.

Valida y recarga Caddy:

```bash
sudo caddy validate --config /etc/caddy/Caddyfile
sudo systemctl reload caddy
```

## 6. Reinicia el API

```bash
sudo systemctl restart anayadev-api
```

Si en tu droplet el servicio tiene otro nombre, búscalo con
`systemctl list-units --type=service | grep -i anayadev` y usa ese nombre.
Verifica que quedó activo:

```bash
sudo systemctl status anayadev-api --no-pager
```

El front es estático: con `npm run build` ya queda actualizado en `dist/`.

## 7. Verificación

1. **Salud del API y redirección 301:**

```bash
curl -fsS https://anayadev.cl/salud
curl -sI https://www.anayadev.cl/ | head -n 5
```

La segunda debe responder `HTTP/2 301` (o `HTTP/1.1 301 Moved Permanently`)
con `location: https://anayadev.cl/`. Prueba también
`curl -sI http://www.anayadev.cl/` si el DNS/HTTP llega al droplet.

2. **Modo beta activo y borrador de Calenzia sin publicar:**

```bash
curl -fsS https://anayadev.cl/api/v1/publico/contenido \
  | python3 -c "import json,sys; d=json.load(sys.stdin); print(d['ajustes'].get('calenzia_modo_venta')); print([(p['slug'], bool(p.get('contenido'))) for p in d['productos']])"
```

Debe imprimir `beta` y para `calenzia` debe aparecer `False` mientras el
contenido siga como borrador. Los secretos (`webhook_onboarding_secreto`) no
deben aparecer en la respuesta pública.

3. **CMS:** entra a `https://anayadev.cl/admin`, revisa
   **Contenido Calenzia → Borrador**, edita si hace falta y recién entonces
   pulsa **Publicar cambios**. El borrador incluye la portada (sello “Beta por
   invitación”, descripción y viñetas), planes con la línea de beta e
   `IVA incluido`, bolsas extra, WhatsApp y privacidad. En **Chatbot**, las reglas #2, #3 y #4
   traen un **borrador propuesto** que puedes revisar y publicar con
   **Publicar borrador** (no cambia el chat público hasta publicarlo). En
   **Ajustes → Venta de Calenzia** revisa que **Modo de venta de Calenzia**
   esté en `beta`; en modo beta los botones de compra llevan a
   `/solicitar-acceso` y `/comprar` redirige al mismo formulario. Cuando
   publiques, la página `/calenzia` muestra el contenido y los enlaces a
   `/privacidad` y `/terminos`. El párrafo propuesto para que `/privacidad`
   mencione el formulario beta está en `docs/textos-propuestos.md`.

4. **Formulario beta:** abre `https://anayadev.cl/solicitar-acceso`, envía una
   solicitud de prueba y confirma que:
   - aparece en `/admin` → **Solicitudes beta**, y
   - llega el correo a `contacto@anayadev.cl`.

   Si no llega el correo, revisa los logs:

```bash
journalctl -u anayadev-api -n 100 --no-pager
```

Debe aparecer `Correo enviado por Resend (200)` o el error correspondiente;
la solicitud debe seguir guardada en el CMS aunque Resend falle.

## 8. Configuración del checkout (para cuando se active; NO activarlo ahora)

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

## 9. Cómo volver atrás

1. Recupera el SHA anterior que anotaste en el paso 0:

```bash
cd /opt/anayadev-web
git checkout <SHA_ANTERIOR>
```

2. Reinstala dependencias si cambiaron y reconstruye el front:

```bash
cd /opt/anayadev-web/api && uv sync --frozen
cd /opt/anayadev-web/web && npm ci && npm run build
sudo systemctl restart anayadev-api
```

3. Si tocaste el Caddyfile, restaura el respaldo y recarga:

```bash
sudo cp /etc/caddy/Caddyfile.bak-<FECHA> /etc/caddy/Caddyfile
sudo caddy validate --config /etc/caddy/Caddyfile
sudo systemctl reload caddy
```

4. Este cambio solo agrega tablas/ajustes nuevos de forma aditiva (no borra
   datos existentes). Si necesitaras revertir datos del CMS, detén el API y
   restaura el respaldo de SQLite:

```bash
sudo systemctl stop anayadev-api
cp api/data/anayadev.db.bak-<FECHA> api/data/anayadev.db
sudo systemctl start anayadev-api
```

   La variable `ANAYADEV_RESEND_API_KEY` puede quedarse en el `.env`; el
   código anterior la ignora.
