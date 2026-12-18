import { useCallback, useEffect, useState } from 'react'
import { api } from '../../lib/api'
import type { SolicitudBetaAdmin } from '../../lib/tipos'
import { Aviso, Boton } from './ui'

function Fecha(valor: string) {
  return new Intl.DateTimeFormat('es-CL', {
    day: '2-digit',
    month: 'short',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  }).format(new Date(valor))
}

interface PanelBetaProps {
  alCambiarNoLeidos: (cantidad: number) => void
}

export function PanelBeta({ alCambiarNoLeidos }: PanelBetaProps) {
  const [solicitudes, setSolicitudes] = useState<SolicitudBetaAdmin[]>([])
  const [cargando, setCargando] = useState(true)
  const [error, setError] = useState('')
  const [aviso, setAviso] = useState('')

  const recargar = useCallback(async () => {
    try {
      const lista = await api.solicitudesBeta.listar()
      setSolicitudes(lista)
      alCambiarNoLeidos(lista.filter((s) => !s.leido).length)
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Error al listar solicitudes beta')
    } finally {
      setCargando(false)
    }
  }, [alCambiarNoLeidos])

  useEffect(() => {
    void recargar()
  }, [recargar])

  async function alternarLeido(solicitud: SolicitudBetaAdmin) {
    setError('')
    try {
      await api.solicitudesBeta.marcarLeido(solicitud.id, !solicitud.leido)
      await recargar()
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Error al actualizar')
    }
  }

  async function eliminar(solicitud: SolicitudBetaAdmin) {
    if (!window.confirm(`¿Eliminar la solicitud de "${solicitud.negocio}"?`)) return
    setError('')
    setAviso('')
    try {
      await api.solicitudesBeta.eliminar(solicitud.id)
      await recargar()
      setAviso('Solicitud eliminada')
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Error al eliminar')
    }
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-blanco">Solicitudes de la beta</h1>
        <p className="mt-1 text-sm text-bruma">
          Formulario «Solicitar acceso a la beta» de Calenzia. Cada solicitud
          también se notifica a contacto@anayadev.cl.
        </p>
      </div>

      <Aviso texto={aviso} />
      {error && (
        <p className="rounded-lg border border-red-400/30 bg-red-500/10 px-4 py-2.5 text-sm text-red-300">
          {error}
        </p>
      )}

      {cargando ? (
        <p className="text-sm text-bruma">Cargando solicitudes…</p>
      ) : solicitudes.length === 0 ? (
        <p className="tarjeta-vidrio rounded-2xl p-8 text-center text-sm text-bruma">
          Todavía no llegan solicitudes de la beta. Cuando alguien complete el
          formulario en /solicitar-acceso, aparecerán aquí.
        </p>
      ) : (
        <ul className="space-y-3">
          {solicitudes.map((solicitud) => (
            <li
              key={solicitud.id}
              className={`tarjeta-vidrio rounded-2xl p-5 ${
                !solicitud.leido
                  ? 'border-cian/30 shadow-[0_0_28px_-16px_rgba(0,223,240,0.4)]'
                  : ''
              }`}
            >
              <div className="flex flex-col gap-2 sm:flex-row sm:items-start sm:justify-between">
                <div className="min-w-0">
                  <div className="flex flex-wrap items-center gap-2">
                    <p className="font-semibold text-blanco">{solicitud.negocio}</p>
                    {!solicitud.leido && (
                      <span className="rounded-full border border-cian/40 bg-cian/10 px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-cian">
                        nueva
                      </span>
                    )}
                  </div>
                  <p className="mt-0.5 text-sm text-bruma">
                    {solicitud.nombre} · {solicitud.rubro} · {solicitud.comuna}
                  </p>
                  <a
                    href={`mailto:${solicitud.correo}`}
                    className="mt-0.5 block truncate text-sm text-cian hover:text-turquesa"
                  >
                    {solicitud.correo}
                  </a>
                </div>
                <p className="shrink-0 text-xs text-bruma/70">
                  {Fecha(solicitud.creado_en)}
                </p>
              </div>

              <dl className="mt-3 grid grid-cols-1 gap-2 rounded-xl bg-abisal/60 p-4 text-sm sm:grid-cols-2">
                <div className="flex justify-between gap-3">
                  <dt className="text-bruma/70">Teléfono</dt>
                  <dd className="text-blanco">{solicitud.telefono}</dd>
                </div>
                <div className="flex justify-between gap-3">
                  <dt className="text-bruma/70">Personas que atienden</dt>
                  <dd className="text-blanco">{solicitud.personas_atienden}</dd>
                </div>
                <div className="flex justify-between gap-3">
                  <dt className="text-bruma/70">Usa WhatsApp</dt>
                  <dd className="text-blanco">{solicitud.usa_whatsapp ? 'Sí' : 'No'}</dd>
                </div>
              </dl>

              <div className="mt-3 flex items-center justify-between gap-2 border-t border-blanco/8 pt-3">
                <a
                  href={`mailto:${solicitud.correo}?subject=Acceso a la beta de Calenzia`}
                  className="text-sm font-semibold text-cian transition-colors hover:text-turquesa"
                >
                  Responder por correo ↗
                </a>
                <div className="flex gap-2">
                  <Boton
                    variante="secundario"
                    onClick={() => void alternarLeido(solicitud)}
                  >
                    {solicitud.leido ? 'Marcar no leída' : 'Marcar leída'}
                  </Boton>
                  <Boton variante="peligro" onClick={() => void eliminar(solicitud)}>
                    Eliminar
                  </Boton>
                </div>
              </div>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
