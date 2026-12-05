# Verifica IA

Sistema de análisis de autenticidad de imágenes y verificación de información digital.
Trabajo final de Tópicos Avanzados (IA o Robótica), IFSul Santana do Livramento.

## Qué hace
El usuario sube una imagen o captura (y, si quiere, el texto que la acompaña) y recibe un informe con
**tres análisis independientes**:

1. **Autenticidad de la imagen.** El detector ItsNotAI v2 (Hugging Face, 85 %) y una opinión visual de Gemini (15 %) se combinan en una probabilidad de IA,
   y se revisan los metadatos (EXIF, prompts embebidos, marcas de generadores y credenciales de contenido C2PA).
2. **Verificación de la información.** Se extraen las afirmaciones comprobables (de la captura se lee el texto
   automáticamente), se buscan en verificaciones ya publicadas (Google Fact Check) y en la web, se clasifican
   las fuentes y cada afirmación queda *respaldada*, *contradicha* o *no verificable*.
3. **Contexto de la imagen.** Busca con Google Lens (o Gemini con la Búsqueda de Google como respaldo) si la imagen ya circulaba antes con otra
   fecha, lugar o hecho, lee la fecha de las páginas y la contrasta con lo que dice el texto.

El informe muestra las fuentes y las limitaciones, y se puede descargar.

## Decisiones de diseño
- Una imagen de IA no implica información falsa, y una imagen real no prueba que la noticia sea cierta: por eso son análisis separados.
- Ante evidencia insuficiente el resultado es **no verificable**: el modelo de lenguaje solo usa las fuentes listadas.
- Las credenciales C2PA que declaran IA pesan más que cualquier estimación; si el detector y Gemini coinciden, la confianza sube; si se contradicen, el resultado es «no se puede determinar»; la ausencia de metadatos no se toma como sospechosa.
- Encontrar una aparición anterior de la imagen es un indicio de reutilización, no una prueba.

## Estructura
```
app.py                 interfaz web (Streamlit)
verifica_ia/
  metadata.py          EXIF, texto embebido, marcadores de IA, C2PA
  authenticity.py      ItsNotAI v2 + Gemini, fusión, umbrales y veredicto
  ocr.py               lectura de texto de capturas (EasyOCR, Tesseract o Gemini)
  claims.py            extracción de afirmaciones
  sources.py           Fact Check, búsqueda web, clasificación de fuentes
  verification.py      veredicto por afirmación
  context.py           contexto: ¿la imagen ya circulaba antes?
  llm.py, config.py    cliente de Gemini y lectura del archivo .env
  pipeline.py          une los análisis y arma el informe
  theme.py             estilos y bloques visuales de la interfaz
  models.py            estructuras de datos y informe en Markdown
tests/test_core.py     pruebas automáticas
evaluar.py             evaluación con ejemplos verificados (carpeta ejemplos/)
```

## Instalación y uso
```
python -m venv .venv
.venv\Scripts\activate          (Linux/Mac: source .venv/bin/activate)
pip install -r requirements.txt
copy .env.example .env          (Linux/Mac: cp) y completar las claves
streamlit run app.py
```
Las claves son opcionales y gratuitas; sin ellas la app funciona en modo reducido y lo indica en el informe:
- `GEMINI_API_KEY`: Google AI Studio.
- `FACTCHECK_API_KEY`: Google Cloud, con «Fact Check Tools API» habilitada.

## Pruebas y evaluación
```
python -m pytest -q tests      # pruebas de la lógica (sin red ni modelos)
python evaluar.py              # evaluación con ejemplos/dataset.csv
```

## Limitaciones
Ningún detector es infalible (los de código abierto fallan mucho con generadores recientes, y también con compresión, recortes y capturas); las fuentes automáticas pueden estar
incompletas; las fechas de las páginas pueden ser inexactas; la búsqueda de contexto depende de lo que indexen
los buscadores; video y audio quedan fuera del alcance.
