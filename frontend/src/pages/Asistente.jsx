
import { useEffect, useRef, useState } from 'react'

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
    titulo: 'Consulta histórica',
    pregunta: '¿Cuántos partidos ganó Barcelona en la temporada 2025-2026?',
  },
  {
    icono: ChartNoAxesCombined,
    titulo: 'Rendimiento deportivo',
    pregunta: '¿Cuál fue el rendimiento del Arsenal en la temporada 2025-2026?',
  },
]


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
      }

      setMensajes(
        anteriores => [...anteriores, mensajeAgente]
      )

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
                className={`max-w-[85%] rounded-2xl px-4 py-3
                            md:max-w-[80%] ${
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

                <p className="whitespace-pre-wrap break-words
                              text-sm leading-relaxed">

                  {mensaje.content}

                </p>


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

              Motor científico · LangGraph · Qwen3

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
