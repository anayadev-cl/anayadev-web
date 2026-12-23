# Bitácora — anayadev-web

Registro append-only de cambios del sitio y su API.

## 2026-12-23 (3) — Runbook: hash del monitor y respaldo/diff de archivos del servidor

### Entregables
- `docs/deploy.md`:
  - Explica que `caddy` recibe `MONITOR_BASIC_AUTH_HASH` por
    `services.caddy.environment` del compose (interpolado desde el `.env` de la
    raíz o la shell), y cómo definirlo en `/opt/anayadev-web/.env` con comillas
    simples (o `$$` si fuera YAML literal) para que Compose no interpole los
    `$` del hash bcrypt.
  - Agrega verificación obligatoria antes de recrear Caddy:
    `docker compose config` + `docker compose run --rm --no-deps --entrypoint caddy caddy validate ...`;
    si falta la variable o falla alguno, el deploy se detiene.
  - Agrega respaldo fuera del repo (`/root/anayadev-web-predeploy-*`) y `diff`
    contra `origin/<rama>` de `docker-compose.prod.yml`, `api/Dockerfile` y
    `Caddyfile` antes de retirarlos/checkoutear.

### Gate (local)
| Check | Resultado |
|---|---|
| `api pytest -q` | **21 passed** |
| `api ruff check .` | All checks passed |
| `api mypy app` | Success: no issues found in 17 source files |
| `web npm run build` | OK (`index-tpiiKywK.js`) |
| `web npm audit` | 0 vulnerabilities |
| Verificación del runbook | `docker compose config` + `caddy validate` OK |

## 2026-12-23 (2) — Privacidad beta y fechas del CMS en America/Santiago

### Entregables
- **`/privacidad`:** en la sección 3 «Qué información recopilamos» se agrega la
  subsección **Del formulario de solicitud de acceso a la beta** con el párrafo
  de `docs/textos-propuestos.md`, y se actualiza **Última actualización** a
  **23 de diciembre de 2026**.
- **Fechas del CMS:** `web/src/lib/fechas.ts` (`formatearFechaHora`) interpreta
  los timestamps sin zona del API como UTC y los formatea en
  `America/Santiago` (`hourCycle: h23`). Se usa en `PanelBeta` (solicitudes),
  `PanelMensajes` (mensajes) y `PanelCompras` (compras). `PanelPagos` no
  muestra fechas.

### Gate (local)
| Check | Resultado |
|---|---|
| `api pytest -q` | **21 passed** |
| `api ruff check .` | All checks passed |
| `api mypy app` | Success: no issues found in 17 source files |
| `web npm run build` | OK (`index-tpiiKywK.js`) |
| `web npm audit` | 0 vulnerabilities |
| Prueba de formato | `2026-12-23T19:38:00` UTC → `23 dic 2026, 16:38` |

## 2026-12-23 — CMS inline, Caddy/Docker versionado y auditoría npm

### Entregables
- **CMS:** en `PanelChatbot`, «Editar» abre el formulario dentro de la misma
  tarjeta de la regla (y «Nueva regla» se enfoca y hace scroll). `useEnfoqueEdicion`
  (`admin/ui.tsx`) hace scroll automático y enfoca el formulario en
  `PanelSecciones`, `PanelProductos`, `PanelPagos` y `PanelCompras` (módulos,
  rubros y necesidades). `PanelContenidoCalenzia` y `PanelAjustes` ya eran
  inline.
- **Infra versionada:** `Caddyfile` alineado con producción (`api:8100`,
  `/srv/web`, `handle_path /monitor*` con `basic_auth` y
  `MONITOR_BASIC_AUTH_HASH` por entorno, `www` 301); se agregan
  `docker-compose.prod.yml` (servicios `api` y `caddy`, bind mounts de datos,
  uploads y `web/dist`) y `api/Dockerfile` (+ `.dockerignore`). `docs/deploy.md`
  pasa al flujo Docker: stop `api` + copia SQLite, build web/API, `up -d`,
  recreate `caddy`; se eliminan referencias a systemd/journalctl.
- **npm audit:** `npm audit fix` en `web/` actualizó `react-router`/
  `react-router-dom` a 7.18.8, `vite` a 6.4.6, `semver` a 6.3.2 y
  `source-map-js` a 1.3.0; quedan **0 vulnerabilities**. No se tocó
  `package.json` (las versiones nuevas cumplen los rangos existentes).

