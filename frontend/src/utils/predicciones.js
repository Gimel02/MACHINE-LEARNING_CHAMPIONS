// El dashboard consume exclusivamente el contrato estructurado del consolidador.
export function obtenerPredicciones(consolidados) {
  if (!Array.isArray(consolidados)) return []
  return consolidados.flatMap(c => Array.isArray(c?.predicciones)
    ? c.predicciones.filter(fila => {
      if (!fila || fila.autorizado_para_respuesta !== true ||
          !['aprobado', 'aprobado_con_observaciones'].includes(fila.dictamen)) return false
      if (!['historica', 'futura', 'hipotetica'].includes(fila.modalidad)) return false
      if (![fila.local, fila.visitante].every(n => typeof n === 'string' && n.trim()) || fila.local === fila.visitante) return false
      const p = ['local', 'empate', 'visitante'].map(k => fila.probabilidades?.[k])
      const g = ['local', 'visitante'].map(k => fila.goles_esperados?.[k])
      return p.every(x => Number.isFinite(x) && x >= 0 && x <= 1) &&
        Math.abs(p.reduce((a, b) => a + b, 0) - 1) <= 1e-6 &&
        g.every(x => Number.isFinite(x) && x >= 0)
    }) : [])
}

// Asociar el resultado recién recibido con su mensaje persistido, no con otro turno.
export function enriquecerMensaje(mensaje, historial, pregunta, sesionId) {
  if (historial?.session_id !== sesionId || !Array.isArray(historial.mensajes)) return null
  const [usuario, asistente] = historial.mensajes.slice(-2)
  if (usuario?.role !== 'user' || usuario.content !== pregunta ||
      asistente?.role !== 'assistant' || asistente.content !== mensaje.content) return null
  return { ...mensaje, ...asistente }
}
