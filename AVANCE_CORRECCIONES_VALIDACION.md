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

## Avance adicional — 14 de diciembre de 2026

- F07: se extrajeron 33 fragmentos de Biblia y 44 de San juanillo mediante PyMuPDF, con su número de página, y se añadieron vectores BAAI/bge-m3 normalizados al índice compacto. El índice tiene 24 575 identificadores únicos y 206 fuentes. Se verificaron dimensiones, valores finitos, correspondencia de identificadores, rango de páginas y recuperación por vector de cada archivo. PyMuPDF informó errores de estructura en los PDF; la extracción no garantiza que se haya recuperado todo su contenido. En modo local ChromaDB se necesita reindexación independiente.
- F08: `COBERTURA_CATALOGO_VALIDACION.md` presenta un barrido literal de nombres para las 42 entradas. La ausencia de nombres en varias fichas exige revisión manual de pertinencia y atribución; no se declara suficiencia de corpus.
- F12: las citas documentales coincidentes incluyen enlaces a los PDF del repositorio principal. La navegación exacta a una página puede variar según el visor de GitHub.
- F14: la reanudación comprueba también la huella del corpus; conserva el resultado histórico cuando no es compatible y exige archivarlo manualmente antes de volver a ejecutar.
- F16/F17: se añadieron mediana y percentil 95 para las consultas registradas. El almacenamiento sigue siendo local y temporal. Si no se puede escribir el registro, la consulta continúa.
- La búsqueda combinada ya no descarta candidatos de una planta cuando otra devuelve cero resultados.
- Las reglas preventivas ahora incluyen ejemplos relacionados con embarazo y menores. No cubren todas las formulaciones ni sustituyen validación clínica.

Pendiente: validación independiente por especialistas y representantes autorizados de la comunidad; revisar pertinencia de los documentos para cada planta; probar la aplicación e integraciones reales de esta rama; evaluación integral de respuestas y persistencia de telemetría. La disponibilidad de un PDF y la coincidencia de su nombre y página no prueban que respalde una afirmación.

Prueba adicional: consulta botánica real con Groq, grafo e índice compacto usando BAAI/bge-m3 local para generar la pregunta: achiote devolvió Bixaceae con dos citas coincidentes; la consulta sobre infección activó la respuesta preventiva. Se detectó y corrigió el forzado de modo sin conexión del modelo ONNX en despliegue de nube; no se ha probado aún una carga completa con ONNX en este equipo. La prueba botánica no valida todas las afirmaciones ni las demás plantas.

## Avance de validación documental y correcciones adicionales

- Las consultas simples de nombre científico y familia utilizan recuperación documental o fuentes taxonómicas identificadas. El sistema señala las discrepancias del grafo, evita tratar una familia como especie y no presenta la coincidencia literal como prueba definitiva de identidad local. Se completaron las grafías truncadas de Katsa tape y Palma con apoyo de los documentos asignados y registros del proyecto.
- Los hechos del grafo sin un PDF disponible en el corpus ya no se envían como respaldo. Las fuentes documentales y de grafo citadas se muestran separadas; algunos hechos no contienen página. Los enlaces externos de Kew y los consejos preventivos de OMS/CDC quedan identificados como externos y no se suman al contador de coincidencias del índice.
- Las respuestas generadas sin cita reconocible, con citas no recuperadas o con determinadas formulaciones de riesgo se sustituyen por datos botánicos atribuidos o una indicación de revisar los fragmentos. Los filtros son heurísticos; no prueban ausencia de errores ni eficacia clínica.
- El dashboard distingue estado técnico, calidad y experiencia. Intenta registrar contadores diarios agregados en Neo4j sin pregunta ni identificador de usuario; si no está disponible, conserva solo el registro temporal local. La escritura se comprobó en una transacción real revertida. Las métricas pueden perder eventos durante fallos o reinicios; los tiempos por percentil son locales.
- El evaluador conserva los resultados históricos y guarda nuevas evaluaciones por huellas del código, corpus, índice, archivo de grafo, preguntas y modelo. El estado remoto del grafo puede diferir de ese archivo. El conjunto `referencias_borrador_42.json` contiene candidatos obtenidos por coincidencia literal; no es una evaluación independiente.
- `validacion_42_plantas.md` resume 84 consultas locales con ONNX: 42 de nombre y 42 de familia. En nombres se obtuvieron 38 referencias del corpus y 4 enlaces taxonómicos condicionados; en familias, 36 referencias del corpus y 6 enlaces condicionados. Las referencias externas no resuelven por sí solas la identificación local. Se probaron también Groq con preguntas culturales, los casos preventivos y la interfaz local.
- El usuario indicó que no dispone de especialistas y prefiere confiar en las fuentes del proyecto académico. Por ello se documentan las discrepancias y el alcance del contraste; no se atribuye a expertos una revisión que no ocurrió. No se ha verificado semánticamente cada afirmación, todo el corpus ni todas las posibles preguntas. La aplicación pública incorpora estos cambios únicamente después de publicar y desplegar esta versión.