### Gate (local)
| Check | Resultado |
|---|---|
| `api pytest` | **21 passed** |
| `api ruff check .` | All checks passed |
| `api mypy app` | Success: no issues found in 17 source files |
| `web npm run build` (tsc + vite) | OK (`index-Bzey5NN-.js`) |
| `web npm audit` | 0 vulnerabilities |
| `docker build api` | OK |
| `caddy validate` (Caddyfile) | Valid configuration |
| `docker compose config` | OK con `.env` de prueba |

## 2026-12-22 — Precios con IVA incluido y sin prometer reagendar/cancelar

Correcciones sobre los borradores de Calenzia (siguen sin publicarse solos).

### Entregables
- `planes.impuestos`, `planes.nota`, `bolsas_nota` y los borradores del
  chatbot #3 y #4 dicen **IVA incluido** en vez de `+ IVA`.
- Portada: viñeta “Tus clientes reservan solos con el asistente”; tarjeta 04
  del asistente pasa a “Responde dudas de tus servicios” (horarios, precios y
  profesionales). Se quitó la promesa de reagendar/cancelar.
- Formulario beta: “Política de Privacidad” con tilde y enlace destacado;
  correo del pie `contacto@anayadev.cl`.
- Capturas regeneradas en `docs/capturas/`.

### Gate (local)
| Check | Resultado |
|---|---|
| `api pytest` | **21 passed** |
| `api ruff check .` | All checks passed |
| `api mypy app` | Success: no issues found in 17 source files |
| `web npm run build` (tsc + vite) | OK (`index-CGbJtHgw.js`) |

## 2026-12-21 — Ajustes de contenido para la beta (borradores)

Ajustes pedidos tras revisar las capturas de `docs/capturas/`. Todo queda como
borrador en el CMS; nada se publica automáticamente en el sitio.

### Entregables
- **Portada de Calenzia**: `ContenidoCalenzia` suma bloque `hero` (`sello`,
  `descripcion`, `caracteristicas`) editable en `/admin` → Contenido Calenzia.
  Seed nuevo trae “Beta por invitación”, texto de agenda online con asistente
  IA web/WhatsApp y viñetas para dueños de negocio; se retira la sección
  duplicada `que_es` (queda soportada solo por compatibilidad si no hay hero).
- **Planes**: nuevos campos editables `linea_beta` (“Durante la beta el acceso
  es sin costo. Estos serán los precios al lanzamiento.”) e `impuestos`
  (`+ IVA`, alineado con la convención de precios de Calenzia). Se muestran
  bajo el título, junto a `/mes` y en la nota de cupos/bolsas.
- **Botón flotante**: se retira el FAB “Solicitar acceso” de `/calenzia`; los
  CTA de planes siguen llevando a `/solicitar-acceso` en modo beta.
- **Chatbot con borradores**: `RespuestaChatbot` suma `borrador_respuesta` y
  `borrador_sugerencias` (ALTER idempotente en SQLite); seed carga borradores
  nuevos para reglas orden 1, 2 y 3 (invitan a `/solicitar-acceso`, explican
  Básico/Premium por persona, bolsas y beta sin costo) sin pisar borradores
  existentes ni la respuesta publicada. `PanelChatbot` permite editar y
  **Publicar borrador**; `POST /admin/chatbot/{id}/publicar` copia a público.
- **Formulario beta**: correo del pie fijo en `contacto@anayadev.cl`;
  “Política de Privacidad” con tilde. `/privacidad` aún no menciona el
  formulario: párrafo propuesto en `docs/textos-propuestos.md`.
- Capturas de `docs/capturas/` regeneradas en escritorio y celular.

### Gate (local)
| Check | Resultado |
|---|---|
| `api pytest` | **21 passed** |
| `api ruff check .` | All checks passed |
| `api mypy app` | Success: no issues found in 17 source files |
| `web npm run build` (tsc + vite) | OK (`index-eyP3niU_.js`) |
| Smoke local | seed borrador; publicar en DB temporal; `/calenzia` sin duplicación ni FAB; formulario beta envía; chatbot con borradores |

### Decisiones tácticas
- Se elige **+ IVA** siguiendo la convención de la tabla comercial de Calenzia
  (CLP/mes sin IVA, se muestra +IVA); queda editable en el CMS.
- El `hero` viaja dentro del mismo borrador/publicado de `ContenidoCalenzia`:
  la portada y el resto de la página se publican juntos.
- Los borradores del chatbot no modifican la respuesta pública hasta pulsar
  **Publicar borrador**; `_asegurar_borradores_chatbot` solo completa reglas
  sin borrador.
