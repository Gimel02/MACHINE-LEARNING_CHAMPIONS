import { useEffect, useRef, useState } from 'react'
import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
// DASHBOARD_DINAMICO_V1
import DashboardDinamico, { dashboardValido } from '../components/DashboardDinamico'
import { enriquecerMensaje } from '../utils/predicciones'

import {
  BrainCircuit,
  Send,
  Plus,
  User,
  LoaderCircle,
  AlertCircle,
  MessageSquare,
  Database,
  ChartNoAxesCombined,
  ChevronDown,
  ShieldCheck,
} from 'lucide-react'

import {
  consultarAgente,
  recuperarSesionAgente,
} from '../services/api'


const CLAVE_SESION = 'champions_ai_sesion'

const PREGUNTAS_SUGERIDAS = [
  {
    icono: Database,
    titulo: 'Clasificacion actual - API',
    pregunta: 'Consulta en la API la clasificacion actual de la Champions League.',
  },
  {
    icono: Database,
    titulo: 'Jugadores - API',
    pregunta: 'Consulta en la API informacion de Harry Kane.',
  },
  {
    icono: Database,
    titulo: 'Consulta histórica',
    pregunta: '¿Cuántos partidos ganó Barcelona en la temporada 2025-2026?',
  },
  {
    icono: ChartNoAxesCombined,
    titulo: 'Rendimiento deportivo',
    pregunta: '¿Cuál fue el rendimiento del Arsenal en la temporada 2025-2026?',
  },
]


// Renderiza texto del agente sin habilitar HTML arbitrario.
function RespuestaMarkdown({ contenido }) {
  return (
    <div className="min-w-0 break-words text-sm leading-relaxed">
      <ReactMarkdown
        remarkPlugins={[remarkGfm]}
        skipHtml
        components={{
          p: ({ children }) => <p className="mb-3 whitespace-pre-line last:mb-0">{children}</p>,
          h1: ({ children }) => <h2 className="mb-3 mt-5 text-xl font-bold">{children}</h2>,
          h2: ({ children }) => <h3 className="mb-2 mt-4 text-lg font-semibold">{children}</h3>,
          h3: ({ children }) => <h4 className="mb-2 mt-4 font-semibold">{children}</h4>,
          ul: ({ children }) => <ul className="mb-3 list-disc space-y-1 pl-5">{children}</ul>,
          ol: ({ children }) => <ol className="mb-3 list-decimal space-y-1 pl-5">{children}</ol>,
          table: ({ children }) => (
            <div className="my-4 max-w-full overflow-x-auto rounded-xl border border-app-border">
              <table className="w-full border-collapse text-left text-xs md:text-sm">{children}</table>
            </div>
          ),
          thead: ({ children }) => <thead className="bg-app-primary/15">{children}</thead>,
          tr: ({ children }) => <tr className="border-b border-app-border last:border-b-0">{children}</tr>,
          th: ({ children, style }) => <th scope="col" style={style} className="whitespace-nowrap px-3 py-3 font-semibold">{children}</th>,
          td: ({ children, style }) => <td style={style} className="min-w-[5rem] px-3 py-2 align-top tabular-nums">{children}</td>,
          pre: ({ children }) => <pre className="my-3 overflow-x-auto rounded-lg bg-app-bg p-3 text-xs">{children}</pre>,
          code: ({ children, className }) => <code className={className || 'rounded bg-app-bg px-1 py-0.5 text-xs'}>{children}</code>,
          blockquote: ({ children }) => <blockquote className="my-3 border-l-2 border-app-primary pl-3 text-app-muted">{children}</blockquote>,
          a: ({ children, href }) => <a href={href} target="_blank" rel="noopener noreferrer" className="text-app-primary underline">{children}</a>,
          img: ({ alt }) => <span className="text-app-muted">{alt || 'Imagen omitida'}</span>,
          hr: () => <hr className="my-4 border-app-border" />,
        }}
      >
        {contenido}
      </ReactMarkdown>
    </div>
  )
}



// RESPUESTAS_NATURALES_V1

