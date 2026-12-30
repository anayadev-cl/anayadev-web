import { useEffect, useState } from 'react'
import { api } from '../../lib/api'
import type { ContenidoCalenzia, ContenidoProductoAdmin } from '../../lib/tipos'
import { Aviso, Boton, Campo, entradaClase } from './ui'

const SLUG = 'calenzia'

function EtiquetaEstado({ datos }: { datos: ContenidoProductoAdmin }) {
  const publicado = datos.estado === 'publicado'
  return (
    <span
      className={`inline-flex items-center gap-2 rounded-full border px-3 py-1 text-xs font-semibold ${
        publicado
          ? 'border-turquesa/40 bg-turquesa/10 text-turquesa'
          : 'border-violeta/40 bg-violeta/10 text-violeta'
      }`}
    >
      <span
        className={`h-1.5 w-1.5 rounded-full ${publicado ? 'bg-turquesa' : 'bg-violeta'}`}
      />
      {publicado ? 'Publicado' : 'Borrador (no visible en el sitio)'}
    </span>
  )
}

export function PanelContenidoCalenzia() {
  const [datos, setDatos] = useState<ContenidoProductoAdmin | null>(null)
  const [contenido, setContenido] = useState<ContenidoCalenzia | null>(null)
  const [cargando, setCargando] = useState(true)
  const [trabajando, setTrabajando] = useState(false)
  const [error, setError] = useState('')
  const [aviso, setAviso] = useState('')

  useEffect(() => {
    let activo = true
    api.contenidoProducto
      .obtener(SLUG)
      .then((respuesta) => {
        if (!activo) return
        setDatos(respuesta)
        setContenido(respuesta.borrador)
      })
      .catch((e: Error) => {
        if (activo) setError(e.message)
      })
      .finally(() => {
        if (activo) setCargando(false)
      })
    return () => {
      activo = false
    }
  }, [])

  function actualizar(cambio: (actual: ContenidoCalenzia) => ContenidoCalenzia) {
    setContenido((actual) => (actual ? cambio(actual) : actual))
  }

  async function guardar(): Promise<ContenidoProductoAdmin | null> {
    if (!contenido) return null
    const respuesta = await api.contenidoProducto.guardar(SLUG, contenido)
    setDatos(respuesta)
    setContenido(respuesta.borrador)
    return respuesta
  }

  async function alGuardar() {
    setError('')
    setAviso('')
    setTrabajando(true)
    try {
      await guardar()
      setAviso('Borrador guardado. El sitio público no cambia hasta publicar.')
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Error al guardar')
    } finally {
      setTrabajando(false)
    }
  }

  async function alPublicar() {
    setError('')
    setAviso('')
    setTrabajando(true)
    try {
      await guardar()
      const respuesta = await api.contenidoProducto.publicar(SLUG)
      setDatos(respuesta)
      setContenido(respuesta.borrador)
      setAviso('Contenido publicado: ya se muestra en la página de Calenzia.')
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Error al publicar')
    } finally {
      setTrabajando(false)
    }
  }

  async function alDespublicar() {
    if (!window.confirm('¿Ocultar el contenido publicado de la página de Calenzia?')) return
    setError('')
    setAviso('')
    setTrabajando(true)
    try {
      const respuesta = await api.contenidoProducto.despublicar(SLUG)
      setDatos(respuesta)
      setAviso('Contenido despublicado. El borrador se conserva.')
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Error al despublicar')
    } finally {
      setTrabajando(false)
    }
  }

  if (cargando) return <p className="text-sm text-bruma">Cargando contenido de Calenzia…</p>
  if (error && !contenido) {
    return (
      <p className="rounded-lg border border-red-400/30 bg-red-500/10 px-4 py-2.5 text-sm text-red-300">
        {error}
      </p>
    )
  }
  if (!contenido || !datos) {
    return <p className="text-sm text-bruma">No hay contenido de Calenzia.</p>
  }

  const hero = contenido.hero ?? { sello: '', descripcion: '', caracteristicas: [] }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-blanco">Contenido de Calenzia</h1>
          <p className="mt-1 max-w-2xl text-sm text-bruma">
            Textos, planes y bolsas extra de la página /calenzia. Editas el
            borrador y lo publicas cuando lo revises.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <EtiquetaEstado datos={datos} />
          <a
            href="/calenzia"
            target="_blank"
            rel="noreferrer"
            className="rounded-lg border border-blanco/15 px-3.5 py-2 text-sm font-semibold text-bruma transition-colors hover:border-cian/50 hover:text-cian"
          >
            Ver página ↗
          </a>
        </div>
      </div>

      <Aviso texto={aviso} />
      {error && (
        <p className="rounded-lg border border-red-400/30 bg-red-500/10 px-4 py-2.5 text-sm text-red-300">
          {error}
        </p>
      )}

      <div className="tarjeta-vidrio space-y-5 rounded-2xl p-5">
        <div>
          <h2 className="text-sm font-semibold uppercase tracking-[0.14em] text-bruma/70">
            Portada (presentación de Calenzia)
          </h2>
          <p className="mt-1 text-xs text-bruma/60">
            Reemplaza la descripción y las viñetas superiores de la página. La
            página se presenta una sola vez con este bloque.
          </p>
        </div>
        <Campo etiqueta="Sello (ej. Beta por invitación)">
          <input
            className={entradaClase}
            value={hero.sello}
            onChange={(e) =>
              actualizar((c) => ({
                ...c,
                hero: { ...hero, sello: e.target.value },
              }))
            }
          />
        </Campo>
        <Campo etiqueta="Descripción">
          <textarea
            className={`${entradaClase} min-h-24 resize-y`}
            value={hero.descripcion}
            onChange={(e) =>
              actualizar((c) => ({
                ...c,
                hero: { ...hero, descripcion: e.target.value },
              }))
            }
          />
        </Campo>
        <Campo etiqueta="Viñetas (una por línea)">
          <textarea
            className={`${entradaClase} min-h-28 resize-y`}
            value={hero.caracteristicas.join('\n')}
            onChange={(e) =>
              actualizar((c) => ({
                ...c,
                hero: { ...hero, caracteristicas: e.target.value.split('\n') },
              }))
            }
          />
        </Campo>
      </div>

      <div className="tarjeta-vidrio space-y-5 rounded-2xl p-5">
        <h2 className="text-sm font-semibold uppercase tracking-[0.14em] text-bruma/70">
          Lo que hace el asistente
        </h2>
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <Campo etiqueta="Título">
            <input
              className={entradaClase}
              value={contenido.asistente.titulo}
              onChange={(e) =>
                actualizar((c) => ({
                  ...c,
                  asistente: { ...c.asistente, titulo: e.target.value },
                }))
              }
            />
          </Campo>
          <Campo etiqueta="Introducción">
            <textarea
              className={`${entradaClase} min-h-20 resize-y`}
              value={contenido.asistente.introduccion}
              onChange={(e) =>
                actualizar((c) => ({
                  ...c,
                  asistente: { ...c.asistente, introduccion: e.target.value },
                }))
              }
            />
          </Campo>
        </div>
        <div className="space-y-2">
          {contenido.asistente.items.map((item, i) => (
            <div
              key={i}
              className="grid grid-cols-1 gap-2 rounded-lg border border-blanco/8 p-3 sm:grid-cols-[1fr_2fr_auto]"
            >
              <input
                className={entradaClase}
                placeholder="Título"
                value={item.titulo}
                onChange={(e) =>
                  actualizar((c) => ({
                    ...c,
                    asistente: {
                      ...c.asistente,
                      items: c.asistente.items.map((x, j) =>
                        j === i ? { ...x, titulo: e.target.value } : x,
                      ),
                    },
                  }))
                }
              />
              <input
                className={entradaClase}
                placeholder="Texto"
                value={item.texto}
                onChange={(e) =>
                  actualizar((c) => ({
                    ...c,
                    asistente: {
                      ...c.asistente,
                      items: c.asistente.items.map((x, j) =>
                        j === i ? { ...x, texto: e.target.value } : x,
                      ),
                    },
                  }))
                }
              />
              <Boton
                variante="peligro"
                onClick={() =>
                  actualizar((c) => ({
                    ...c,
                    asistente: {
                      ...c.asistente,
                      items: c.asistente.items.filter((_, j) => j !== i),
                    },
                  }))
                }
              >
                Quitar
              </Boton>
            </div>
          ))}
          <Boton
            variante="secundario"
            onClick={() =>
              actualizar((c) => ({
                ...c,
                asistente: {
                  ...c.asistente,
                  items: [...c.asistente.items, { titulo: '', texto: '' }],
                },
              }))
            }
          >
            + Agregar ítem
          </Boton>
        </div>
      </div>

      <div className="tarjeta-vidrio space-y-5 rounded-2xl p-5">
        <h2 className="text-sm font-semibold uppercase tracking-[0.14em] text-bruma/70">
          Planes por persona
        </h2>
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <Campo etiqueta="Título">
            <input
              className={entradaClase}
              value={contenido.planes.titulo}
              onChange={(e) =>
                actualizar((c) => ({
                  ...c,
                  planes: { ...c.planes, titulo: e.target.value },
                }))
              }
            />
          </Campo>
          <Campo etiqueta="Impuestos (ej. IVA incluido)">
            <input
              className={entradaClase}
              value={contenido.planes.impuestos ?? ''}
              onChange={(e) =>
                actualizar((c) => ({
                  ...c,
                  planes: { ...c.planes, impuestos: e.target.value },
                }))
              }
            />
          </Campo>
          <div className="sm:col-span-2">
            <Campo etiqueta="Línea de beta (debajo del título)">
              <input
                className={entradaClase}
                value={contenido.planes.linea_beta ?? ''}
                onChange={(e) =>
                  actualizar((c) => ({
                    ...c,
                    planes: { ...c.planes, linea_beta: e.target.value },
                  }))
                }
              />
            </Campo>
          </div>
          <div className="sm:col-span-2">
            <Campo etiqueta="Subtítulo">
              <textarea
                className={`${entradaClase} min-h-20 resize-y`}
                value={contenido.planes.subtitulo}
                onChange={(e) =>
                  actualizar((c) => ({
                    ...c,
                    planes: { ...c.planes, subtitulo: e.target.value },
                  }))
                }
              />
            </Campo>
          </div>
          <Campo etiqueta="Nota bajo los planes">
            <input
              className={entradaClase}
              value={contenido.planes.nota}
              onChange={(e) =>
                actualizar((c) => ({
                  ...c,
                  planes: { ...c.planes, nota: e.target.value },
                }))
              }
            />
          </Campo>
        </div>

        <div className="space-y-4">
          {contenido.planes.planes.map((plan, i) => (
            <div key={i} className="rounded-xl border border-blanco/10 p-4">
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
                <Campo etiqueta="Código">
                  <input
                    className={entradaClase}
                    value={plan.codigo}
                    onChange={(e) =>
                      actualizar((c) => ({
                        ...c,
                        planes: {
                          ...c.planes,
                          planes: c.planes.planes.map((x, j) =>
                            j === i ? { ...x, codigo: e.target.value } : x,
                          ),
                        },
                      }))
                    }
                  />
                </Campo>
                <Campo etiqueta="Nombre">
                  <input
                    className={entradaClase}
                    value={plan.nombre}
                    onChange={(e) =>
                      actualizar((c) => ({
                        ...c,
                        planes: {
                          ...c.planes,
                          planes: c.planes.planes.map((x, j) =>
                            j === i ? { ...x, nombre: e.target.value } : x,
                          ),
                        },
                      }))
                    }
                  />
                </Campo>
                <Campo etiqueta="Precio por persona (CLP/mes)">
                  <input
                    type="number"
                    min={0}
                    className={entradaClase}
                    value={plan.precio_clp}
                    onChange={(e) =>
                      actualizar((c) => ({
                        ...c,
                        planes: {
                          ...c.planes,
                          planes: c.planes.planes.map((x, j) =>
                            j === i
                              ? { ...x, precio_clp: Number(e.target.value) || 0 }
                              : x,
                          ),
                        },
                      }))
                    }
                  />
                </Campo>
                <Campo etiqueta="Texto CTA en beta">
                  <input
                    className={entradaClase}
                    value={plan.cta_beta}
                    onChange={(e) =>
                      actualizar((c) => ({
                        ...c,
                        planes: {
                          ...c.planes,
                          planes: c.planes.planes.map((x, j) =>
                            j === i ? { ...x, cta_beta: e.target.value } : x,
                          ),
                        },
                      }))
                    }
                  />
                </Campo>
              </div>
              <div className="mt-3 grid grid-cols-1 gap-3 sm:grid-cols-2">
                <Campo etiqueta="Descripción">
                  <textarea
                    className={`${entradaClase} min-h-16 resize-y`}
                    value={plan.descripcion}
                    onChange={(e) =>
                      actualizar((c) => ({
                        ...c,
                        planes: {
                          ...c.planes,
                          planes: c.planes.planes.map((x, j) =>
                            j === i ? { ...x, descripcion: e.target.value } : x,
                          ),
                        },
                      }))
                    }
                  />
                </Campo>
                <Campo etiqueta="Texto CTA en checkout">
                  <input
                    className={entradaClase}
                    value={plan.cta_checkout}
                    onChange={(e) =>
                      actualizar((c) => ({
                        ...c,
                        planes: {
                          ...c.planes,
                          planes: c.planes.planes.map((x, j) =>
                            j === i ? { ...x, cta_checkout: e.target.value } : x,
                          ),
                        },
                      }))
                    }
                  />
                </Campo>
              </div>
              <p className="mt-4 text-xs font-semibold uppercase tracking-[0.12em] text-bruma/60">
                Cupos incluidos por persona
              </p>
              <div className="mt-2 space-y-2">
                {plan.cupos.map((cupo, j) => (
                  <div key={j} className="flex flex-col gap-2 sm:flex-row">
                    <input
                      className={entradaClase}
                      placeholder="Etiqueta (ej. Reservas IA)"
                      value={cupo.etiqueta}
                      onChange={(e) =>
                        actualizar((c) => ({
                          ...c,
                          planes: {
                            ...c.planes,
                            planes: c.planes.planes.map((x, pi) =>
                              pi === i
                                ? {
                                    ...x,
                                    cupos: x.cupos.map((y, ci) =>
                                      ci === j ? { ...y, etiqueta: e.target.value } : y,
                                    ),
                                  }
                                : x,
                            ),
                          },
                        }))
                      }
                    />
                    <input
                      type="number"
                      min={0}
                      className={`${entradaClase} sm:w-32`}
                      placeholder="Cantidad"
                      value={cupo.cantidad}
                      onChange={(e) =>
                        actualizar((c) => ({
                          ...c,
                          planes: {
                            ...c.planes,
                            planes: c.planes.planes.map((x, pi) =>
                              pi === i
                                ? {
                                    ...x,
                                    cupos: x.cupos.map((y, ci) =>
                                      ci === j
                                        ? { ...y, cantidad: Number(e.target.value) || 0 }
                                        : y,
                                    ),
                                  }
                                : x,
                            ),
                          },
                        }))
                      }
                    />
                    <Boton
                      variante="peligro"
                      className="shrink-0"
                      onClick={() =>
                        actualizar((c) => ({
                          ...c,
                          planes: {
                            ...c.planes,
                            planes: c.planes.planes.map((x, pi) =>
                              pi === i
                                ? { ...x, cupos: x.cupos.filter((_, ci) => ci !== j) }
                                : x,
                            ),
                          },
                        }))
                      }
                    >
                      Quitar
                    </Boton>
                  </div>
                ))}
                <Boton
                  variante="secundario"
                  onClick={() =>
                    actualizar((c) => ({
                      ...c,
                      planes: {
                        ...c.planes,
                        planes: c.planes.planes.map((x, pi) =>
                          pi === i
                            ? { ...x, cupos: [...x.cupos, { etiqueta: '', cantidad: 0 }] }
                            : x,
                        ),
                      },
                    }))
                  }
                >
                  + Agregar cupo
                </Boton>
              </div>
            </div>
          ))}
        </div>

        <div className="border-t border-blanco/8 pt-5">
          <h3 className="text-sm font-semibold text-blanco">Bolsas extra</h3>
          <div className="mt-3 grid grid-cols-1 gap-4 sm:grid-cols-2">
            <Campo etiqueta="Título de bolsas extra">
              <input
                className={entradaClase}
                value={contenido.planes.bolsas_titulo}
                onChange={(e) =>
                  actualizar((c) => ({
                    ...c,
                    planes: { ...c.planes, bolsas_titulo: e.target.value },
                  }))
                }
              />
            </Campo>
            <Campo etiqueta="Nota de bolsas extra">
              <input
                className={entradaClase}
                value={contenido.planes.bolsas_nota}
                onChange={(e) =>
                  actualizar((c) => ({
                    ...c,
                    planes: { ...c.planes, bolsas_nota: e.target.value },
                  }))
                }
              />
            </Campo>
          </div>
          <div className="mt-4 space-y-3">
            {contenido.planes.bolsas.map((bolsa, i) => (
              <div key={i} className="rounded-xl border border-blanco/10 p-4">
                <div className="flex flex-col gap-2 sm:flex-row">
                  <input
                    className={entradaClase}
                    placeholder="Recurso (ej. Reservas IA)"
                    value={bolsa.etiqueta}
                    onChange={(e) =>
                      actualizar((c) => ({
                        ...c,
                        planes: {
                          ...c.planes,
                          bolsas: c.planes.bolsas.map((x, j) =>
                            j === i ? { ...x, etiqueta: e.target.value } : x,
                          ),
                        },
                      }))
                    }
                  />
                  <Boton
                    variante="peligro"
                    className="shrink-0"
                    onClick={() =>
                      actualizar((c) => ({
                        ...c,
                        planes: {
                          ...c.planes,
                          bolsas: c.planes.bolsas.filter((_, j) => j !== i),
                        },
                      }))
                    }
                  >
                    Quitar bolsa
                  </Boton>
                </div>
                <div className="mt-3 space-y-2">
                  {bolsa.opciones.map((opcion, j) => (
                    <div key={j} className="flex flex-col gap-2 sm:flex-row sm:items-center">
                      <input
                        type="number"
                        min={0}
                        className={entradaClase}
                        placeholder="Cantidad"
                        value={opcion.cantidad}
                        onChange={(e) =>
                          actualizar((c) => ({
                            ...c,
                            planes: {
                              ...c.planes,
                              bolsas: c.planes.bolsas.map((x, bi) =>
                                bi === i
                                  ? {
                                      ...x,
                                      opciones: x.opciones.map((y, oi) =>
                                        oi === j
                                          ? { ...y, cantidad: Number(e.target.value) || 0 }
                                          : y,
                                      ),
                                    }
                                  : x,
                              ),
                            },
                          }))
                        }
                      />
                      <input
                        type="number"
                        min={0}
                        className={entradaClase}
                        placeholder="Precio CLP"
                        value={opcion.precio_clp}
                        onChange={(e) =>
                          actualizar((c) => ({
                            ...c,
                            planes: {
                              ...c.planes,
                              bolsas: c.planes.bolsas.map((x, bi) =>
                                bi === i
                                  ? {
                                      ...x,
                                      opciones: x.opciones.map((y, oi) =>
                                        oi === j
                                          ? { ...y, precio_clp: Number(e.target.value) || 0 }
                                          : y,
                                      ),
                                    }
                                  : x,
                              ),
                            },
                          }))
                        }
                      />
                      <Boton
                        variante="peligro"
                        className="shrink-0"
                        onClick={() =>
                          actualizar((c) => ({
                            ...c,
                            planes: {
                              ...c.planes,
                              bolsas: c.planes.bolsas.map((x, bi) =>
                                bi === i
                                  ? { ...x, opciones: x.opciones.filter((_, oi) => oi !== j) }
                                  : x,
                              ),
                            },
                          }))
                        }
                      >
                        Quitar
                      </Boton>
                    </div>
                  ))}
                  <Boton
                    variante="secundario"
                    onClick={() =>
                      actualizar((c) => ({
                        ...c,
                        planes: {
                          ...c.planes,
                          bolsas: c.planes.bolsas.map((x, bi) =>
                            bi === i
                              ? { ...x, opciones: [...x.opciones, { cantidad: 0, precio_clp: 0 }] }
                              : x,
                          ),
                        },
                      }))
                    }
                  >
                    + Agregar opción
                  </Boton>
                </div>
              </div>
            ))}
            <Boton
              variante="secundario"
              onClick={() =>
                actualizar((c) => ({
                  ...c,
                  planes: {
                    ...c.planes,
                    bolsas: [...c.planes.bolsas, { etiqueta: '', opciones: [] }],
                  },
                }))
              }
            >
              + Agregar bolsa
            </Boton>
          </div>
        </div>
      </div>

      <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
        <div className="tarjeta-vidrio space-y-4 rounded-2xl p-5">
          <h2 className="text-sm font-semibold uppercase tracking-[0.14em] text-bruma/70">
            WhatsApp
          </h2>
          <Campo etiqueta="Título">
            <input
              className={entradaClase}
              value={contenido.whatsapp.titulo}
              onChange={(e) =>
                actualizar((c) => ({
                  ...c,
                  whatsapp: { ...c.whatsapp, titulo: e.target.value },
                }))
              }
            />
          </Campo>
          <Campo etiqueta="Texto">
            <textarea
              className={`${entradaClase} min-h-24 resize-y`}
              value={contenido.whatsapp.texto}
              onChange={(e) =>
                actualizar((c) => ({
                  ...c,
                  whatsapp: { ...c.whatsapp, texto: e.target.value },
                }))
              }
            />
          </Campo>
        </div>

        <div className="tarjeta-vidrio space-y-4 rounded-2xl p-5">
          <h2 className="text-sm font-semibold uppercase tracking-[0.14em] text-bruma/70">
            Privacidad
          </h2>
          <Campo etiqueta="Título">
            <input
              className={entradaClase}
              value={contenido.privacidad.titulo}
              onChange={(e) =>
                actualizar((c) => ({
                  ...c,
                  privacidad: { ...c.privacidad, titulo: e.target.value },
                }))
              }
            />
          </Campo>
          <Campo etiqueta="Texto">
            <textarea
              className={`${entradaClase} min-h-24 resize-y`}
              value={contenido.privacidad.texto}
              onChange={(e) =>
                actualizar((c) => ({
                  ...c,
                  privacidad: { ...c.privacidad, texto: e.target.value },
                }))
              }
            />
          </Campo>
          <div className="space-y-2">
            {contenido.privacidad.enlaces.map((enlace, i) => (
              <div key={i} className="flex flex-col gap-2 sm:flex-row">
                <input
                  className={entradaClase}
                  placeholder="Texto"
                  value={enlace.texto}
                  onChange={(e) =>
                    actualizar((c) => ({
                      ...c,
                      privacidad: {
                        ...c.privacidad,
                        enlaces: c.privacidad.enlaces.map((x, j) =>
                          j === i ? { ...x, texto: e.target.value } : x,
                        ),
                      },
                    }))
                  }
                />
                <input
                  className={entradaClase}
                  placeholder="/privacidad"
                  value={enlace.href}
                  onChange={(e) =>
                    actualizar((c) => ({
                      ...c,
                      privacidad: {
                        ...c.privacidad,
                        enlaces: c.privacidad.enlaces.map((x, j) =>
                          j === i ? { ...x, href: e.target.value } : x,
                        ),
                      },
                    }))
                  }
                />
                <Boton
                  variante="peligro"
                  className="shrink-0"
                  onClick={() =>
                    actualizar((c) => ({
                      ...c,
                      privacidad: {
                        ...c.privacidad,
                        enlaces: c.privacidad.enlaces.filter((_, j) => j !== i),
                      },
                    }))
                  }
                >
                  Quitar
                </Boton>
              </div>
            ))}
            <Boton
              variante="secundario"
              onClick={() =>
                actualizar((c) => ({
                  ...c,
                  privacidad: {
                    ...c.privacidad,
                    enlaces: [...c.privacidad.enlaces, { texto: '', href: '' }],
                  },
                }))
              }
            >
              + Agregar enlace
            </Boton>
          </div>
        </div>
      </div>

      <div className="flex flex-wrap justify-end gap-2 border-t border-blanco/8 pt-5">
        {datos.estado === 'publicado' && (
          <Boton variante="secundario" disabled={trabajando} onClick={() => void alDespublicar()}>
            Despublicar
          </Boton>
        )}
        <Boton variante="secundario" disabled={trabajando} onClick={() => void alGuardar()}>
          Guardar borrador
        </Boton>
        <Boton variante="primario" disabled={trabajando} onClick={() => void alPublicar()}>
          {trabajando ? 'Guardando…' : 'Publicar cambios'}
        </Boton>
      </div>
    </div>
  )
}