- No se edita `/privacidad` en este paso: el párrafo queda propuesto en
  `docs/textos-propuestos.md` para revisión legal.

## 2026-12-18 — Sitio listo para la beta de Calenzia

La rama `feat/sitio-beta-calenzia` deja el sitio listo para invitar negocios a
la beta: contenido de Calenzia editable en el CMS (borrador hasta publicar),
modo de venta `beta` con formulario de solicitud, correo por Resend y Caddy
con 301 de `www.anayadev.cl`.

### Entregables
- `ContenidoProducto` + endpoints admin (`GET/PUT /admin/contenido-productos/{slug}`,
  `/publicar`, `/despublicar`) y `contenido` publicado en `/publico/contenido`.
  Seed idempotente crea el borrador de Calenzia (`plan` Básico/Premium, cupos,
  bolsas extra, asistente, WhatsApp y privacidad con enlaces legales) sin
  sobrescribir contenido existente.
- `PanelContenidoCalenzia` en `/admin`: edita todo el contenido y publica
  aparte; `ContenidoCalenzia` renderiza en `/calenzia` (con `SeccionPlanes`
  como fallback mientras no haya contenido publicado).
- Ajuste `calenzia_modo_venta` (`beta` por defecto | `checkout`), expuesto en
  `/publico/contenido`, editable en **Ajustes → Venta de Calenzia**. En beta
  los CTAs van a `/solicitar-acceso`; `/comprar` redirige al formulario.
- `SolicitudBeta` + `POST /publico/beta` (rate limit 5/10 min + honeypot),
  `enviar_correo_beta`, tab **Solicitudes beta** en el admin y
  `PaginaSolicitudBeta` en `/solicitar-acceso`.
- `correo.py`: Resend vía `ANAYADEV_RESEND_API_KEY`, remitente
  `contacto@anayadev.cl`; contacto y beta notifican a `contacto@anayadev.cl`
  y el registro queda guardado en el CMS aunque el envío falle.
- `Caddyfile` con 301 `www.anayadev.cl` → `anayadev.cl`; `docs/deploy.md` con
  despliegue, variables nuevas (solo nombres), configuración del checkout,
  revocación/reemplazo del PAT por uno fine-grained de solo lectura y
  rollback.

### Gate (local)
| Check | Resultado |
|---|---|
| `api pytest` | **18 passed** |
| `api ruff check .` | All checks passed |
| `api mypy app` | Success: no issues found in 17 source files |
| `web npm run build` (tsc + vite) | OK (`index-C10NDMEx.js`) |
| Seed SQLite nueva | borrador de Calenzia, `calenzia_modo_venta=beta`, contenido sin publicar |
| Smoke local | publicar → `/calenzia` muestra contenido; envío beta → éxito y registro en admin |
| Capturas Playwright | `/calenzia` y `/solicitar-acceso` en escritorio y celular en `docs/capturas/` |

### Decisiones tácticas
- El contenido de Calenzia vive en una tabla propia (`contenido_productos`)
  con `borrador` y `publicado` separados: editar el borrador no cambia el
  sitio público hasta pulsar **Publicar cambios**.
- El seed nunca pisa datos existentes; si encuentra un `ContenidoProducto`
  distinto, conserva el del CMS y registra las diferencias en el log.
- Rate limit en memoria (mismo módulo `limites.py` del contacto) + honeypot
  en el formulario beta; sin captcha externo.
- `calenzia_modo_venta` queda en `beta`; el flujo checkout se conserva
  intacto y documentado, sin activarlo.
- El checkout sigue usando `POST /api/v1/publico/onboarding/comprar` con
  `X-Webhook-Secret`; no se cambió el contrato.

## 2026-10-18 — Vitrina de planes: acceso a Personalizado + espaciado compacto

La vitrina de planes de la página de producto ahora ofrece **Personalizado** junto a Básico/Premium, y la página queda más compacta verticalmente. El checkout conserva el invariante y el cero cálculo de precios.

### Entregables
- `SeccionPlanes`: bloque sobrio “Personalizado” debajo de las dos tarjetas, con el texto “¿Necesitas algo a medida? Arma tu plan: el Básico + solo los add-ons que necesites.” y CTA **“Armar mi plan”** → `/comprar?plan=personalizado`.
- `PaginaProducto`: hero y sección de planes con menos padding/margen (`py-12/14/16`, `mt-10/5/6`) para acortar la separación entre bloques, manteniendo aire en móvil.
- `/comprar`: se confirmó que el handoff `?plan=personalizado` ya abre el paso “Tu plan” con Personalizado seleccionado y la sección de add-ons visible; `seleccion()` usa `plan_codigo=None` + addons (la misma tupla para `/simular` y el webhook).
- Sin cambios en Calenzia; sin cálculo de precios en el front.