const NOMBRES_HERRAMIENTAS = {
  predictor_1x2: 'Pron\u00f3stico del encuentro',
  historico: 'An\u00e1lisis hist\u00f3rico',
  historico_jugadores: 'Estad\u00edsticas de jugadores',
  predictor_jugadores: 'Rendimiento individual',
  no_supervisado: 'Patrones deportivos',
  programador: 'An\u00e1lisis personalizado',
  memoria: 'Contexto de la conversaci\u00f3n',
  calendario: 'Calendario de partidos',
  clasificacion: 'Clasificaci\u00f3n',
  plantillas: 'Plantillas de equipos',
  ficha_jugador: 'Informaci\u00f3n del jugador'
}

function prepararRespuesta(mensaje) {

  let texto = String(mensaje.content || '')

  if (mensaje.estado === 'fuera_alcance') {
    return 'Estoy especializado en el an\u00e1lisis de la UEFA Champions League. Puedo ayudarte con pron\u00f3sticos, estad\u00edsticas, resultados hist\u00f3ricos y rendimiento deportivo.'
  }

  texto = texto.replace(
    /^##[ \t]+([a-z][a-z0-9_]*)[ \t]*$/gm,
    (linea, nombre) =>
      NOMBRES_HERRAMIENTAS[nombre]
        ? `## ${NOMBRES_HERRAMIENTAS[nombre]}`
        : linea
  )

  texto = texto.replace(
    /^Estado:[ \t]*respuesta_generada[ \t]*$/gm,
    ''
  )

  const estados = {
    experimental: 'Resultado experimental.',
    parcial: 'Informaci\u00f3n parcial disponible.',
    aclarar: 'Necesito precisar la consulta.',
    bloqueado: 'No fue posible validar el resultado.',
    sin_datos: 'No hay datos suficientes.',
    pendiente_auditoria: 'Resultado pendiente de auditor\u00eda.'
  }

  texto = texto.replace(
    /^Estado:[ \t]*([a-z_]+)[ \t]*$/gm,
    (linea, estado) => estados[estado] || linea
  )

  return texto.trim()
}

function RespuestaPresentada({ mensaje }) {

  const texto = prepararRespuesta(mensaje)

  const paneles = mensaje.dashboard?.paneles

  const tieneNS = Array.isArray(paneles?.no_supervisados) &&
    paneles.no_supervisados.length > 0

  const tieneProgramador = Array.isArray(paneles?.programador) &&
    paneles.programador.length > 0

  // Solo omitir JSON de la vista principal cuando el dashboard
  // correspondiente contiene la evidencia estructurada.

  const bloques = texto.split(
    /(```(?:json|python)[ \t]*\r?\n[\s\S]*?```)/gi
  )

  return (
    <div className="min-w-0">

      {bloques.map((bloque, i) => {

        const esJson = /^```json/i.test(bloque)

        const esPython = /^```python/i.test(bloque)

        if (
          (esJson && (tieneNS || tieneProgramador)) ||
          (esPython && tieneProgramador)
        ) {

          return (
            <details key={i}
                     className="my-3 rounded-xl border
                                border-app-border p-3">

              <summary className="cursor-pointer
                                  text-xs text-app-muted">
                {esPython
                  ? 'Ver c\u00f3digo generado'
                  : 'Ver resultado estructurado'}
              </summary>

              <RespuestaMarkdown contenido={bloque} />

            </details>
          )
        }

        return (
          <RespuestaMarkdown key={i} contenido={bloque} />
        )
      })}

    </div>
  )
}


