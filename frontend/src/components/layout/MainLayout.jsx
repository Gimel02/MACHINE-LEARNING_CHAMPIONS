import { useState } from 'react'
import { Outlet } from 'react-router-dom'

import Sidebar from './Sidebar'
import Header from './Header'


export default function MainLayout() {

  const [menuAbierto, setMenuAbierto] = useState(false)

  return (

    <div className="min-h-screen bg-app-bg">

      <Sidebar
        abierta={menuAbierto}
        cerrar={() => setMenuAbierto(false)}
      />

      <div className="min-h-screen lg:ml-64">

        <Header
          abrirMenu={() => setMenuAbierto(true)}
        />

        <main className="mx-auto max-w-[1800px] p-5 lg:p-8">

          <Outlet />

        </main>

      </div>

    </div>

  )
}