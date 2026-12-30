const ZONA_HORARIA = 'America/Santiago'

/**
 * Normaliza una fecha ISO del API a un Date UTC.
 *
 * SQLite/Pydantic devuelven los `DateTime` sin zona (`YYYY-MM-DDTHH:MM:SS`),
 * pero el backend los guarda en UTC. Si el string no trae `Z` ni offset, se
 * interpreta como UTC; si ya trae zona, se respeta.
 */
function parsearFechaUtc(valor: string): Date {
  const limpio = valor.trim()
  const conT = limpio.includes(' ') && !limpio.includes('T') ? limpio.replace(' ', 'T') : limpio
  const conZona = /(?:Z|[+-]\d{2}:?\d{2})$/i.test(conT) ? conT : `${conT}Z`
  return new Date(conZona)
}

/** Formatea una fecha del API en hora de Chile (America/Santiago). */
export function formatearFechaHora(valor: string | null | undefined): string {
  if (!valor) return '—'
  const fecha = parsearFechaUtc(valor)
  if (Number.isNaN(fecha.getTime())) return valor
  return new Intl.DateTimeFormat('es-CL', {
    timeZone: ZONA_HORARIA,
    day: '2-digit',
    month: 'short',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
    hourCycle: 'h23',
  }).format(fecha)
}
