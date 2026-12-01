// CONSULTAS_NATURALES_V2
// DASHBOARD_DINAMICO_V2

import DashboardPredictivo from './DashboardPredictivo'
import DashboardJugadores from './DashboardJugadores'
import DashboardApi from './DashboardApi'

import {
  Database,
  ShieldCheck,
  AlertTriangle,
  Network,
  Code2,
  Users,
} from 'lucide-react'

const lista = valor => Array.isArray(valor) ? valor : []

const objeto = valor =>
  valor !== null &&
  typeof valor === 'object' &&
  !Array.isArray(valor)

const etiqueta = texto =>
  String(texto).replaceAll('_', ' ')

function mostrar(valor) {
  if (valor === null || valor === undefined) return 'No disponible'
  if (typeof valor === 'boolean') return valor ? 'Sí' : 'No'
  if (typeof valor === 'number') {
    return Number.isFinite(valor)
      ? valor.toLocaleString('es-MX', {
          maximumFractionDigits: 6
        })
      : 'No disponible'
  }
  if (typeof valor === 'object') return JSON.stringify(valor)
  return String(valor)
}

export function dashboardValido(dashboard) {
  return (
    dashboard?.version === 1 &&
    objeto(dashboard.paneles) &&
    [
      'predictivos',
      'historicos',
      'api',
      'jugadores_predictivos',
      'jugadores_historicos',
      'no_supervisados',
      'programador',
    ].every(k => Array.isArray(dashboard.paneles[k]))
  )
}

function Panel({ titulo, icono: Icono, experimental, children }) {
  return (
    <section
      className="my-4 min-w-0 rounded-2xl border
                 border-app-border bg-app-bg p-4"
      aria-label={titulo}
    >
      <header className="mb-4 flex flex-wrap items-center gap-3">
        <div className="rounded-xl bg-app-primary/10 p-3">
          <Icono size={22} className="text-app-primary" />
        </div>

        <div className="flex-1">
          <h3 className="font-semibold">{titulo}</h3>
          <p className={`text-xs ${
            experimental
              ? 'text-app-warning'
              : 'text-app-success'
          }`}>
            {experimental
              ? 'Experimental - No autorizado para producción'
              : 'Evidencia histórica auditada'}
          </p>
        </div>
      </header>

      {children}

      {experimental && (
        <p className="mt-4 flex items-start gap-2
                      text-xs leading-relaxed text-app-warning">
          <AlertTriangle size={16} className="shrink-0" />
          Estos resultados no modifican las probabilidades 1X2
          ni constituyen una predicción deportiva autorizada.
        </p>
      )}
    </section>
  )
}

function DetalleEvidencia({ datos, titulo = 'Evidencia estructurada' }) {
  return (
    <details className="mt-4 border-t border-app-border pt-3">
      <summary className="cursor-pointer text-xs text-app-muted">
        {titulo}
      </summary>
      <pre className="mt-3 max-h-96 overflow-auto rounded-xl
                      bg-app-card p-3 text-xs">
        {JSON.stringify(datos, null, 2)}
      </pre>
    </details>
  )
}

function Indicadores({ datos }) {
  if (!objeto(datos)) return null

  const campos = Object.entries(datos).filter(
    ([, valor]) =>
      valor !== null &&
      ['string', 'number', 'boolean'].includes(typeof valor)
  )

  if (!campos.length) return null

  return (
    <div className="grid gap-3 sm:grid-cols-2">
      {campos.map(([clave, valor]) => (
        <div
          key={clave}
          className="min-w-0 rounded-xl border
                     border-app-border bg-app-card p-3"
        >
          <p className="mb-1 text-xs capitalize text-app-muted">
            {etiqueta(clave)}
          </p>

          <p className="break-words text-sm font-semibold">
            {mostrar(valor)}
          </p>
        </div>
      ))}
    </div>
  )
}

