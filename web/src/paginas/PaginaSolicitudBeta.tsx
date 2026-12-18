import { useEffect, useState } from 'react'
import { FondoCircuito } from '../componentes/FondoCircuito'
import { Marca } from '../componentes/Marca'
import { api } from '../lib/api'

const entrada =
  'w-full rounded-xl border border-blanco/12 bg-abisal/80 px-4 py-3 text-sm text-blanco outline-none transition-colors placeholder:text-bruma/40 focus:border-cian/50 focus:ring-1 focus:ring-cian/30'

interface SolicitudEnviada {
  nombre: string
  negocio: string
  correo: string
}

export function PaginaSolicitudBeta() {
  const [nombre, setNombre] = useState('')
  const [negocio, setNegocio] = useState('')
  const [rubro, setRubro] = useState('')
  const [comuna, setComuna] = useState('')
  const [correo, setCorreo] = useState('')
  const [telefono, setTelefono] = useState('')
  const [personasAtienden, setPersonasAtienden] = useState('1')
  const [usaWhatsapp, setUsaWhatsapp] = useState(false)
  const [sitioWeb, setSitioWeb] = useState('')
  const [enviando, setEnviando] = useState(false)
  const [error, setError] = useState('')
  const [enviada, setEnviada] = useState<SolicitudEnviada | null>(null)
  const [emailContacto, setEmailContacto] = useState('contacto@anayadev.cl')

  useEffect(() => {
    let activo = true
    api
      .contenidoPublico()
      .then((datos) => {
        if (activo && datos.ajustes.email_contacto) setEmailContacto(datos.ajustes.email_contacto)
      })
      .catch(() => {
        /* el correo de respaldo sigue visible */
      })
    return () => {
      activo = false
    }
  }, [])

  async function enviar(evento: React.FormEvent) {
    evento.preventDefault()
    setError('')
    const personas = Number(personasAtienden)
    if (!nombre.trim() || !negocio.trim() || !rubro.trim() || !comuna.trim() || !telefono.trim()) {
      setError('Completa todos los campos para enviar tu solicitud.')
      return
    }
    if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(correo.trim())) {
      setError('Escribe un correo válido.')
      return
    }
    if (!Number.isInteger(personas) || personas < 1 || personas > 5000) {
      setError('Indica cuántas personas atienden (un número entre 1 y 5000).')
      return
    }
    setEnviando(true)
    try {
      await api.solicitarBeta({
        nombre: nombre.trim(),
        negocio: negocio.trim(),
        rubro: rubro.trim(),
        comuna: comuna.trim(),
        correo: correo.trim(),
        telefono: telefono.trim(),
        personas_atienden: personas,
        usa_whatsapp: usaWhatsapp,
        sitio_web: sitioWeb,
      })
      setEnviada({ nombre: nombre.trim(), negocio: negocio.trim(), correo: correo.trim() })
    } catch (e) {
      setError(e instanceof Error ? e.message : 'No pudimos enviar tu solicitud. Intenta de nuevo.')
    } finally {
      setEnviando(false)
    }
  }

  return (
    <div className="relative min-h-screen">
      <FondoCircuito />
      <header className="border-b border-blanco/8">
        <div className="mx-auto flex h-16 max-w-3xl items-center justify-between px-4 sm:px-6">
          <a href="/" aria-label="Volver al inicio de anayadev">
            <Marca tamano="sm" />
          </a>
          <a
            href="/calenzia"
            className="text-sm font-medium text-bruma transition-colors hover:text-cian"
          >
            ← Volver a Calenzia
          </a>
        </div>
      </header>

      <main className="mx-auto max-w-2xl px-4 py-10 sm:px-6 sm:py-14">
        {enviada ? (
          <div className="anillo-gradiente rounded-3xl p-7 text-center sm:p-10">
            <span className="mx-auto flex h-14 w-14 items-center justify-center rounded-full border border-turquesa/40 bg-turquesa/10 text-2xl text-turquesa">
              ✓
            </span>
            <h1 className="mt-5 text-3xl font-bold text-blanco">
              Recibimos tu solicitud
            </h1>
            <p className="mt-4 text-base leading-relaxed text-bruma">
              Gracias, {enviada.nombre}. Revisaremos los datos de {enviada.negocio} y
              te escribiremos a {enviada.correo} para coordinar tu acceso a la beta
              de Calenzia.
            </p>
            <p className="mt-3 text-sm leading-relaxed text-bruma/70">
              ¿Necesitas hablar con nosotros? Escríbenos a{' '}
              <a href={`mailto:${emailContacto}`} className="text-cian hover:text-turquesa">
                {emailContacto}
              </a>
              .
            </p>
            <div className="mt-8 flex flex-col justify-center gap-3 sm:flex-row">
              <a
                href="/calenzia"
                className="rounded-full bg-gradient-to-r from-violeta via-electrica to-cian px-6 py-3 text-sm font-semibold text-blanco"
              >
                Volver a Calenzia
              </a>
              <a
                href="/"
                className="rounded-full border border-blanco/15 px-6 py-3 text-sm font-semibold text-bruma transition-colors hover:border-cian/50 hover:text-cian"
              >
                Ver el sitio de anayadev
              </a>
            </div>
          </div>
        ) : (
          <>
            <div className="text-center">
              <p className="text-xs font-semibold uppercase tracking-[0.3em] text-cian">
                Beta de Calenzia
              </p>
              <h1 className="mt-3 text-3xl font-bold text-blanco sm:text-4xl">
                Solicitar acceso a la beta
              </h1>
              <p className="mx-auto mt-4 max-w-xl text-sm leading-relaxed text-bruma sm:text-base">
                Estamos abriendo Calenzia a un grupo de negocios de servicios en
                Chile. Cuéntanos un poco de tu negocio y te contactaremos para
                coordinar tu acceso.
              </p>
            </div>

            <form
              onSubmit={enviar}
              className="tarjeta-vidrio mt-8 rounded-3xl p-6 sm:p-8"
              noValidate
            >
              <div
                aria-hidden
                className="absolute -left-[9999px] h-0 w-0 overflow-hidden opacity-0"
              >
                <label>
                  No completar este campo
                  <input
                    tabIndex={-1}
                    autoComplete="off"
                    value={sitioWeb}
                    onChange={(e) => setSitioWeb(e.target.value)}
                  />
                </label>
              </div>

              {error && (
                <p className="mb-5 rounded-xl border border-red-400/30 bg-red-500/10 px-4 py-3 text-sm text-red-300">
                  {error}
                </p>
              )}

              <div className="grid grid-cols-1 gap-5 sm:grid-cols-2">
                <label className="block">
                  <span className="mb-1.5 block text-xs font-semibold uppercase tracking-[0.14em] text-bruma/70">
                    Nombre
                  </span>
                  <input
                    className={entrada}
                    placeholder="Ej. Laura Rojas"
                    autoComplete="name"
                    value={nombre}
                    onChange={(e) => setNombre(e.target.value)}
                    required
                  />
                </label>

                <label className="block">
                  <span className="mb-1.5 block text-xs font-semibold uppercase tracking-[0.14em] text-bruma/70">
                    Negocio
                  </span>
                  <input
                    className={entrada}
                    placeholder="Ej. Peluquería Sol"
                    autoComplete="organization"
                    value={negocio}
                    onChange={(e) => setNegocio(e.target.value)}
                    required
                  />
                </label>

                <label className="block">
                  <span className="mb-1.5 block text-xs font-semibold uppercase tracking-[0.14em] text-bruma/70">
                    Rubro
                  </span>
                  <input
                    className={entrada}
                    placeholder="Peluquería, clínica, centro de estética…"
                    value={rubro}
                    onChange={(e) => setRubro(e.target.value)}
                    required
                  />
                </label>

                <label className="block">
                  <span className="mb-1.5 block text-xs font-semibold uppercase tracking-[0.14em] text-bruma/70">
                    Comuna
                  </span>
                  <input
                    className={entrada}
                    placeholder="Ej. Providencia"
                    value={comuna}
                    onChange={(e) => setComuna(e.target.value)}
                    required
                  />
                </label>

                <label className="block">
                  <span className="mb-1.5 block text-xs font-semibold uppercase tracking-[0.14em] text-bruma/70">
                    Correo
                  </span>
                  <input
                    type="email"
                    className={entrada}
                    placeholder="laura@peluqueriasol.cl"
                    autoComplete="email"
                    value={correo}
                    onChange={(e) => setCorreo(e.target.value)}
                    required
                  />
                </label>

                <label className="block">
                  <span className="mb-1.5 block text-xs font-semibold uppercase tracking-[0.14em] text-bruma/70">
                    Teléfono
                  </span>
                  <input
                    type="tel"
                    className={entrada}
                    placeholder="+56 9 1234 5678"
                    autoComplete="tel"
                    value={telefono}
                    onChange={(e) => setTelefono(e.target.value)}
                    required
                  />
                </label>

                <label className="block">
                  <span className="mb-1.5 block text-xs font-semibold uppercase tracking-[0.14em] text-bruma/70">
                    ¿Cuántas personas atienden?
                  </span>
                  <input
                    type="number"
                    min={1}
                    max={5000}
                    inputMode="numeric"
                    className={entrada}
                    value={personasAtienden}
                    onChange={(e) => setPersonasAtienden(e.target.value)}
                    required
                  />
                </label>

                <label className="flex items-center gap-3 rounded-xl border border-blanco/12 bg-abisal/60 px-4 py-3 sm:mt-6">
                  <input
                    type="checkbox"
                    className="h-5 w-5 accent-[#00d8c8]"
                    checked={usaWhatsapp}
                    onChange={(e) => setUsaWhatsapp(e.target.checked)}
                  />
                  <span className="text-sm text-blanco">Usamos WhatsApp en el negocio</span>
                </label>
              </div>

              <p className="mt-6 text-xs leading-relaxed text-bruma/60">
                Al enviar esta solicitud aceptas que te contactemos por correo o
                teléfono para coordinar tu acceso. Revisa nuestra{' '}
                <a href="/privacidad" className="text-cian hover:text-turquesa">
                  Política de Privacidad
                </a>
                .
              </p>

              <button
                type="submit"
                disabled={enviando}
                className="mt-6 inline-flex w-full items-center justify-center gap-2 rounded-full bg-gradient-to-r from-violeta via-electrica to-cian px-7 py-3.5 text-sm font-semibold text-blanco transition-all hover:shadow-[0_0_30px_-8px_rgba(0,223,240,0.6)] disabled:cursor-not-allowed disabled:opacity-50"
              >
                {enviando ? 'Enviando…' : 'Enviar solicitud'}
                {!enviando && <span aria-hidden>→</span>}
              </button>
            </form>
          </>
        )}

        <p className="mt-8 text-center text-xs text-bruma/60">
          ¿Prefieres escribirnos directo?{' '}
          <a href={`mailto:${emailContacto}`} className="text-cian hover:text-turquesa">
            {emailContacto}
          </a>
        </p>
      </main>
    </div>
  )
}
