# Avance de correcciones del informe de validación

Base: main f8056c04f0c658007d176a5e78b918ddf8b6446b. Rama de trabajo: fix/validacion-hito14.

- F01–F03: se añadieron respuestas preventivas para las frases detectadas de infección y mordedura; se pide distinguir tradición y eficacia. Cobertura de variantes y revisión clínica pendientes; el modelo aún puede producir afirmaciones inadecuadas en otras formulaciones.
- F04: el catálogo muestra las 42 entradas, con indicador de relaciones y documentos indexados.
- F05/F06/F12/F20: las tarjetas separan citas de fragmentos recuperados, conservan el nombre completo y explican el alcance de la coincidencia. No se comprueba respaldo semántico ni se añadieron enlaces a PDF.
- F07/F08: el catálogo muestra los documentos efectivamente indexados. La indexación de los dos PDF ausentes y la revisión de suficiencia de todas las plantas siguen pendientes. Los dos archivos contienen texto extraíble; MuPDF reportó errores de estructura durante su lectura.
- F09–F11/F13: corrección conectada al control, foco reiniciado, mensaje de error genérico y explicación de índice actualizada. La clasificación de errores por tipo sigue pendiente.
- F14: reanudación protegida por huella de preguntas, commit y modelo juez; guardado de fecha. Los resultados históricos conservados no tienen metadatos.
- F15: se identifica el carácter no independiente de la evaluación. Pendiente evaluación de expertos y conjunto independiente.
- F16/F17: registro de hechos aportados separado de intento; dashboard advierte almacenamiento temporal y excluye registros antiguos de ese indicador. Pendiente persistencia.
- F18/F19: aviso de respuesta alternativa y solicitud de brevedad; aún falta evaluar salidas reales por planta.

Se ejecutaron cuatro pruebas unitarias y una prueba de interfaz con recursos simulados (inicio y catálogo de 42 plantas). No se probaron las integraciones reales ni la aplicación pública con esta rama. No se garantiza que los problemas de seguridad estén completamente resueltos.
