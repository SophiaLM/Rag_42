# Repaso — cómo piensa mi RAG (`rag_42/src/`)

> Lectura de ~10 min. Idea: entender **por qué** el programa hace lo que hace, no listar funciones.

## 1. La idea en una frase

Dada una pregunta, el programa devuelve **los trozos del corpus (vLLM) donde probablemente está la respuesta**, indicando `archivo + [inicio:fin]` en caracteres. No genera respuestas: solo **recupera fuentes**.

```
INDEXAR (una vez)                         BUSCAR (cada pregunta)
corpus → chunks → tokens → índice BM25    pregunta → tokens → candidatos → puntuar → top-k
                              ↓ guarda                          ↑ carga
                        data/processed/ (chunks.json + index.json)
```

## 2. Qué puede hacer el programa (comandos)

| Comando | Qué hace | Para qué sirve |
|---|---|---|
| `index` | Lee el corpus, lo trocea, construye el índice y lo guarda | Se hace una vez; sin esto nada funciona |
| `search "pregunta"` | Imprime las k mejores fuentes | Probar a mano si el buscador va bien |
| `search_dataset` | Busca todas las preguntas de un JSON y guarda resultados | Generar la salida que se evalúa |
| `evaluate` | Compara tus resultados con el ground truth y da Recall@1/3/5/10 | Medir si mejoras o empeoras |

Flujo normal: `index` → `search_dataset` → `evaluate`.

## 3. Decisiones importantes (y por qué)

**Un chunk es una ubicación, no un texto.**
`Chunk(file_path, start, end)` no guarda el contenido. Así el índice pesa poco y, sobre todo, la respuesta que damos ya está en el mismo formato que pide el ground truth (archivo + offsets).

**Todo en caracteres, rango `[start, end)`, y un solo sitio que lee archivos (`corpus.py`).**
Si el indexado y la búsqueda midieran distinto (bytes vs. caracteres, rutas escritas de dos maneras), los offsets no cuadrarían nunca con la verdad. Por eso una única función lee y nombra, con ruta canónica POSIX relativa a la raíz.

**El chunking respeta la estructura del archivo.**
- `.py` → se corta por funciones/clases (con `ast`), incluyendo decoradores y el código suelto entre ellas.
- El resto → se corta por títulos de Markdown.
- Luego se **agrupan** segmentos pequeños y se **parten** los grandes (preferiblemente en un `\n\n`).

Razón: un chunk que es "una función entera" o "una sección entera" tiene sentido por sí mismo y es más probable que solape con la fuente correcta. Y el límite de tamaño (`max_chunk_size`, máx. 2000) evita chunks gigantes que diluyan la puntuación.
Garantía clave: los chunks **cubren todo el texto sin huecos**. Si el parseo de Python falla, se usa el archivo entero como un segmento en vez de romper.

**Tope de 2000 caracteres por fuente.**
Es el máximo que puede devolver una fuente. Se aplica al trocear y otra vez al devolver resultados, por seguridad.

**Un único tokenizador para indexar y buscar.**
Si el chunk y la pregunta se normalizaran distinto, las palabras nunca coincidirían. Dos trucos pensados para código:
- Un identificador como `max_model_len` genera el token entero **y** sus partes (`max`, `model`, `len`) → una pregunta en lenguaje natural ("max model length") puede encontrar código.
- Se añaden como términos las palabras de la **ruta** del archivo (`docs/features/lora.md` aporta `lora`) → el nombre del archivo ayuda a encontrar su contenido.

**BM25 hecho a mano, sobre un índice invertido.**
- Índice invertido = diccionario `término → {chunk: veces que aparece}`. Permite mirar **solo los chunks que contienen alguna palabra de la pregunta**, en vez de recorrerlos todos.
- BM25 puntúa con tres ideas: (1) las palabras **raras** valen más que las comunes (IDF), (2) repetir una palabra ayuda pero con rendimientos decrecientes (`k1`), (3) un chunk largo se penaliza un poco para no ganar solo por tamaño (`b`).
- Los términos repetidos de la pregunta cuentan una vez, y los empates se desempatan por id → **resultados deterministas**: misma pregunta, mismo orden.

**Evaluación con IoU y umbral bajo (0.05).**
Un resultado acierta si es del **mismo archivo** y su rango se solapa lo suficiente con la fuente correcta. El umbral es bajo porque basta con tocar la zona correcta. Cada fuente correcta se cuenta una sola vez, y el Recall@k final es la media por pregunta.

**La CLI nunca debe enseñar un traceback.**
Fire puede entregar un `k` como texto aunque la firma diga `int`, así que se valida en la frontera (`parse_int`). Si falta el índice, el dataset es ilegible o el JSON está dañado → mensaje claro y fin, no excepción.

**Escritura segura de JSON.**
Se escribe a un `.tmp` y luego se renombra. Si algo falla a mitad, no queda un `index.json` medio escrito con el nombre bueno. Al cargar, se valida el esquema (claves, longitudes coherentes, tipos).

## 4. Límites y palancas para mejorar

Cosas que el programa **no** hace (todavía) y que son las vías de mejora:
- **Stopwords**: existe `remove_stopwords`, pero no se aplica en el pipeline.
- **Overlap** entre chunks: `pack_segments` lo soporta, pero `index` no lo usa (queda en 0).
- **Solo léxico**: BM25 compara palabras, no significado. Si la pregunta usa sinónimos, falla.
- **Sin generación de respuestas**: solo recuperación.
- Parámetros a probar: `max_chunk_size`, `k1`, `b`. Se mide cada cambio con `evaluate`.

## 5. Autotest (contesta sin mirar)

1. ¿Por qué un chunk guarda offsets y no el texto?
2. ¿Por qué el mismo tokenizador debe usarse al indexar y al buscar?
3. ¿Qué ventaja da buscar solo entre los candidatos del índice invertido?
4. ¿Qué pasa con una palabra que aparece en casi todos los chunks? ¿Y con una rara?
5. ¿Por qué `max_model_len` se convierte en varios tokens?
6. ¿Cuándo cuenta un resultado como acierto en `evaluate`?
7. Si `search` no devuelve nada para una pregunta, ¿cuáles pueden ser las causas?