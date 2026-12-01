import { Component, lazy, Suspense, useState } from 'react'
import { ChartNoAxesCombined, ShieldCheck } from 'lucide-react'
import { obtenerPredicciones } from '../utils/predicciones'

const Plot = lazy(() => import('react-plotly.js'))
const CLAVES = ['local', 'empate', 'visitante']
const ETIQUETAS = ['Victoria local', 'Empate', 'Victoria visitante']
const COLORES = ['#628ff4', '#d1a14e', '#a58be9']
const MODALIDADES = { futura: 'Futura', historica: 'Histórica', hipotetica: 'Predicción de enfrentamiento' }
const porcentaje = n => `${(n * 100).toFixed(2)}%`

class LimiteGrafica extends Component {
  constructor(props) {
    super(props)
    this.state = { fallo: false }
  }
  static getDerivedStateFromError() { return { fallo: true } }
  render() {
    return this.state.fallo
      ? <p className="text-sm text-app-muted">No se pudo cargar la gráfica. Las probabilidades siguen disponibles en la tarjeta y el informe.</p>
      : this.props.children
  }
}

export default function DashboardPredictivo({ consolidados }) {
  const filas = obtenerPredicciones(consolidados)
  const [indice, setIndice] = useState(0)
  const [grafica, setGrafica] = useState(false)
  const [modo, setModo] = useState('probabilidades')
  if (!filas.length) return null
  const actual = filas[Math.min(indice, filas.length - 1)]
  const p = actual.probabilidades
  const g = actual.goles_esperados
  const mayor = Math.max(...CLAVES.map(k => p[k]))
  const esFuturo = filas.some(f => f.modalidad === 'futura')
  const nombres = filas.map((f, i) => `${i + 1}. ${f.local} vs. ${f.visitante}`)
  const goles = modo === 'goles'
  const series = (goles ? ['local', 'visitante'] : CLAVES).map((k, i) => ({
    type: 'bar', orientation: 'h',
    name: goles ? (i === 0 ? 'Goles esp. local' : 'Goles esp. visitante') : ETIQUETAS[i],
    y: nombres,
    x: filas.map(f => goles ? f.goles_esperados[k] : f.probabilidades[k] * 100),
    marker: { color: goles && i === 1 ? COLORES[2] : COLORES[i] },
    hovertemplate: goles ? '%{x:.2f}<extra>%{fullData.name}</extra>' : '%{x:.2f}%<extra>%{fullData.name}</extra>',
  }))
  return (
    <section className="my-4 min-w-0 rounded-2xl border border-app-border bg-app-bg p-4" aria-label="Dashboard predictivo">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
        <h3 className="flex items-center gap-2 font-semibold"><ChartNoAxesCombined size={19} className="text-app-primary" /> Análisis predictivo</h3>
        <span className="text-xs text-app-muted">{filas.length} encuentro(s) autorizado(s) mostrado(s)</span>
      </div>
      <label className="mb-1 block text-xs text-app-muted">Selecciona un encuentro
        <select className="mt-1 block w-full rounded-lg border border-app-border bg-app-card p-2 text-sm text-app-muted" value={Math.min(indice, filas.length - 1)} onChange={e => setIndice(Number(e.target.value))}>
          {filas.map((f, i) => <option key={i} value={i}>{nombres[i]} · {MODALIDADES[f.modalidad]}</option>)}
        </select>
      </label>
      <div className="mt-4 rounded-xl border border-app-border bg-app-card p-4">
        <p className="text-center text-xs text-app-muted">{MODALIDADES[actual.modalidad]}{actual.fecha_utc ? ` · ${actual.fecha_utc}` : ''}</p>
        <div className="my-4 grid grid-cols-[1fr_auto_1fr] items-center gap-2 text-center text-sm font-semibold">
          <div className="min-w-0 break-words">{actual.local}<p className="text-xs font-normal text-app-muted">Local</p></div><span className="text-xs text-app-muted">VS</span><div className="min-w-0 break-words">{actual.visitante}<p className="text-xs font-normal text-app-muted">Visitante</p></div>
        </div>
        <div className="grid grid-cols-3 gap-2 text-center">
          {CLAVES.map((k, i) => <div key={k}><p className="text-[11px] text-app-muted">{ETIQUETAS[i]}</p><p className="mt-1 text-lg font-bold tabular-nums sm:text-xl" style={{ color: p[k] === mayor ? COLORES[i] : undefined }}>{porcentaje(p[k])}</p>{p[k] === mayor && <p className="text-[10px] text-app-muted">Mayor probabilidad</p>}</div>)}
        </div>
        <div className="my-4 flex h-3 overflow-hidden rounded-full" aria-hidden="true">{CLAVES.map((k, i) => <div key={k} style={{ width: `${p[k] * 100}%`, backgroundColor: COLORES[i] }} />)}</div>
        <div className="flex items-center justify-between gap-2 border-t border-app-border pt-3 text-sm"><span>{g.local.toFixed(2)}</span><span className="text-xs text-app-muted">Goles esperados</span><span>{g.visitante.toFixed(2)}</span></div>
        <p className="mt-3 flex items-center gap-2 text-xs text-app-muted"><ShieldCheck size={16} /> {actual.dictamen === 'aprobado' ? 'Aprobado' : 'Aprobado con observaciones'}</p>
        <details className="mt-3 text-xs text-app-muted"><summary className="cursor-pointer">Modelo y limitaciones del encuentro</summary><p className="mt-2 break-all">{actual.modelo}</p><ul className="mt-2 list-disc space-y-1 pl-4">{(Array.isArray(actual.limitaciones) ? actual.limitaciones : []).filter(l => typeof l === 'string' && l !== 'Resultado pendiente de auditoría predictiva definitiva.').map((l, i) => <li key={i}>{l}</li>)}</ul></details>
      </div>
      <button type="button" onClick={() => setGrafica(v => !v)} className="mt-3 rounded-lg border border-app-border px-3 py-2 text-xs text-app-primary hover:border-app-primary" aria-expanded={grafica}>{grafica ? 'Ocultar gráfica comparativa' : 'Mostrar gráfica comparativa'}</button>
      {grafica && <div className="mt-3 min-w-0">
        <div className="mb-2 flex flex-wrap gap-2">{[['probabilidades', 'Probabilidades 1X2'], ['goles', 'Goles esperados']].map(([valor, titulo]) => <button key={valor} type="button" aria-pressed={modo === valor} onClick={() => setModo(valor)} className={`rounded-lg border border-app-border px-3 py-2 text-xs ${modo === valor ? 'bg-app-primary/20' : 'text-app-muted'}`}>{titulo}</button>)}</div>
        <LimiteGrafica><Suspense fallback={<p className="py-4 text-xs text-app-muted">Cargando gráfica…</p>}><div className="max-h-[750px] overflow-auto"><Plot data={series} layout={{ autosize: true, height: Math.max(300, filas.length * (goles ? 62 : 80) + 100), barmode: 'group', margin: { l: 12, r: 20, t: 12, b: 45 }, paper_bgcolor: 'transparent', plot_bgcolor: 'transparent', font: { color: '#aebfd5', size: 11 }, showlegend: true, legend: { orientation: 'h', y: -0.15 }, xaxis: { rangemode: 'tozero', ...(goles ? {} : { range: [0, 100], ticksuffix: '%' }), gridcolor: '#33435c' }, yaxis: { automargin: true, autorange: 'reversed' } }} config={{ responsive: true, displaylogo: false, displayModeBar: false }} useResizeHandler style={{ width: '100%' }} /></div></Suspense></LimiteGrafica>
      </div>}
      <p className="mt-3 text-xs leading-relaxed text-app-muted">Las probabilidades y los goles esperados no garantizan resultados deportivos. {esFuturo && 'Calendario almacenado: competición no verificada independientemente.'} Consulta el informe completo para conocer la cobertura y las incidencias.</p>
    </section>
  )
}
