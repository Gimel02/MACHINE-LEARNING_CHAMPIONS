import { useEffect, useState } from 'react'

import {
  Menu,
  Database,
  Activity,
} from 'lucide-react'

import {
  obtenerEstadoBackend,
  obtenerEstadoDuckDB,
} from '../../services/api'


export default function Header({ abrirMenu }) {

  const [estado, setEstado] = useState({
    backend: null,
    duckdb: null,
  })

  useEffect(() => {

    let activo = true

    async function verificarServicios() {

      const resultados = await Promise.allSettled([
        obtenerEstadoBackend(),
        obtenerEstadoDuckDB(),
      ])

      if (!activo) return

      setEstado({
        backend:
          resultados[0].status === 'fulfilled'
          && resultados[0].value.estado === 'ok',

        duckdb:
          resultados[1].status === 'fulfilled'
          && resultados[1].value.estado === 'ok',
      })

    }

    verificarServicios()

    const intervalo = setInterval(
      verificarServicios,
      60000
    )

    return () => {
      activo = false
      clearInterval(intervalo)
    }

  }, [])


  function indicador(valor) {

    if (valor === null) {
      return 'bg-app-warning'
    }

    return valor
      ? 'bg-app-success'
      : 'bg-app-danger'

  }


  return (

    <header className="sticky top-0 z-30 flex min-h-18
                       items-center justify-between gap-4
                       border-b border-app-border
                       bg-app-bg/90 px-5 backdrop-blur-md
                       lg:px-8">

      <div className="flex items-center gap-3">

        <button
          onClick={abrirMenu}
          aria-label="Abrir menú"
          className="rounded-lg p-2 hover:bg-white/5 lg:hidden"
        >
          <Menu size={23} />
        </button>

        <div>
          <p className="text-sm font-semibold">
            UEFA Champions League
          </p>

          <p className="text-xs text-app-muted">
            Plataforma de análisis deportivo
          </p>
        </div>

      </div>

      <div className="flex items-center gap-4">

        <div className="hidden items-center gap-2
                        text-xs text-app-muted sm:flex">

          <Activity size={15} />

          FastAPI

          <span
            className={`h-2 w-2 rounded-full
                        ${indicador(estado.backend)}`}
          />

        </div>

        <div className="flex items-center gap-2
                        text-xs text-app-muted">

          <Database size={15} />

          DuckDB

          <span
            className={`h-2 w-2 rounded-full
                        ${indicador(estado.duckdb)}`}
          />

        </div>

      </div>

    </header>
  )
}