### Gate
| Check | Resultado |
|---|---|
| `npm run build` (tsc + vite) | OK (`index-CmjNPdIQ.js`) |

### Decisiones tácticas
- Bloque full-width sobrio (no una tercera tarjeta) para no romper la simetría de las dos tarjetas.
- El CTA solo navega al checkout; el configurador (personas, add-ons, periodicidad y total) sigue viviendo en `/comprar`.

## 2026-10-18 — Páginas de producto + modal de portada (reestructura)

Los planes dejan de ser una sección suelta y viven dentro de la página propia de cada producto (`/:slug`, ej. `/calenzia`). La portada muestra el catálogo con “Ver más”; la página del producto explica el producto, muestra los planes solo si `muestra_planes`, y ofrece “Ver demo” (si `demo_url`) y un FAB “Comprar” solo para productos con planes y activos. Se retira la sección seedada `planes` y se agrega un modal de portada configurable desde Ajustes (apagado por defecto).

### Entregables
- `Producto` += `muestra_planes` (bool) y `demo_url` (nullable); migración SQLite idempotente en `seed.py` (ALTER si faltan) + backfill SOLO `muestra_planes=True` para `calenzia` (sin demo). CRUD/switch/input en `PanelProductos`; badges en la lista.
- `SLUGS_RESERVADOS` validado en backend y avisado en el admin; regex de slug.
- `PaginaProducto.tsx` (`/:slug`) con hero, características, “Ver demo”, planes (reusa `SeccionPlanes`), FAB “Comprar” abajo a la izquierda y Chatbot conservado abajo a la derecha; `PiePagina`.
- `SeccionProductos`: “Ver más” primario a `/:slug`; “Abrir app ↗” terciario solo para activos con `url`. Sin “Comprar” en la tarjeta.
- `App.tsx`: ruta `/:slug` antes del catch-all; las rutas fijas siguen ganando.
- Modal `ModalPromo` en la portada; Ajustes: `modal_activo`, `modal_producto_slug`, `modal_titulo`, `modal_texto`, `modal_cta_texto`, `modal_cta_url`, `modal_version`; edición en `PanelAjustes` (switch/select/textos); localStorage `anayadev:modal:<slug>:<version>`; CTA/overlay/Escape/“Ahora no” descartan.
- Se retira `planes` del seed/renderer/admin/nav; `_retirar_seccion_planes` borra la fila y compacta órdenes. Se conserva `SeccionPlanes.tsx`.
- Hardening: `publico/contenido` filtra `ajustes` a una allowlist (email, whatsapp, instagram, footer, modal_*); deja de exponer `webhook_onboarding_secreto` y las URLs de Calenzia.
- Sin cambios en Calenzia.

### Gate (local)
| Check | Resultado |
|---|---|
| `npm run build` (tsc + vite) | OK (`index-CsalHeTV.js`) |
| `api ruff check .` | All checks passed |
| `api mypy app` | 0 issues (17 archivos) |
| `api pytest` | 5 passed |
| seed/migración SQLite nueva | 3 productos (Calenzia planes=True, demo=None), 5 secciones sin planes, modal off; idempotente |
| seed/migración SQLite vieja sin columnas | ALTER + backfill Calenzia=True/demo=None; planes borrada y órdenes compactados; segundo seed no pisa un `muestra_planes=False` |
| Admin API | login 200; CRUD producto 201/200/204; flags visibles en público; slug reservado 422; modal 200 y reflejado en público; apagado final |
| Público | `ajustes` sin secretos; sin sección `planes` |

### Decisiones tácticas
- “Ver más” es el único CTA de la tarjeta; el comprar vive en la página del producto.
- FAB “Comprar” abajo a la izquierda (el Chatbot está abajo a la derecha); solo `muestra_planes && estado='activo'`.
- `demo_url` vacío por defecto: el botón “Ver demo” se oculta hasta que haya un demo real.
- El modal queda apagado; la versión permite re-mostrarlo.
- La sección `planes` seedada se borra y se compactan los órdenes; el componente se reusa en la página del producto.
- La allowlist pública de ajustes elimina secretos del payload del landing.

