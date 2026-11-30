import {
  BrowserRouter,
  Routes,
  Route,
} from 'react-router-dom'

import MainLayout from './components/layout/MainLayout'
import Dashboard from './pages/Dashboard'
import Asistente from './pages/Asistente'

import { Construction } from 'lucide-react'


function ModuloPendiente({ titulo }) {

  return (

    <div className="flex min-h-[60vh] flex-col
                    items-center justify-center gap-4
                    text-center">

      <Construction
        size={45}
        className="text-app-primary"
      />

      <h2 className="text-2xl font-bold">
        {titulo}
      </h2>

      <p className="text-app-muted">
        Módulo pendiente de implementación.
      </p>

    </div>

  )
}


export default function App() {

  return (

    <BrowserRouter>

      <Routes>

        <Route element={<MainLayout />}>

          <Route index element={<Asistente />} />

          <Route
            path="dashboard"
            element={<Dashboard />}
          />

          <Route
            path="calendario"
            element={<ModuloPendiente titulo="Calendario" />}
          />

          <Route
            path="equipos"
            element={<ModuloPendiente titulo="Equipos" />}
          />

          <Route
            path="jugadores"
            element={<ModuloPendiente titulo="Jugadores" />}
          />

          <Route
            path="comparador"
            element={<ModuloPendiente titulo="Comparador" />}
          />

          <Route
            path="pronosticos"
            element={<ModuloPendiente titulo="Pronósticos" />}
          />

          <Route
            path="modelos"
            element={<ModuloPendiente titulo="Modelos ML" />}
          />

          <Route
            path="asistente"
            element={<Asistente />}
          />

          <Route
            path="metodologia"
            element={<ModuloPendiente titulo="Metodología" />}
          />

          <Route
            path="*"
            element={<ModuloPendiente titulo="Página no encontrada" />}
          />

        </Route>

      </Routes>

    </BrowserRouter>

  )
}