import { NavLink } from 'react-router-dom'

import {
  Trophy,
  LayoutDashboard,
  CalendarDays,
  Shield,
  Users,
  ChartNoAxesCombined,
  Target,
  BrainCircuit,
  MessageSquare,
  BookOpen,
  X,
} from 'lucide-react'


const navegacion = [
  {
    grupo: 'EXPLORACIÓN DEPORTIVA',
    opciones: [
      { nombre: 'Dashboard', ruta: '/', icono: LayoutDashboard },
      { nombre: 'Calendario', ruta: '/calendario', icono: CalendarDays },
      { nombre: 'Equipos', ruta: '/equipos', icono: Shield },
      { nombre: 'Jugadores', ruta: '/jugadores', icono: Users },
      { nombre: 'Comparador', ruta: '/comparador', icono: ChartNoAxesCombined },
    ],
  },
  {
    grupo: 'INTELIGENCIA ARTIFICIAL',
    opciones: [
      { nombre: 'Pronósticos', ruta: '/pronosticos', icono: Target },
      { nombre: 'Modelos ML', ruta: '/modelos', icono: BrainCircuit },
      { nombre: 'Asistente IA', ruta: '/asistente', icono: MessageSquare },
    ],
  },
  {
    grupo: 'INVESTIGACIÓN',
    opciones: [
      { nombre: 'Metodología', ruta: '/metodologia', icono: BookOpen },
    ],
  },
]


export default function Sidebar({ abierta, cerrar }) {

  return (
    <>
      {abierta && (
        <button
          aria-label="Cerrar menú"
          onClick={cerrar}
          className="fixed inset-0 z-40 bg-black/60 lg:hidden"
        />
      )}

      <aside
        className={`
          fixed inset-y-0 left-0 z-50
          flex w-64 flex-col
          border-r border-app-border
          bg-app-sidebar
          transition-transform duration-200
          lg:translate-x-0
          ${abierta ? 'translate-x-0' : '-translate-x-full'}
        `}
      >

        <div className="flex items-center gap-3 px-5 py-7">

          <div className="rounded-xl bg-app-primary/15 p-3">
            <Trophy className="text-app-primary" size={25} />
          </div>

          <div className="flex-1">
            <h1 className="text-lg font-bold tracking-wide">
              CHAMPIONS AI
            </h1>

            <p className="text-[10px] tracking-wider text-app-muted">
              FOOTBALL INTELLIGENCE
            </p>
          </div>

          <button
            onClick={cerrar}
            aria-label="Cerrar menú"
            className="lg:hidden"
          >
            <X size={18} />
          </button>

        </div>

        <nav className="flex-1 overflow-y-auto px-4 py-2">

          {navegacion.map(({ grupo, opciones }) => (

            <div key={grupo} className="mb-8">

              <p className="mb-3 px-3 text-[10px] font-semibold
                            tracking-widest text-app-muted">
                {grupo}
              </p>

              <div className="space-y-1">

                {opciones.map(({ nombre, ruta, icono: Icono }) => (

                  <NavLink
                    key={ruta}
                    to={ruta}
                    end={ruta === '/'}
                    onClick={cerrar}
                    className={({ isActive }) => `
                      flex items-center gap-3
                      rounded-lg px-3 py-3 text-sm
                      transition-colors
                      ${isActive
                        ? 'bg-app-primary/15 text-app-primary font-semibold'
                        : 'text-app-muted hover:bg-white/5 hover:text-white'
                      }
                    `}
                  >

                    <Icono size={18} />

                    {nombre}

                  </NavLink>

                ))}

              </div>

            </div>

          ))}

        </nav>

        <div className="border-t border-app-border p-5">

          <p className="text-xs font-medium">
            CHAMPIONS AI · v0.1
          </p>

          <p className="mt-1 text-[11px] text-app-muted">
            Análisis de Datos y Machine Learning
          </p>

        </div>

      </aside>
    </>
  )
}