import { formatearMontoMoneda } from '../lib/paises'
import type { ContenidoCalenzia as ContenidoCalenziaTipo } from '../lib/tipos'

interface ContenidoCalenziaProps {
  contenido: ContenidoCalenziaTipo
  modoVenta: 'beta' | 'checkout'
}

const MONEDA_CL = {
  moneda: 'CLP',
  simbolo_moneda: '$',
  decimales: 0,
  locale: 'es-CL',
}

function precio(valor: number): string {
  return formatearMontoMoneda(MONEDA_CL, valor)
}

export function ContenidoCalenzia({ contenido, modoVenta }: ContenidoCalenziaProps) {
  const { hero, que_es, asistente, planes, whatsapp, privacidad } = contenido
  const enBeta = modoVenta !== 'checkout'

  return (
    <div className="space-y-0">
      {!hero && que_es && (
        <section id="que-es" className="relative py-12 sm:py-16">
          <div className="mx-auto max-w-4xl px-4 text-center sm:px-6">
            <p className="text-xs font-semibold uppercase tracking-[0.3em] text-cian">
              Calenzia
            </p>
            <h2 className="mt-4 text-3xl font-bold tracking-tight text-blanco sm:text-4xl">
              {que_es.titulo}
            </h2>
            <p className="mx-auto mt-5 max-w-3xl text-base leading-relaxed text-bruma sm:text-lg">
              {que_es.texto}
            </p>
          </div>
        </section>
      )}

      {asistente && (
        <section id="asistente" className="relative py-12 sm:py-16">
          <div className="mx-auto max-w-6xl px-4 sm:px-6">
            <div className="mx-auto max-w-3xl text-center">
              <h2 className="text-3xl font-bold tracking-tight text-blanco sm:text-4xl">
                {asistente.titulo}
              </h2>
              {asistente.introduccion && (
                <p className="mt-4 text-base leading-relaxed text-bruma">
                  {asistente.introduccion}
                </p>
              )}
            </div>
            <div className="mt-10 grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-3">
              {(asistente.items ?? []).map((item, i) => (
                <article key={i} className="tarjeta-vidrio rounded-2xl p-5 sm:p-6">
                  <span className="inline-flex h-8 w-8 items-center justify-center rounded-xl border border-cian/25 bg-cian/10 text-xs font-bold text-cian">
                    {String(i + 1).padStart(2, '0')}
                  </span>
                  <h3 className="mt-4 text-lg font-semibold text-blanco">{item.titulo}</h3>
                  <p className="mt-2 text-sm leading-relaxed text-bruma">{item.texto}</p>
                </article>
              ))}
            </div>
          </div>
        </section>
      )}

      {planes && (
        <section id="planes" className="relative py-12 sm:py-16">
          <div className="mx-auto max-w-6xl px-4 sm:px-6">
            <div className="mx-auto max-w-2xl text-center">
              <h2 className="text-3xl font-bold tracking-tight text-blanco sm:text-4xl">
                {planes.titulo}
              </h2>
              {planes.linea_beta && (
                <p className="mt-3 text-sm font-semibold leading-relaxed text-turquesa sm:text-base">
                  {planes.linea_beta}
                </p>
              )}
              {planes.subtitulo && (
                <p className="mt-4 text-base leading-relaxed text-bruma">{planes.subtitulo}</p>
              )}
            </div>

            <div className="mx-auto mt-10 grid max-w-4xl grid-cols-1 gap-6 md:grid-cols-2">
              {(planes.planes ?? []).map((plan, i) => (
                <article
                  key={plan.codigo || i}
                  className={`relative flex flex-col rounded-2xl p-6 sm:p-8 ${
                    i === 1 ? 'anillo-gradiente' : 'tarjeta-vidrio'
                  }`}
                >
                  <div className="flex items-start justify-between gap-3">
                    <h3 className="text-2xl font-bold text-blanco">{plan.nombre}</h3>
                    {i === 1 && (
                      <span className="shrink-0 rounded-full border border-turquesa/40 bg-turquesa/10 px-3 py-1 text-[11px] font-semibold uppercase tracking-[0.12em] text-turquesa">
                        Más completo
                      </span>
                    )}
                  </div>
                  {plan.descripcion && (
                    <p className="mt-2 text-sm leading-relaxed text-bruma">
                      {plan.descripcion}
                    </p>
                  )}

                  <div className="mt-6">
                    <span className="text-[11px] font-semibold uppercase tracking-[0.18em] text-bruma/60">
                      Precio por persona
                    </span>
                    <div className="mt-1 flex flex-wrap items-baseline gap-x-2 gap-y-1">
                      <span className="text-3xl font-bold texto-gradiente">
                        {precio(plan.precio_clp)}
                      </span>
                      <span className="text-sm text-bruma">
                        /mes
                        {planes.impuestos && (
                          <span className="ml-1 text-xs font-semibold text-bruma/70">
                            {planes.impuestos}
                          </span>
                        )}
                      </span>
                    </div>
                  </div>

                  <div className="mt-6 flex-1">
                    <span className="text-[11px] font-semibold uppercase tracking-[0.18em] text-bruma/60">
                      Cupos incluidos
                    </span>
                    <ul className="mt-3 space-y-2.5">
                      {(plan.cupos ?? []).map((cupo, j) => (
                        <li key={j} className="flex items-start gap-2.5">
                          <span className="mt-0.5 flex h-4 w-4 shrink-0 items-center justify-center rounded-full border border-turquesa/30 bg-turquesa/10 text-[10px] font-bold text-turquesa">
                            ✓
                          </span>
                          <span className="text-sm text-bruma">
                            <span className="font-semibold text-blanco">{cupo.cantidad}</span>{' '}
                            {cupo.etiqueta}
                          </span>
                        </li>
                      ))}
                    </ul>
                  </div>

                  <a
                    href={
                      enBeta
                        ? `/solicitar-acceso?plan=${encodeURIComponent(plan.codigo)}`
                        : `/comprar?plan=${encodeURIComponent(plan.codigo)}`
                    }
                    className="mt-6 inline-flex items-center justify-center gap-2 rounded-full bg-gradient-to-r from-violeta via-electrica to-cian px-5 py-3 text-sm font-semibold text-blanco transition-all hover:shadow-[0_0_30px_-8px_rgba(0,223,240,0.6)]"
                  >
                    {enBeta ? plan.cta_beta : plan.cta_checkout}
                    <span aria-hidden>→</span>
                  </a>
                </article>
              ))}
            </div>

            {planes.nota && (
              <p className="mt-5 text-center text-xs text-bruma/60">{planes.nota}</p>
            )}

            {planes.bolsas && (planes.bolsas.length > 0 || planes.bolsas_titulo) && (
              <div className="tarjeta-vidrio mx-auto mt-8 max-w-4xl rounded-2xl p-6 sm:p-8">
                <div className="max-w-2xl">
                  <h3 className="text-xl font-bold text-blanco">{planes.bolsas_titulo}</h3>
                  {planes.bolsas_nota && (
                    <p className="mt-2 text-sm leading-relaxed text-bruma">
                      {planes.bolsas_nota}
                    </p>
                  )}
                </div>
                <div className="mt-6 grid grid-cols-1 gap-3 sm:grid-cols-2">
                  {(planes.bolsas ?? []).map((bolsa, i) => (
                    <div
                      key={i}
                      className="rounded-xl border border-blanco/8 bg-abisal/60 p-4"
                    >
                      <p className="text-sm font-semibold text-blanco">{bolsa.etiqueta}</p>
                      <div className="mt-3 flex flex-wrap gap-2">
                        {(bolsa.opciones ?? []).map((opcion, j) => (
                          <span
                            key={j}
                            className="rounded-full border border-cian/25 bg-cian/5 px-3 py-1 text-xs text-bruma"
                          >
                            <span className="font-semibold text-cian">{opcion.cantidad}</span> por{' '}
                            <span className="font-semibold text-blanco">
                              {precio(opcion.precio_clp)}
                            </span>
                          </span>
                        ))}
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        </section>
      )}

      {(whatsapp || privacidad) && (
        <section className="relative py-12 sm:py-16">
          <div className="mx-auto grid max-w-5xl grid-cols-1 gap-6 px-4 sm:px-6 md:grid-cols-2">
            {whatsapp && (
              <article className="tarjeta-vidrio rounded-2xl p-6 sm:p-8">
                <p className="text-xs font-semibold uppercase tracking-[0.22em] text-turquesa">
                  WhatsApp
                </p>
                <h2 className="mt-3 text-2xl font-bold text-blanco">{whatsapp.titulo}</h2>
                <p className="mt-3 text-sm leading-relaxed text-bruma">{whatsapp.texto}</p>
              </article>
            )}
            {privacidad && (
              <article className="tarjeta-vidrio rounded-2xl p-6 sm:p-8">
                <p className="text-xs font-semibold uppercase tracking-[0.22em] text-cian">
                  Privacidad
                </p>
                <h2 className="mt-3 text-2xl font-bold text-blanco">{privacidad.titulo}</h2>
                <p className="mt-3 text-sm leading-relaxed text-bruma">{privacidad.texto}</p>
                <div className="mt-5 flex flex-wrap gap-3">
                  {(privacidad.enlaces ?? []).map((enlace, i) => (
                    <a
                      key={i}
                      href={enlace.href}
                      className="rounded-full border border-cian/30 px-4 py-2 text-xs font-semibold text-cian transition-colors hover:border-cian/60 hover:bg-cian/5"
                    >
                      {enlace.texto}
                    </a>
                  ))}
                </div>
              </article>
            )}
          </div>
        </section>
      )}
    </div>
  )
}
