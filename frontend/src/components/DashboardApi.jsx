import { useState } from 'react'
import {
  Globe,
  Database,
  Clock,
  BarChart3,
  AlertTriangle
} from 'lucide-react'

export default function DashboardApi({ resultado }) {

  const [mostrarGrafica, setMostrarGrafica] = useState(false)
  const [busqueda, setBusqueda] = useState('')

  if (
    !resultado ||
    resultado.fuente !== 'BALLDONTLIE API' ||
    !Array.isArray(resultado.columnas) ||
    !Array.isArray(resultado.filas)
  ) {
    return null
  }

  const columnas = resultado.columnas

  const filas = resultado.filas.filter(
    fila => Array.isArray(fila) &&
    fila.length === columnas.length
  )

  const visibles = filas.filter(fila =>
    fila.some(valor =>
      String(valor ?? '')
        .toLowerCase()
        .includes(busqueda.toLowerCase())
    )
  )

  const indicePuntos = columnas.indexOf('PTS')
  const indiceEquipo = columnas.indexOf('Equipo')

  const permiteGrafica =
    indicePuntos >= 0 &&
    indiceEquipo >= 0

  const maxPuntos = permiteGrafica
    ? Math.max(
        1,
        ...filas.map(
          fila => Number(fila[indicePuntos]) || 0
        )
      )
    : 1

  const fecha = new Date(resultado.consulta_utc)

  const fechaTexto = Number.isNaN(fecha.getTime())
    ? resultado.consulta_utc
    : fecha.toLocaleString('es-MX')

  function mostrarValor(valor) {

    if (valor === null || valor === undefined) {
      return '—'
    }

    if (typeof valor === 'object') {
      return JSON.stringify(valor)
    }

    return String(valor)
  }

  return (

    <div className="my-4 w-full min-w-0 rounded-2xl
                    border border-app-border bg-app-bg p-4">

      {/* ENCABEZADO */}

      <div className="mb-4 flex flex-wrap items-center
                      justify-between gap-3">

        <div className="flex items-center gap-3">

          <div className="rounded-xl bg-emerald-500/15 p-3">
            <Globe
              size={24}
              className="text-emerald-400"
            />
          </div>

          <div>

            <h3 className="font-bold">
              {resultado.titulo}
            </h3>

            <p className="text-xs text-app-muted">
              BALLDONTLIE · UEFA Champions League
            </p>

          </div>

        </div>

        <span className="rounded-full bg-emerald-500/15
                         px-3 py-1 text-xs text-emerald-400">

          {resultado.desde_cache
            ? 'Caché temporal'
            : 'Consulta directa API'}

        </span>

      </div>

      {/* INDICADORES */}

      <div className="mb-4 grid gap-3 sm:grid-cols-3">

        <div className="rounded-xl border
                        border-app-border p-3">

          <Database
            size={17}
            className="mb-2 text-app-primary"
          />

          <p className="text-xs text-app-muted">
            Registros
          </p>

          <p className="text-2xl font-bold">
            {filas.length}
          </p>

        </div>

        <div className="rounded-xl border
                        border-app-border p-3">

          <Globe
            size={17}
            className="mb-2 text-app-primary"
          />

          <p className="text-xs text-app-muted">
            Paginación
          </p>

          <p className="font-semibold">

            {resultado.consulta_completa
              ? 'Completa'
              : 'Parcial'}

          </p>

        </div>

        <div className="rounded-xl border
                        border-app-border p-3">

          <Clock
            size={17}
            className="mb-2 text-app-primary"
          />

          <p className="text-xs text-app-muted">
            Fecha de recuperación
          </p>

          <p className="text-xs font-semibold">
            {fechaTexto}
          </p>

        </div>

      </div>

      {/* CONTROLES */}

      <div className="mb-3 flex flex-wrap gap-2">

        <input
          type="search"
          value={busqueda}
          onChange={e => setBusqueda(e.target.value)}
          placeholder="Buscar en los resultados..."
          className="min-w-0 flex-1 rounded-lg border
                     border-app-border bg-app-card
                     px-3 py-2 text-sm outline-none"
        />

        {permiteGrafica && (

          <button
            type="button"
            onClick={() =>
              setMostrarGrafica(!mostrarGrafica)
            }
            className="flex items-center gap-2 rounded-lg
                       bg-app-primary/15 px-3 py-2
                       text-xs text-app-primary"
          >

            <BarChart3 size={16} />

            {mostrarGrafica
              ? 'Ver tabla'
              : 'Ver gráfica'}

          </button>

        )}

      </div>

      {/* GRAFICA DE CLASIFICACION */}

      {mostrarGrafica && permiteGrafica ? (

        <div className="max-h-[500px] space-y-3
                        overflow-y-auto rounded-xl
                        border border-app-border p-3">

          {visibles.map((fila, i) => (

            <div key={i}>

              <div className="mb-1 flex justify-between
                              gap-3 text-xs">

                <span>
                  {fila[indiceEquipo]}
                </span>

                <strong>
                  {fila[indicePuntos]} pts
                </strong>

              </div>

              <div className="h-3 rounded-full bg-app-card">

                <div
                  className="h-3 rounded-full
                             bg-app-primary transition-all"
                  style={{
                    width: `${
                      Math.max(
                        0,
                        Number(fila[indicePuntos]) || 0
                      ) / maxPuntos * 100
                    }%`
                  }}
                />

              </div>

            </div>

          ))}

        </div>

      ) : (

        /* TABLA DINAMICA */

        <div className="max-h-[480px] overflow-auto
                        rounded-xl border border-app-border">

          <table className="w-full border-collapse
                            text-left text-xs">

            <thead className="sticky top-0 bg-app-card">

              <tr>

                {columnas.map((columna, i) => (

                  <th
                    key={i}
                    scope="col"
                    className="whitespace-nowrap
                               px-3 py-3 font-semibold"
                  >
                    {columna}
                  </th>

                ))}

              </tr>

            </thead>

            <tbody>

              {visibles.map((fila, i) => (

                <tr
                  key={i}
                  className="border-t border-app-border
                             hover:bg-app-primary/5"
                >

                  {fila.map((valor, j) => (

                    <td
                      key={j}
                      className="whitespace-nowrap
                                 px-3 py-3 tabular-nums"
                    >
                      {mostrarValor(valor)}
                    </td>

                  ))}

                </tr>

              ))}

            </tbody>

          </table>

        </div>

      )}

      {visibles.length === 0 && (

        <p className="py-4 text-center
                      text-sm text-app-muted">

          No hay registros disponibles para mostrar.

        </p>

      )}

      {/* ADVERTENCIAS */}

      {resultado.advertencias?.length > 0 && (

        <div className="mt-3 rounded-lg
                        bg-amber-500/10 p-3
                        text-xs text-amber-400">

          {resultado.advertencias.map((aviso, i) => (

            <div key={i} className="flex gap-2">

              <AlertTriangle size={15} />

              <span>{aviso}</span>

            </div>

          ))}

        </div>

      )}

      {/* TRAZABILIDAD */}

      <details className="mt-4 border-t
                          border-app-border pt-3">

        <summary className="cursor-pointer
                            text-xs text-app-muted">

          Información técnica de la consulta

        </summary>

        <div className="mt-3 space-y-2 text-xs">

          <p>
            Endpoint: {resultado.endpoint}
          </p>

          <p>
            Recuperación UTC: {resultado.consulta_utc}
          </p>

          <pre className="overflow-auto rounded-lg
                          bg-app-card p-3">

            {JSON.stringify(resultado.filtros, null, 2)}

          </pre>

        </div>

      </details>

    </div>

  )
}