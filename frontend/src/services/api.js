import axios from 'axios'

// ============================================================
// CLIENTE HTTP CENTRALIZADO
// ============================================================

const api = axios.create({
  baseURL: '/api',
  timeout: 35000,
  headers: {
    Accept: 'application/json',
  },
})

// ============================================================
// ESTADO DE LOS SERVICIOS
// ============================================================

export const obtenerEstadoBackend = async () => {
  const { data } = await api.get('/health')
  return data
}

export const obtenerEstadoDuckDB = async () => {
  const { data } = await api.get('/database/health')
  return data
}

export const obtenerEstadoBallDontLie = async () => {
  const { data } = await api.get('/balldontlie/health')
  return data
}

// ============================================================
// INFORMACIÓN DEPORTIVA
// ============================================================

export const obtenerResumen = async () => {
  const { data } = await api.get('/deportivo/resumen')
  return data
}

export const obtenerTemporadas = async () => {
  const { data } = await api.get('/deportivo/temporadas')
  return data
}

export const obtenerEquipos = async (temporada = null) => {
  const { data } = await api.get('/deportivo/equipos', {
    params: { temporada },
  })

  return data
}

export const obtenerPartidos = async (filtros = {}) => {
  const { data } = await api.get('/deportivo/partidos', {
    params: filtros,
  })

  return data
}

export const obtenerRendimientoEquipo = async (equipoId) => {
  const { data } = await api.get(
    `/deportivo/equipos/${equipoId}/rendimiento`
  )

  return data
}

// ============================================================
// CALENDARIO EXTERNO
// ============================================================

export const obtenerCalendario = async (
  fechaInicio,
  fechaFin,
  cursor = null
) => {
  const { data } = await api.get('/balldontlie/partidos', {
    params: {
      fecha_inicio: fechaInicio,
      fecha_fin: fechaFin,
      per_page: 100,
      cursor,
    },
  })

  return data
}

export default api