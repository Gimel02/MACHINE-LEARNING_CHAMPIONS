import { useEffect, useState } from 'react'

import {
  Trophy,
  Shield,
  CalendarDays,
  Goal,
  LoaderCircle,
  AlertCircle,
  RefreshCw,
} from 'lucide-react'

import {
  obtenerResumen,
  obtenerEquipos,
} from '../services/api'


const formato = new Intl.NumberFormat('es-MX')


function TarjetaIndicador({
  titulo,
  valor,
  detalle,
  icono: Icono,
}) {

  return (

    <article className="rounded-xl border border-app-border
                        bg-app-card p-5">

      <div className="flex items-center justify-between gap-3">

        <p className="text-sm text-app-muted">
          {titulo}
        </p>

        <div className="rounded-lg bg-app-primary/10 p-2">

          <Icono size={20} className="text-app-primary" />

        </div>

      </div>

      <p className="mt-4 text-3xl font-bold tabular-nums">
        {valor}
      </p>

      <p className="mt-2 text-xs text-app-muted">
        {detalle}
      </p>

    </article>

  )
}


export default function Dashboard() {

  const [estado, setEstado] = useState({
    resumen: null,
    equipos: null,
    error: null,
    cargando: true,
  })

  const [revision, setRevision] = useState(0)


  useEffect(() => {

    let activo = true

    async function cargarDatos() {

      try {

        const [resumen, equipos] = await Promise.all([
          obtenerResumen(),
          obtenerEquipos(),
        ])

        if (!activo) return

        setEstado({
          resumen,
          equipos: equipos.registros,
          error: null,
          cargando: false,
        })

      } catch {

        if (!activo) return

        setEstado({
          resumen: null,
          equipos: null,
          error: 'No fue posible recuperar los datos deportivos.',
          cargando: false,
        })

      }

    }

    cargarDatos()

    return () => {
      activo = false
    }

  }, [revision])


  function actualizar() {

    setEstado(anterior => ({
      ...anterior,
      cargando: true,
      error: null,
    }))

    setRevision(anterior => anterior + 1)

  }


  if (estado.cargando) {

    return (

      <div className="flex min-h-[60vh] items-center
                      justify-center gap-3 text-app-muted">

        <LoaderCircle className="animate-spin" />

        Recuperando información deportiva...

      </div>

    )

  }


  if (estado.error) {

    return (

      <div className="rounded-xl border border-app-danger/30
                      bg-app-danger/5 p-6">

        <div className="flex items-center gap-3 text-app-danger">

          <AlertCircle />

          {estado.error}

        </div>

        <button
          onClick={actualizar}
          className="mt-4 rounded-lg bg-app-card px-4 py-2"
        >
          Reintentar
        </button>

      </div>

    )

  }


  const { resumen, equipos } = estado


  const resultados = [
    {
      nombre: 'Victoria local',
      cantidad: resumen.victorias_local,
      color: 'bg-app-primary',
    },
    {
      nombre: 'Empate',
      cantidad: resumen.empates,
      color: 'bg-app-warning',
    },
    {
      nombre: 'Victoria visitante',
      cantidad: resumen.victorias_visitante,
      color: 'bg-violet-400',
    },
  ]


  return (

    <section className="space-y-7">

      <div className="flex flex-wrap items-center
                      justify-between gap-4">

        <div>

          <p className="mb-2 text-xs font-semibold
                        tracking-widest text-app-primary">
            CHAMPIONS AI / DASHBOARD
          </p>

          <h2 className="text-3xl font-bold lg:text-4xl">
            Panorama deportivo
          </h2>

          <p className="mt-2 text-sm text-app-muted">
            Análisis histórico, estadístico y predictivo.
          </p>

        </div>

        <button
          onClick={actualizar}
          className="flex items-center gap-2 rounded-lg
                     border border-app-border bg-app-card
                     px-4 py-2.5 text-sm hover:bg-white/5"
        >

          <RefreshCw size={15} />

          Actualizar datos

        </button>

      </div>

      <div className="grid grid-cols-1 gap-4
                      sm:grid-cols-2 xl:grid-cols-4">

        <TarjetaIndicador
          titulo="Partidos históricos"
          valor={formato.format(resumen.partidos_historicos)}
          detalle={`${formato.format(resumen.partidos_validados)} validados`}
          icono={Trophy}
        />

        <TarjetaIndicador
          titulo="Equipos"
          valor={formato.format(equipos)}
          detalle="Clubes del histórico disponible"
          icono={Shield}
        />

        <TarjetaIndicador
          titulo="Temporadas"
          valor={resumen.temporadas}
          detalle="Periodos históricos disponibles"
          icono={CalendarDays}
        />

        <TarjetaIndicador
          titulo="Goles reglamentarios"
          valor={formato.format(resumen.goles_reglamentarios)}
          detalle={`${resumen.promedio_goles.toFixed(2)} por partido validado`}
          icono={Goal}
        />

      </div>

      <div className="grid grid-cols-1 gap-5 xl:grid-cols-2">

        <article className="rounded-xl border border-app-border
                            bg-app-card p-6">

          <h3 className="text-lg font-semibold">
            Distribución de resultados
          </h3>

          <p className="mt-1 text-xs text-app-muted">
            Marcadores reglamentarios validados
          </p>

          <div className="mt-7 space-y-6">

            {resultados.map(resultado => {

              const porcentaje = resumen.partidos_validados
                ? resultado.cantidad
                  / resumen.partidos_validados * 100
                : 0

              return (

                <div key={resultado.nombre}>

                  <div className="mb-2 flex justify-between text-sm">

                    <span>{resultado.nombre}</span>

                    <span className="font-semibold">

                      {resultado.cantidad}
                      {' · '}
                      {porcentaje.toFixed(2)}%

                    </span>

                  </div>

                  <div className="h-3 overflow-hidden
                                  rounded-full bg-app-bg">

                    <div
                      className={`h-full rounded-full ${resultado.color}`}
                      style={{ width: `${porcentaje}%` }}
                    />

                  </div>

                </div>

              )

            })}

          </div>

        </article>

        <article className="rounded-xl border border-app-border
                            bg-app-card p-6">

          <h3 className="text-lg font-semibold">
            Calidad de los datos
          </h3>

          <p className="mt-1 text-xs text-app-muted">
            Cobertura del objetivo de clasificación 1X2
          </p>

          <div className="mt-7">

            <p className="text-4xl font-bold text-app-success">

              {(
                resumen.partidos_historicos
                  ? resumen.partidos_validados
                    / resumen.partidos_historicos * 100
                  : 0
              ).toFixed(2)}%

            </p>

            <p className="mt-2 text-sm text-app-muted">
              Partidos elegibles para el objetivo 1X2
            </p>

          </div>

          <div className="mt-6 space-y-4">

            <div className="flex justify-between text-sm">

              <span>Partidos validados</span>

              <span className="text-app-success">
                {formato.format(resumen.partidos_validados)}
              </span>

            </div>

            <div className="flex justify-between text-sm">

              <span>Pendientes de validación</span>

              <span className="text-app-warning">
                {resumen.partidos_pendientes}
              </span>

            </div>

          </div>

        </article>

      </div>

      <footer className="border-t border-app-border
                         pt-4 text-xs text-app-muted">

        Fuente: {resumen.fuente}
        {' · Último partido histórico: '}
        {resumen.ultima_fecha?.slice(0, 10)}
        {' · Verificación independiente de competición pendiente.'}

      </footer>

    </section>

  )
}