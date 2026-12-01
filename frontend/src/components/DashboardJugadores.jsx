import { useState } from 'react'
import { ChartNoAxesCombined, Info } from 'lucide-react'

export default function DashboardJugadores({ resultado }) {

  const [seleccion, setSeleccion] = useState('')
  const [mostrarGrafica, setMostrarGrafica] = useState(false)

  const filas = Array.isArray(resultado?.resultados)
    ? resultado.resultados.filter(fila =>
        fila &&
        typeof fila.jugador === 'string' &&
        typeof fila.equipo === 'string' &&
        Number.isFinite(fila.probabilidad_marcar_condicional) &&
        fila.probabilidad_marcar_condicional >= 0 &&
        fila.probabilidad_marcar_condicional <= 1 &&
        Number.isFinite(fila.goles_esperados_condicional) &&
        fila.goles_esperados_condicional >= 0 &&
        Number.isInteger(fila.prev_matches) &&
        fila.prev_matches >= 0
      )
    : []

  if (!filas.length) return null

  const jugador = filas.find(
    f => String(f.player) === seleccion
  ) || filas[0]

  const porcentaje =
    jugador.probabilidad_marcar_condicional * 100

  const comparativa = [...filas].sort(
    (a, b) =>
      b.probabilidad_marcar_condicional -
      a.probabilidad_marcar_condicional
  )

  return (
    <section className="mb-5 space-y-4 rounded-2xl border
                        border-app-border bg-app-bg p-4">

      <header className="flex flex-wrap items-center
                         justify-between gap-3">

        <div className="flex items-center gap-2">
          <ChartNoAxesCombined
            size={22}
            className="text-app-primary"
          />

          <h3 className="font-bold">
            Análisis predictivo individual
          </h3>
        </div>

        <span className="rounded-lg bg-amber-500/10
                         px-3 py-1 text-xs text-amber-400">
          Experimental
        </span>

      </header>

      {filas.length > 1 && (
        <div>
          <label className="text-xs text-app-muted">
            Selecciona un jugador
          </label>

          <select
            value={String(jugador.player)}
            onChange={e => setSeleccion(e.target.value)}
            className="mt-2 w-full rounded-xl border
                       border-app-border bg-app-card p-3
                       text-sm"
          >
            {filas.map(f => (
              <option
                key={f.player}
                value={String(f.player)}
              >
                {f.jugador} - {f.equipo}
              </option>
            ))}
          </select>
        </div>
      )}

      <div className="space-y-5 rounded-xl border
                      border-app-border bg-app-card p-5">

        <div className="text-center">

          <h4 className="text-xl font-bold">
            {jugador.jugador}
          </h4>

          <p className="mt-1 text-sm text-app-muted">
            {jugador.equipo}
          </p>

          <p className="text-xs text-app-muted">
            Último equipo registrado
          </p>

        </div>

        <div className="grid gap-4 text-center sm:grid-cols-3">

          <div>
            <p className="text-xs text-app-muted">
              Probabilidad de marcar
            </p>

            <p className="mt-2 text-2xl font-bold
                          text-app-primary">
              {porcentaje.toFixed(2)}%
            </p>
          </div>

          <div>
            <p className="text-xs text-app-muted">
              Goles esperados
            </p>

            <p className="mt-2 text-2xl font-bold">
              {jugador.goles_esperados_condicional.toFixed(3)}
            </p>
          </div>

          <div>
            <p className="text-xs text-app-muted">
              Partidos previos
            </p>

            <p className="mt-2 text-2xl font-bold">
              {jugador.prev_matches}
            </p>
          </div>

        </div>

        <div className="flex h-3 overflow-hidden rounded-full">

          <div
            className="bg-blue-500"
            style={{ width: `${porcentaje}%` }}
          />

          <div
            className="bg-slate-600"
            style={{ width: `${100 - porcentaje}%` }}
          />

        </div>

        <div className="flex justify-between text-xs
                        text-app-muted">

          <span>
            Marca: {porcentaje.toFixed(2)}%
          </span>

          <span>
            No marca: {(100 - porcentaje).toFixed(2)}%
          </span>

        </div>

        <details className="border-t border-app-border pt-3">

          <summary className="cursor-pointer text-sm
                              text-app-muted">
            Modelo y limitaciones
          </summary>

          <div className="mt-3 space-y-2 text-xs
                          leading-relaxed text-app-muted">

            <p>
              Modelo de probabilidad:
              {' '}
              {resultado.modelo_probabilidad}
            </p>

            <p>
              Modelo de conteo:
              {' '}
              {resultado.modelo_conteo}
            </p>

            <p>
              Corte de referencia: {resultado.corte}
            </p>

            {Array.isArray(resultado.limitaciones) &&
              resultado.limitaciones.map((texto, i) => (
                <p key={i}>{texto}</p>
              ))}

          </div>

        </details>

      </div>

      {filas.length > 1 && (
        <>

          <button
            type="button"
            onClick={() => setMostrarGrafica(v => !v)}
            className="rounded-xl border border-app-border
                       px-4 py-2 text-sm text-app-primary
                       hover:border-app-primary"
          >
            {mostrarGrafica
              ? 'Ocultar gráfica comparativa'
              : 'Mostrar gráfica comparativa'}
          </button>

          {mostrarGrafica && (
            <div className="space-y-4 rounded-xl border
                            border-app-border bg-app-card p-4">

              <h4 className="text-sm font-semibold">
                Comparativa de probabilidad de marcar
              </h4>

              {comparativa.map(f => {

                const valor =
                  f.probabilidad_marcar_condicional * 100

                return (
                  <div key={f.player} className="space-y-1">

                    <div className="flex justify-between
                                    gap-2 text-xs">

                      <span>{f.jugador}</span>

                      <span className="font-semibold">
                        {valor.toFixed(2)}%
                      </span>

                    </div>

                    <p className="text-xs text-app-muted">
                      {f.equipo}
                    </p>

                    <div className="h-3 overflow-hidden
                                    rounded-full bg-app-bg">

                      <div
                        className="h-full rounded-full
                                   bg-app-primary"
                        style={{ width: `${valor}%` }}
                      />

                    </div>

                  </div>
                )
              })}

            </div>
          )}

        </>
      )}

      <div className="flex items-start gap-2 text-xs
                      leading-relaxed text-app-muted">

        <Info size={16} className="shrink-0" />

        <p>
          Estimaciones experimentales condicionadas a la
          participación del jugador. No incorporan rival,
          lesiones ni alineaciones confirmadas.
          No autorizadas para producción.
        </p>

      </div>

    </section>
  )
}