export default function Asistente() {

  const [mensajes, setMensajes] = useState([])
  const [pregunta, setPregunta] = useState('')

  const [sesionId, setSesionId] = useState(
    () => localStorage.getItem(CLAVE_SESION)
  )

  const [procesando, setProcesando] = useState(false)
  const [recuperando, setRecuperando] = useState(true)
  const [error, setError] = useState('')

  const finalChat = useRef(null)
  const entrada = useRef(null)
  const ocupado = useRef(false)


  // ==========================================================
  // RECUPERAR HISTORIAL AL ABRIR LA PÁGINA
  // ==========================================================

  useEffect(() => {

    let activo = true

    const recuperar = async () => {

      const idGuardado = localStorage.getItem(CLAVE_SESION)

      try {

        if (idGuardado) {

          const datos = await recuperarSesionAgente(idGuardado)

          if (activo) {
            setMensajes(datos.mensajes || [])
            setSesionId(datos.session_id)
          }

        }

      } catch {

        if (activo) {
          setError(
            'No fue posible recuperar la conversación anterior. ' +
            'Puedes iniciar una conversación nueva.'
          )
        }

      } finally {

        if (activo) {
          setRecuperando(false)
        }

      }

    }

    recuperar()

    return () => {
      activo = false
    }

  }, [])


  // ==========================================================
  // DESPLAZAMIENTO AUTOMÁTICO
  // ==========================================================

  useEffect(() => {

    finalChat.current?.scrollIntoView({
      behavior: 'smooth',
    })

  }, [mensajes, procesando])


  // ==========================================================
  // NUEVA CONVERSACIÓN
  // ==========================================================

  const nuevaConversacion = () => {

    if (ocupado.current || recuperando) return

    localStorage.removeItem(CLAVE_SESION)

    setSesionId(null)
    setMensajes([])
    setPregunta('')
    setError('')

    entrada.current?.focus()

  }


  // ==========================================================
  // ENVIAR PREGUNTA AL AGENTE REAL
  // ==========================================================

  const enviarPregunta = async (texto = pregunta) => {

    const contenido = texto.trim()

    if (
      !contenido ||
      contenido.length > 4000 ||
      ocupado.current ||
      recuperando
    ) return

    ocupado.current = true

    setError('')
    setPregunta('')
    setProcesando(true)

    const mensajeUsuario = {
      role: 'user',
      content: contenido,
      fecha: new Date().toISOString(),
    }

    setMensajes(
      anteriores => [...anteriores, mensajeUsuario]
    )

    try {

      const resultado = await consultarAgente(
        contenido,
        sesionId
      )

      if (resultado.sesion_id) {

        setSesionId(resultado.sesion_id)

        localStorage.setItem(
          CLAVE_SESION,
          resultado.sesion_id
        )

      }

      if (!resultado.respuesta) {
        throw new Error('El motor no devolvió una respuesta.')
      }

      const mensajeAgente = {
        role: 'assistant',
        content: resultado.respuesta,
        fecha: new Date().toISOString(),
        estado: resultado.estado,
        consultaResuelta: resultado.consulta_resuelta,
        traza: resultado.traza_langgraph || [],
        dashboard: resultado.dashboard,
        motorDinamico: resultado.motor_dinamico === true,
        memoriaReutilizada: resultado.memoria_reutilizada === true,
        referenciaMemoria: resultado.referencia_memoria_dinamica,
        supervision: resultado.supervision,
      }

      setMensajes(
        anteriores => [...anteriores, mensajeAgente]
      )

      // El POST actual puede omitir consolidados. Recuperar únicamente
      // el turno persistido, sin volver a ejecutar la consulta.
      if (resultado.sesion_id && !dashboardValido(resultado.dashboard)) {
        try {
          const historial = await recuperarSesionAgente(resultado.sesion_id)
          const enriquecido = enriquecerMensaje(
            mensajeAgente, historial, contenido, resultado.sesion_id
          )
          if (enriquecido) {
            setMensajes(anteriores => anteriores.map(m =>
              m === mensajeAgente ? enriquecido : m
            ))
          }
        } catch {
          // El texto ya se recibió: conservarlo incluso si falla el GET.
          setMensajes(anteriores => anteriores.map(m =>
            m === mensajeAgente ? { ...m, dashboardPendiente: true } : m
          ))
        }
      }

    } catch (err) {

      const detalle = err.response?.data?.detail

      const mensajeError =
        typeof detalle === 'string'
          ? detalle
          : err.code === 'ECONNABORTED'
            ? 'El agente excedió el tiempo de espera.'
            : 'No fue posible completar la consulta.'

      setError(
        mensajeError +
        ' La pregunta podría haberse procesado; revisa el historial ' +
        'antes de volver a enviarla.'
      )

    } finally {

      ocupado.current = false
      setProcesando(false)
      entrada.current?.focus()

    }

  }


  // ==========================================================
  // ENVÍO MEDIANTE TECLADO
  // ==========================================================

  const manejarTeclado = (evento) => {

    if (
      evento.key === 'Enter' &&
      !evento.shiftKey &&
      !evento.nativeEvent.isComposing
    ) {

      evento.preventDefault()
      enviarPregunta()

    }

  }


  // ==========================================================
  // INTERFAZ CONVERSACIONAL
  // ==========================================================

  return (

    <section className="mx-auto flex min-h-[75vh] max-w-5xl flex-col">

      {/* ENCABEZADO */}

      <header className="mb-6 flex flex-wrap items-center
                         justify-between gap-4">

        <div className="flex items-center gap-4">

          <div className="rounded-2xl bg-app-primary/15 p-4">

            <BrainCircuit
              size={30}
              className="text-app-primary"
            />

          </div>

          <div>

            <h2 className="text-2xl font-bold">
              Asistente inteligente
            </h2>

            <p className="mt-1 text-sm text-app-muted">
              Análisis deportivo mediante inteligencia artificial
            </p>

          </div>

        </div>

        <button
          type="button"
          onClick={nuevaConversacion}
          disabled={procesando || recuperando}
          className="flex items-center gap-2 rounded-xl
                     border border-app-border bg-app-card
                     px-4 py-3 text-sm hover:border-app-primary
                     disabled:opacity-40"
        >

          <Plus size={18} />

          Nueva conversación

        </button>

      </header>


      {/* ÁREA DE CONVERSACIÓN */}

      <div className="flex-1 rounded-2xl border
                      border-app-border bg-app-sidebar">

        <div className="min-h-[45vh] space-y-6 p-4 md:p-7">

          {recuperando && (

            <div className="flex items-center justify-center
                            gap-3 py-16 text-app-muted">

              <LoaderCircle
                className="animate-spin"
                size={22}
              />

              Recuperando conversación...

            </div>

          )}

          {!recuperando && mensajes.length === 0 && (

            <div className="mx-auto max-w-2xl py-12 text-center">

              <div className="mx-auto mb-5 w-fit
                              rounded-3xl bg-app-primary/15 p-6">

                <BrainCircuit
                  size={48}
                  className="text-app-primary"
                />

              </div>

              <h3 className="text-3xl font-bold">
                ¿Qué quieres descubrir?
              </h3>

              <p className="mx-auto mt-3 max-w-lg
                            text-sm leading-relaxed text-app-muted">

                Consulta estadísticas, analiza equipos y explora
                los datos históricos de nuestro proyecto.

              </p>

              <div className="mt-8 grid gap-3 sm:grid-cols-2">

                {PREGUNTAS_SUGERIDAS.map(
                  ({ icono: Icono, titulo, pregunta: ejemplo }) => (

                    <button
                      key={titulo}
                      onClick={() => enviarPregunta(ejemplo)}
                      disabled={procesando}
                      className="rounded-xl border border-app-border
                                 bg-app-card p-4 text-left
                                 transition-colors
                                 hover:border-app-primary"
                    >

                      <Icono
                        size={22}
                        className="mb-3 text-app-primary"
                      />

                      <h4 className="text-sm font-semibold">
                        {titulo}
                      </h4>

                      <p className="mt-2 text-xs leading-relaxed
                                    text-app-muted">
                        {ejemplo}
                      </p>

                    </button>

                  )
                )}

              </div>

            </div>

          )}


          {/* MENSAJES */}

          {mensajes.map((mensaje, indice) => (

            <div
              key={indice}
              className={`flex items-start gap-3 ${
                mensaje.role === 'user'
                  ? 'justify-end'
                  : 'justify-start'
              }`}
            >

              {mensaje.role !== 'user' && (

                <div className="shrink-0 rounded-xl
                                bg-app-primary/15 p-2.5">

                  <BrainCircuit
                    size={21}
                    className="text-app-primary"
                  />

                </div>

              )}

              <div
                className={`min-w-0 max-w-[85%] rounded-2xl px-4 py-3
                            md:max-w-[90%] ${
                  mensaje.role === 'user'
                    ? 'bg-app-primary/20'
                    : 'border border-app-border bg-app-card'
                }`}
              >

                <p className="mb-2 text-xs font-semibold
                              text-app-muted">

                  {mensaje.role === 'user'
                    ? 'Tú'
                    : 'Champions AI'}

                </p>

                {mensaje.role === 'user' ? (
                  <p className="whitespace-pre-wrap break-words text-sm leading-relaxed">
                    {mensaje.content}
                  </p>
                ) : (
                  <>
                    <RespuestaPresentada mensaje={mensaje} />
                    <DashboardDinamico mensaje={mensaje} />
                    {mensaje.dashboardPendiente && (
                      <p className="mt-3 text-xs text-app-muted">No se pudieron recuperar los datos visuales. Recarga el historial para volver a intentarlo.</p>
                    )}
                  </>
                )}


                {/* TRAZA REAL DE LANGGRAPH */}

                {mensaje.traza?.length > 0 && (

                  <details className="mt-4 border-t
                                      border-app-border pt-3">

                    <summary className="flex cursor-pointer
                                        items-center gap-2
                                        text-xs text-app-muted">

                      <ShieldCheck size={15} />

                      Proceso del agente

                      <ChevronDown size={14} />

                    </summary>

                    <div className="mt-3 flex flex-wrap gap-2">

                      {mensaje.traza.map((nodo, posicion) => (

                        <span
                          key={`${nodo}-${posicion}`}
                          className="rounded-md bg-app-primary/10
                                     px-2 py-1 text-xs
                                     text-app-primary"
                        >
                          {nodo}
                        </span>

                      ))}

                    </div>

                    {mensaje.consultaResuelta && (

                      <p className="mt-3 text-xs text-app-muted">

                        Consulta interpretada:
                        {' '}
                        {mensaje.consultaResuelta}

                      </p>

                    )}

                  </details>

                )}

              </div>

              {mensaje.role === 'user' && (

                <div className="shrink-0 rounded-xl
                                bg-app-card p-2.5">

                  <User size={21} />

                </div>

              )}

            </div>

          ))}


          {/* INDICADOR DE PROCESAMIENTO */}

          {procesando && (

            <div className="flex items-center gap-3
                            text-sm text-app-muted">

              <LoaderCircle
                size={22}
                className="animate-spin text-app-primary"
              />

              El agente está procesando tu consulta...

            </div>

          )}


          {/* ERRORES */}

          {error && (

            <div
              role="alert"
              className="flex items-start gap-3 rounded-xl
                         border border-app-danger/30
                         bg-app-danger/10 p-4
                         text-sm text-app-danger"
            >

              <AlertCircle
                size={20}
                className="shrink-0"
              />

              {error}

            </div>

          )}

          <div ref={finalChat} />

        </div>


        {/* CAJA DE TEXTO */}

        <form
          onSubmit={evento => {
            evento.preventDefault()
            enviarPregunta()
          }}
          className="border-t border-app-border p-4 md:p-6"
        >

          <div className="flex items-end gap-3 rounded-xl
                          border border-app-border bg-app-bg p-3
                          focus-within:border-app-primary">

            <textarea
              ref={entrada}
              value={pregunta}
              onChange={evento => setPregunta(evento.target.value)}
              onKeyDown={manejarTeclado}
              maxLength={4000}
              rows={2}
              disabled={procesando || recuperando}
              placeholder="Escribe tu pregunta sobre fútbol..."
              aria-label="Pregunta para Champions AI"
              className="w-full resize-none bg-transparent p-2
                         text-sm outline-none
                         placeholder:text-app-muted"
            />

            <button
              type="submit"
              aria-label="Enviar pregunta"
              disabled={
                procesando ||
                recuperando ||
                !pregunta.trim()
              }
              className="rounded-xl bg-app-primary p-3
                         text-white transition-opacity
                         hover:opacity-80 disabled:opacity-30"
            >

              {procesando
                ? <LoaderCircle size={20} className="animate-spin" />
                : <Send size={20} />}

            </button>

          </div>

          <div className="mt-3 flex flex-wrap items-center
                          justify-between gap-2 text-xs
                          text-app-muted">

            <span className="flex items-center gap-1">

              <MessageSquare size={13} />

              Motor científico · LangGraph

            </span>

            <span>
              {pregunta.length}/4000
            </span>

          </div>

        </form>

      </div>

      <p className="mt-4 text-center text-xs text-app-muted">

        Las respuestas dependen de la cobertura, calidad y
        disponibilidad de los datos científicos.

      </p>

    </section>

  )

}