function Tabla({ filas }) {
  const registros = lista(filas).filter(objeto)

  if (!registros.length) return null

  const columnas = [...new Set(
    registros.flatMap(fila => Object.keys(fila))
  )].filter(clave =>
    registros.some(fila =>
      fila[clave] !== null &&
      ['number', 'string', 'boolean'].includes(
        typeof fila[clave]
      )
    )
  )

  if (!columnas.length) return null

  return (
    <div className="my-3 max-h-96 overflow-auto
                    rounded-xl border border-app-border">
      <table className="w-full border-collapse text-left text-xs">
        <thead className="sticky top-0 bg-app-card">
          <tr>
            {columnas.map(columna => (
              <th
                key={columna}
                scope="col"
                className="whitespace-nowrap px-3 py-3 capitalize"
              >
                {etiqueta(columna)}
              </th>
            ))}
          </tr>
        </thead>

        <tbody>
          {registros.map((fila, i) => (
            <tr
              key={i}
              className="border-t border-app-border"
            >
              {columnas.map(columna => (
                <td
                  key={columna}
                  className="whitespace-nowrap px-3 py-2"
                >
                  {mostrar(fila[columna])}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}


function HistoricoEquipos({ datos }) {

  const grupos = new Map()

  for (const a of lista(datos?.afirmaciones_verificadas)) {

    for (const v of lista(a?.datos_verificados)) {

      if (
        v?.comparacion?.verificable !== true ||
        v?.comparacion?.coincide !== true ||
        !Number.isFinite(v.valor_calculado)
      ) continue

      const equipo = v.equipo?.nombre_referencia

      if (!equipo) continue

      const clave = JSON.stringify([
        v.equipo?.team_id,
        v.temporada,
        v.condicion,
        v.fecha_corte
      ])

      if (!grupos.has(clave)) {
        grupos.set(clave, {
          equipo,
          temporada: v.temporada,
          condicion: v.condicion,
          corte: v.fecha_corte,
          metricas: {}
        })
      }

      grupos.get(clave).metricas[v.metrica] =
        v.valor_calculado
    }
  }

  const etiquetas = {
    partidos_evaluables: 'Partidos evaluables',
    partidos_registrados: 'Partidos registrados',
    victorias: 'Victorias',
    empates: 'Empates',
    derrotas: 'Derrotas',
    goles_favor: 'Goles a favor',
    goles_contra: 'Goles en contra',
    diferencia_goles: 'Diferencia de goles',
    porcentaje_victorias: 'Porcentaje de victorias',
    promedio_goles_favor: 'Promedio de goles a favor',
    promedio_goles_contra: 'Promedio de goles en contra'
  }

  const colores = [
    ['victorias', '#38d9a9'],
    ['empates', '#e9bc70'],
    ['derrotas', '#f87171']
  ]

  if (!grupos.size) return null

  return (
    <Panel titulo="Rendimiento histórico" icono={Database}>

      {[...grupos.values()].map((g, i) => {

        const m = g.metricas

        const completo = colores.every(
          ([k]) => Number.isFinite(m[k]) && m[k] >= 0
        )

        const total = completo
          ? colores.reduce((s, [k]) => s + m[k], 0)
          : 0

        return (
          <div key={i}
               className="mb-4 space-y-4 rounded-xl
                          border border-app-border bg-app-card p-4">

            <div>
              <h4 className="text-xl font-bold">{g.equipo}</h4>
              <p className="text-xs text-app-muted">
                {Number.isInteger(g.temporada)
                  ? `${g.temporada}-${g.temporada + 1}`
                  : mostrar(g.temporada)}
                {' | '}{mostrar(g.condicion)}
              </p>
            </div>

            <div className="grid grid-cols-3 gap-2 text-center">

              {colores.filter(([k]) =>
                Number.isFinite(m[k])
              ).map(([k, color]) => (
                <div key={k}>
                  <p className="text-xs text-app-muted">
                    {etiquetas[k]}
                  </p>
                  <p className="mt-1 text-2xl font-bold"
                     style={{ color }}>
                    {mostrar(m[k])}
                  </p>
                </div>
              ))}

            </div>

            {total > 0 && (
              <div className="flex h-3 overflow-hidden rounded-full">
                {colores.map(([k, color]) => (
                  <div key={k}
                       title={`${etiquetas[k]}: ${m[k]}`}
                       style={{
                         width: `${m[k] / total * 100}%`,
                         backgroundColor: color
                       }}
                  />
                ))}
              </div>
            )}

            <div className="grid grid-cols-2 gap-3">

              {Object.entries(etiquetas)
                .filter(([k]) =>
                  !colores.some(([c]) => c === k) &&
                  Number.isFinite(m[k])
                )
                .map(([k, titulo]) => (
                  <div key={k}
                       className="rounded-xl border
                                  border-app-border bg-app-bg p-3">

                    <p className="text-xs text-app-muted">
                      {titulo}
                    </p>

                    <p className="mt-1 text-xl font-bold">
                      {k === 'porcentaje_victorias'
                        ? `${m[k].toFixed(2)}%`
                        : mostrar(m[k])}
                    </p>

                  </div>
              ))}

            </div>

            <p className="flex items-center gap-2
                          text-xs text-app-success">
              <ShieldCheck size={16} />
              Datos verificados mediante auditoria independiente
            </p>

            <p className="text-xs text-app-muted">
              Corte de datos: {mostrar(g.corte)}
            </p>

          </div>
        )
      })}

      {lista(datos?.limitaciones).length > 0 && (
        <details className="my-3 text-xs text-app-muted">
          <summary className="cursor-pointer">
            Alcance y limitaciones
          </summary>
          {datos.limitaciones.map((v, i) => (
            <p key={i} className="mt-2">{mostrar(v)}</p>
          ))}
        </details>
      )}

      <DetalleEvidencia datos={datos} />

    </Panel>
  )
}

function HistoricoJugadores({ datos }) {
  const resultados = lista(datos?.resultados)
  const auditorias = lista(datos?.auditorias)

  if (
    !resultados.length ||
    resultados.length !== auditorias.length ||
    !auditorias.every(a => a?.autorizado === true)
  ) return null

  return (
    <Panel titulo="Estadísticas históricas de jugadores" icono={Users}>
      <p className="mb-3 text-sm text-app-muted">
        Resultados comprobados mediante auditoría independiente.
      </p>

      {resultados.map((resultado, i) => (
        <div
          key={i}
          className="mb-4 rounded-xl border
                     border-app-border p-3"
        >
          <p className="mb-3 flex items-center gap-2
                        text-xs text-app-success">
            <ShieldCheck size={15} />
            Resultado auditado {i + 1}
          </p>

          <Indicadores datos={resultado} />

          {Object.entries(resultado || {})
            .filter(([, valor]) => Array.isArray(valor))
            .map(([clave, valor]) => (
              <div key={clave} className="mt-3">
                <p className="text-xs capitalize text-app-muted">
                  {etiqueta(clave)}
                </p>
                <Tabla filas={valor} />
              </div>
            ))
          }
        </div>
      ))}

      <DetalleEvidencia datos={datos} titulo="Resultados y auditorías" />
    </Panel>
  )
}


function NoSupervisado({ datos }) {

  if (
    datos?.estado !== 'EVALUADO' ||
    datos?.produccion_autorizada !== false ||
    datos?.modifica_probabilidades_1x2 !== false
  ) return null

  const esPerfil = datos.perfil_id != null

  const perfil = lista(datos.evidencia_train).find(
    p => p.perfil_id === datos.perfil_id
  )

  const detectores = lista(datos.detectores)

  const porcentaje = n =>
    Number.isFinite(n)
      ? `${(n * 100).toFixed(2)}%`
      : 'No disponible'

  const tasas = [
    ['Victorias', 'victorias_historicas_promedio', '#38d9a9'],
    ['Empates', 'empates_historicos_promedio', '#e9bc70'],
    ['Derrotas', 'derrotas_historicas_promedio', '#f87171']
  ]

  return (
    <Panel
      titulo={esPerfil
        ? 'Perfil de rendimiento deportivo'
        : 'Detección de comportamientos atípicos'}
      icono={Network}
      experimental
    >


      {datos.observacion_historica && (
        <div className="mb-4 rounded-xl border
                        border-app-border bg-app-card p-4">

          <p className="text-lg font-bold">
            {datos.observacion_historica.equipo}
          </p>

          <p className="mt-1 text-xs text-app-muted">
            Observación histórica:
            {' '}
            {datos.observacion_historica.fecha_utc?.slice(0, 10)}
            {' (UTC)'}
          </p>

          <p className="mt-2 text-xs text-app-muted">
            Evaluación del conjunto Test.
            No representa necesariamente el rendimiento actual.
          </p>

        </div>
      )}

      {esPerfil ? (


        <div className="space-y-4">

          <div className="rounded-xl border
                          border-app-border bg-app-card p-4">

            <p className="text-xs text-app-muted">
              {datos.algoritmo} | Perfil {datos.perfil_id}
            </p>

            <h4 className="mt-2 text-xl font-bold">
              {datos.nombre_perfil}
            </h4>

            <div className="my-5 flex flex-wrap
                            items-center justify-center gap-5">

              <div className="relative grid h-32 w-32
                              place-items-center">

                <svg viewBox="0 0 120 120"
                     className="absolute inset-0 h-full w-full">

                  <circle cx="60" cy="60" r="51"
                          stroke="#263650"
                          strokeWidth="9"
                          fill="none" />

                  {Number.isFinite(datos.confianza_maxima) &&
                   datos.confianza_maxima >= 0 &&
                   datos.confianza_maxima <= 1 && (
                    <circle cx="60" cy="60" r="51"
                            stroke="#628ff4"
                            strokeWidth="9"
                            fill="none"
                            pathLength="100"
                            strokeDasharray={
                              `${datos.confianza_maxima * 100} 100`
                            }
                            transform="rotate(-90 60 60)" />
                  )}

                </svg>

                <div className="z-10 text-center">
                  <p className="text-xl font-bold">
                    {Number.isFinite(datos.confianza_maxima) ? `${(datos.confianza_maxima * 100).toFixed(4)}%` : 'N/D'}
                  </p>
                  <p className="text-[10px] text-app-muted">
                    Pertenencia
                  </p>
                </div>

              </div>

              <div>
                <p className="font-semibold">
                  {datos.asignacion_incierta === false
                    ? 'Asignación definida'
                    : datos.asignacion_incierta === true
                      ? 'Asignación incierta'
                      : 'Incertidumbre no disponible'}
                </p>
                <p className="mt-1 text-xs text-app-muted">
                  {mostrar(datos.elegibilidad?.historial_valido)}
                  {' observaciones históricas válidas'}
                </p>
              </div>

            </div>

            {Object.entries(
              datos.probabilidades_pertenencia || {}
            ).filter(([, p]) =>
              Number.isFinite(p) && p >= 0 && p <= 1
            ).map(([id, p]) => (
              <div key={id} className="mb-3">

                <div className="mb-1 flex justify-between text-xs">
                  <span>Perfil {id}</span>
                  <strong>{`${(p * 100).toFixed(4)}%`}</strong>
                </div>

                <div className="h-2 overflow-hidden
                                rounded-full bg-app-bg">
                  <div className="h-full rounded-full bg-app-primary"
                       style={{ width: `${p * 100}%` }} />
                </div>

              </div>
            ))}

          </div>

          {perfil && (
            <div className="space-y-4">

              <h4 className="font-semibold">
                Características promedio del grupo
              </h4>

              <div className="flex h-3 overflow-hidden rounded-full">

                {tasas.map(([titulo, k, color]) =>
                  Number.isFinite(perfil[k]) &&
                  perfil[k] >= 0 && perfil[k] <= 1 && (
                    <div key={k}
                         title={titulo}
                         style={{
                           width: `${perfil[k] * 100}%`,
                           backgroundColor: color
                         }}
                    />
                  )
                )}

              </div>

              <div className="grid grid-cols-3 gap-2 text-center">

                {tasas.map(([titulo, k, color]) => (
                  <div key={k}>
                    <p className="text-xs text-app-muted">{titulo}</p>
                    <p className="font-bold" style={{ color }}>
                      {porcentaje(perfil[k])}
                    </p>
                  </div>
                ))}

              </div>

              <div className="grid grid-cols-3 gap-2 text-center">

                {[
                  ['Goles a favor', 'goles_favor_promedio'],
                  ['Goles en contra', 'goles_contra_promedio'],
                  ['Balance', 'diferencia_goles_promedio']
                ].map(([titulo, k]) => (
                  <div key={k}
                       className="rounded-xl border
                                  border-app-border p-3">

                    <p className="text-xs text-app-muted">{titulo}</p>

                    <p className="mt-1 text-lg font-bold">
                      {Number.isFinite(perfil[k])
                        ? perfil[k].toFixed(2)
                        : 'N/D'}
                    </p>

                  </div>
                ))}

              </div>

              <p className="text-xs text-app-muted">
                Promedios del grupo de entrenamiento,
                no probabilidades del próximo partido.
              </p>

            </div>
          )}

          {lista(datos.alertas_evaluacion)
            .filter(a => a.activada === true)
            .map((a, i) => (
              <p key={i}
                 className="flex gap-2 text-xs text-app-warning">
                <AlertTriangle size={15} />
                {a.alerta}
              </p>
            ))}

        </div>

      ) : (

        <div className="space-y-4">

          <div className="rounded-xl border border-app-border
                          bg-app-card p-5 text-center">

            <h4 className="text-lg font-bold">
              {datos.concordancia_individual || 'Resultado no disponible'}
            </h4>

            <p className="mt-2 text-3xl font-bold text-app-primary">
              {mostrar(datos.detectores_que_senalan)}
              {' / '}
              {detectores.length}
            </p>

            <p className="text-xs text-app-muted">
              Detectores que identifican atipicidad
            </p>

          </div>

          {detectores.map((d, i) => {

            const valor = d.puntuacion_atipicidad
            const umbral = d.umbral_congelado

            const escalaValida =
              Number.isFinite(valor) &&
              Number.isFinite(umbral) &&
              valor >= 0 &&
              umbral > 0

            const maximo = escalaValida
              ? Math.max(valor, umbral) * 1.25
              : 1

            return (
              <div key={i}
                   className="space-y-3 rounded-xl border
                              border-app-border bg-app-card p-4">

                <div className="flex flex-wrap justify-between gap-2">

                  <h4 className="font-semibold">{d.algoritmo}</h4>

                  <span className={
                    d.es_atipico === true
                      ? 'text-xs text-app-warning'
                      : 'text-xs text-app-muted'
                  }>
                    {d.es_atipico === true
                      ? 'Atipicidad detectada'
                      : d.es_atipico === false
                        ? 'Sin atipicidad detectada'
                        : 'Estado no disponible'}
                  </span>

                </div>

                {escalaValida && (

                  <div className="relative h-3 rounded-full bg-app-bg">

                    <div className="h-full rounded-full"
                         style={{
                           width: `${valor / maximo * 100}%`,
                           backgroundColor: d.es_atipico
                             ? '#f87171'
                             : '#38d9a9'
                         }} />

                    <div className="absolute -top-1 h-5
                                    border-l-2 border-amber-400"
                         style={{
                           left: `${umbral / maximo * 100}%`
                         }} />

                  </div>
                )}

                <div className="flex justify-between
                                gap-2 text-xs text-app-muted">

                  <span>Valor: {mostrar(valor)}</span>

                  <span>Umbral: {mostrar(umbral)}</span>

                </div>

                <p className="text-xs text-app-muted">
                  Percentil de calibración:
                  {' '}{porcentaje(d.percentil_calibracion)}
                </p>

              </div>
            )
          })}

        </div>
      )}

      <p className="mt-4 text-xs text-app-muted">
        {datos.advertencia}
      </p>

      <DetalleEvidencia datos={datos}
                         titulo="Modelo y evidencia científica" />

    </Panel>
  )
}

function Programador({ datos }) {
  const resultado = datos?.resultado
  const plan = datos?.plan
  const metadatos = datos?.metadatos

  if (
    resultado?.codigo_ejecutado !== true ||
    resultado?.autorizado !== false ||
    resultado?.exactitud_auditada !== false
  ) return null

  const valor = resultado.resultado

  return (
    <Panel titulo="Programador analítico" icono={Code2} experimental>
      <div className="rounded-xl border
                      border-app-border bg-app-card p-4">
        <p className="mb-2 text-xs text-app-muted">
          Resultado de ejecución controlada
        </p>

        {typeof valor === 'number' ? (
          <p className="text-3xl font-bold text-app-primary">
            {mostrar(valor)}
          </p>
        ) : Array.isArray(valor) ? (
          <Tabla filas={valor} />
        ) : (
          <p className="break-words text-sm">
            {mostrar(valor)}
          </p>
        )}
      </div>

      <div className="mt-3">
        <Indicadores datos={metadatos} />
      </div>

      {typeof plan?.codigo === 'string' && (
        <details className="mt-4">
          <summary className="cursor-pointer text-sm text-app-primary">
            Ver código Python generado
          </summary>
          <pre className="mt-3 overflow-auto rounded-xl
                          bg-app-card p-3 text-xs">
            <code>{plan.codigo}</code>
          </pre>
        </details>
      )}

      <p className="mt-3 text-xs text-app-muted">
        Código ejecutado mediante el intérprete restringido.
        La exactitud del cálculo no está auditada automáticamente.
      </p>

      <DetalleEvidencia datos={datos} />
    </Panel>
  )
}

export default function DashboardDinamico({ mensaje }) {
  const dashboard = mensaje.dashboard

  if (!dashboardValido(dashboard)) {
    return (
      <>
        <DashboardPredictivo
          consolidados={mensaje.consolidadosPredictivos}
        />
        <DashboardJugadores
          resultado={mensaje.resultadoPredictivoJugadores}
        />
        <DashboardApi resultado={mensaje.resultadoApi} />
      </>
    )
  }

  const paneles = dashboard.paneles

  const predicciones = lista(paneles.predictivos)
    .map(p => p?.datos)
    .filter(objeto)

  const clave = (p, i) => `${p?.tarea_id || 'panel'}-${i}`

  return (
    <div className="min-w-0">
      {mensaje.supervision?.modelo && (
        <div className="mb-3 flex flex-wrap items-center gap-2
                        text-xs text-app-muted">
          <span className="rounded-md bg-app-primary/10
                           px-2 py-1 text-app-primary">
            {mensaje.supervision.modelo}
          </span>

          {mensaje.memoriaReutilizada && (
            <span className="text-app-success">
              Evidencia recuperada de memoria
            </span>
          )}
        </div>
      )}

      {predicciones.length > 0 && (
        <DashboardPredictivo consolidados={predicciones} />
      )}

      {paneles.historicos.map((p, i) => (
        <HistoricoEquipos
          key={clave(p, i)}
          datos={p.datos}
        />
      ))}

      {paneles.api.map((p, i) => (
        <DashboardApi
          key={clave(p, i)}
          resultado={p.datos}
        />
      ))}

      {paneles.jugadores_predictivos.map((p, i) =>
        p.estado === 'experimental' && (
          <DashboardJugadores
            key={clave(p, i)}
            resultado={p.datos}
          />
        )
      )}

      {paneles.jugadores_historicos.map((p, i) => (
        <HistoricoJugadores
          key={clave(p, i)}
          datos={p.datos}
        />
      ))}

      {paneles.no_supervisados.map((p, i) =>
        p.estado === 'experimental' && (
          <NoSupervisado
            key={clave(p, i)}
            datos={p.datos}
          />
        )
      )}

      {paneles.programador.map((p, i) =>
        p.estado === 'experimental' && (
          <Programador
            key={clave(p, i)}
            datos={p.datos}
          />
        )
      )}

      {lista(dashboard.incidencias).length > 0 && (
        <div className="my-3 rounded-xl border
                        border-app-warning/30 p-3
                        text-xs text-app-warning">
          <p className="mb-2 font-semibold">
            Incidencias de consolidación
          </p>

          {dashboard.incidencias.map((incidencia, i) => (
            <p key={i}>
              {incidencia.tarea_id}: {incidencia.motivo}
            </p>
          ))}
        </div>
      )}

      {lista(dashboard.tareas).length > 0 && (
        <details className="my-3 rounded-xl border
                            border-app-border p-3">
          <summary className="cursor-pointer text-xs text-app-muted">
            Especialistas ejecutados
          </summary>
          <Tabla filas={dashboard.tareas} />
        </details>
      )}
    </div>
  )
}