## 2026-10-18 — Portada: sección de planes (vitrina + CTA)

Nueva sección CMS `planes` para mostrar Básico/Premium en la portada sin entrar al checkout. Los precios, cupos y funciones salen del catálogo público de Calenzia (cero cálculo de precios en el front); el CTA lleva a `/comprar?plan=basico|premium`, donde vive el selector de personas/periodicidad/total. La sección se crea **oculta** por seed idempotente, después de Productos, para que Elie la active y ajuste título/subtítulo/orden desde `/admin`.

### Entregables
- `web/src/componentes/secciones/SeccionPlanes.tsx`: teaser de 2 tarjetas, “Desde $X/persona/mes”, incluye base/add-ons, cupos, nota “Hasta −15% según periodicidad”, skeleton y fallback con CTA.
- `web/src/componentes/secciones/RenderizadorSecciones.tsx`: caso `planes`.
- `web/src/paginas/admin/PanelSecciones.tsx`: `planes` en `TIPOS`, nota de que el contenido viene de Calenzia; oculta Texto/Imagen para este tipo.
- `web/src/componentes/Navegacion.tsx`: `planes` en la allowlist (aparece cuando la sección esté visible y tenga slug).
- `api/app/seed.py`: `_asegurar_seccion_planes` idempotente (slug `planes`, `visible=False`, orden después de Productos; corre el orden de Proceso/Contacto).
- Sin cambios en Calenzia: solo consume `GET /api/v1/publico/planes/catalogo` ya proxyado.

### Gate (local)
| Check | Resultado |
|---|---|
| `npm run build` (tsc + vite) | OK (`index-yQjqfDXh.js`) |
| `api ruff check .` | All checks passed |
| `api mypy app` | 0 issues (17 archivos) |
| `api pytest` | 5 passed |
| seed en SQLite temporal | 6 secciones, `planes` oculta orden 3; segunda corrida sin duplicar |

### Decisiones tácticas
- Teaser, no mini-selector: el checkout ya tiene personas/periodicidad/total.
- Básico = funciones `tipo='base'`; Premium = “Todo lo de Básico” + los 4 add-ons funcionales. `upgrade_cupo_premium` no va como bullet: se refleja en los cupos 800/250/40.
- CTA por tarjeta a `/comprar?plan=basico|premium` (el handoff ya preselecciona).
- Seed oculto: aparece en el deploy pero no se publica hasta activarlo desde `/admin`.
- “Desde” = menor `precio_persona` del catálogo (selección, no cálculo); nota de periodicidad desde `periodicidades`.
- Sin migración ni cambios de contrato.

## 2026-10-18 — Checkout /comprar: pago del período según periodicidad

El checkout ahora cobra el período completo por adelantado, alineado con la corrección de facturación de Calenzia (Apéndice E 2026-10-18). `total_clp` de la compra = `total_periodo` del motor; el display muestra “Pagas $Z por N meses (un solo pago)” y “$Y/mes” de referencia.

### Entregables
- `api/app/rutas/publico.py`: rama de planes usa `total_periodo` (fallback a `total`), guarda `meses`, `total_mensual_minor` y `total_mensual_monto`; `total_clp` = período.
- `api/app/correo.py`: correos interno y al cliente muestran “Pago del período (N meses)” + “Equivalente mensual” (legacy sigue “Total mensual”).
- `web/src/lib/tipos.ts`: `PlanSimular.meses/total_periodo` (opcionales en la transición) y `Compra.datos.meses/total_mensual_*`.
- `web/src/paginas/PaginaCompra.tsx`: tarjetas y resumen con “Pagas $Z por N meses”, “$Y/mes”, “un solo pago por adelantado”; confirmación con el pago del período.

### Gate
| Check | Resultado |
|---|---|
| `npm run build` (tsc + vite) | OK (`index-GUHfnCR7.js`) |
| `api ruff check .` | All checks passed |
| `api mypy app` | 0 issues (17 archivos) |
| `api pytest` | **5 passed** |

### Decisiones tácticas
- `total_clp` = período (monto real del primer cobro); `total_mensual_*` queda como referencia para “$Y/mes”.
- Fallback a `total` si Calenzia aún no expone `total_periodo`: permite el deploy en orden sin ventana rota.
- Sin migración.
- Nota: este repo no tiene `ARCHITECTURE.md`/Apéndice E; la decisión de contrato se registra en el Apéndice E de Calenzia (2026-10-18) y acá en la bitácora.
