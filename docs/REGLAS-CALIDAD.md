# REGLAS DE CALIDAD v2 (`rules_v2`) — CARRO_DATA_VE 🔍

**Versión del catálogo:** `rules_v2`  
**Fecha:** 2026-12-01  
**Estado:** Aprobado y congelado  
**Cambio en `rules_v2`:** el techo de R03 se ancla a la fecha del snapshot (D-032) y R12 exige `id` distinto (D-033)  
**Propietario:** Maryen Digital  
**Ingeniero/Auditor:** Qwen3.8  
**Documentos relacionados:** `docs/PLAN.md`, `docs/DECISIONES.md`, `docs/ARQUITECTURA.md`, `docs/CONTRATO-DATOS.md`

---

## 1. PROPÓSITO

La API de ConduceApp **no entrega un campo que indique si una ficha tiene errores**. Como ingenieros de datos, definimos ese criterio: un conjunto de reglas versionadas que clasifican cada vehículo del catálogo.

Este documento es la especificación de `rules_v2`: qué regla existe, qué detecta, con qué severidad y con qué ejemplo real del feed.

**Las reglas no son teoría.** Cada una nace de una anomalía observada en el catálogo real o de una necesidad de negocio concreta. Si una regla no tiene un ejemplo real detrás, no entra.

---

## 2. LOS DOS NIVELES

| Nivel | Significado | Conteo |
|---|---|---|
| **ERROR** | El dato es imposible, corrupto o la ficha no es publicable | El vehículo cuenta como **ficha con error** |
| **ADVERTENCIA** | El dato falta o es sospechoso, pero la ficha es utilizable | Se reporta aparte, **no** afecta al binario principal |

**Cómo se cuenta el binario:**

```text
veredicto(vehículo) =
    "error"      si el vehículo activa ≥1 regla de nivel ERROR
    "advertencia" si el vehículo activa ≥1 regla de nivel ADVERTENCIA y ninguna de ERROR
    "ok"         si no activa ninguna regla
```

Y el reporte diario cuenta:

```text
con_errores      = vehículos con veredicto "error"
sin_errores      = total_vehiculos − con_errores      (incluye los "ok" y los "advertencia")
con_advertencias = vehículos con veredicto "advertencia"   (subconjunto de sin_errores)
```

**Regla fundamental:** un vehículo con 3 errores cuenta **una sola vez** en "fichas con error". El desglose por regla se guarda aparte, en `reglas_diarias` y en el bloque `calidad` del JSON público.

**Consecuencia para el usuario final:** el número "fichas con errores" es el que se publica. Los números intermedios no se suman dos veces.

---

## 3. RESUMEN DEL CATÁLOGO

| Código | Regla | Nivel | Campos evaluados |
|---|---|---|---|
| R01 | Identidad ausente | **ERROR** | `id`, `slug`, `url` |
| R02 | Identidad duplicada | **ERROR** | `id`, `slug` |
| R03 | Año imposible | **ERROR** | `year` |
| R04 | Precio ausente o inválido | **ERROR** | `price` |
| R05 | Marca o modelo ausente | **ERROR** | `brand`, `model` |
| R06 | Ciudad ausente | **ERROR** | `city_name`, `city_id` |
| R07 | Imagen ausente o mal formada | **ERROR** | `image` |
| R08 | Versión ausente | ADVERTENCIA | `version` |
| R09 | Versión sucia | **ERROR** | `version` |
| R10 | Precio atípico | ADVERTENCIA | `price` |
| R11 | Año del slug ≠ campo `year` | ADVERTENCIA | `slug`, `year` |
| R12 | Vehículo "gemelo" | ADVERTENCIA | `brand`, `model`, `year`, `price`, `city_name` |
| R13 | Tipo de vehículo desconocido | ADVERTENCIA | `vehicle_type` |
| R14 | País distinto de Venezuela | ADVERTENCIA | `country_id` |

**Totales:** 14 reglas · 8 de nivel ERROR · 6 de nivel ADVERTENCIA.

### Línea base medida (2026-11-30)

Conteo real de las 14 reglas sobre los **3.963 vehículos** del catálogo del 30-nov-2026. Es la línea base contra la que se compara cada corrida:

| Regla | Afectados | % | Nota |
|---|---|---|---|
| R01 identidad ausente | 0 | 0.00% | preventiva |
| R02 identidad duplicada | 0 | 0.00% | preventiva |
| R03 año imposible | 3 | 0.08% | años 1415, 2029 y 2506 |
| R04 precio ≤ 0 | 35 | 0.88% | los 35 tienen precio exactamente 0 |
| R05 marca o modelo ausente | 0 | 0.00% | preventiva |
| R06 ciudad ausente | 8 | 0.20% | `city_name = "None"` (string) |
| R07 imagen ausente | 0 | 0.00% | preventiva |
| R08 versión ausente | 1.090 | 27.50% | incluye 6 con `"-"` |
| R09 versión sucia | 2 | 0.05% | id 11550 y 10738 |
| R10 precio atípico | 61 | 1.54% | ninguno supera los $500.000 (máx. real $370.000) |
| R11 año del slug ≠ `year` | 8 | 0.20% | — |
| R12 gemelos | 230 grupos | 5.80% | grupos con 2+ vehículos distintos |
| R13 tipo desconocido | 0 | 0.00% | preventiva |
| R14 país ≠ Venezuela | 8 | 0.20% | `country_id = null` (los mismos 8 de R06) |

**Lectura honesta de la línea base:** con el rango de precio [$1.000 – $500.000] el total de vehículos con **error** es de ~46 (R03, R04, R06 y R14, sin solapamiento) sobre 3.963, es decir **~1,2%**. El 27,5% de advertencias está dominado por R08 (versión vacía), que es un dato ausente y no una corrupción: no afecta al binario "con errores".

---

## 4. CATÁLOGO DETALLADO

### R01 — Identidad ausente
**Nivel:** ERROR · **Campos:** `id`, `slug`, `url`

**Detecta:** que `id`, `slug` o `url` estén vacíos, nulos o solo espacios.

**Por qué es ERROR:** sin identidad no hay histórico posible. El vehículo no se puede rastrear entre días, no se puede cruzar con las ventas reales y no se puede contar como "presencia". Es la regla que sostiene todo lo demás.

**Ejemplo:** — (preventiva; es la condición mínima para que el registro exista en el sistema)

**Implementación:** los tres campos se limpian con `strip()`. Si alguno queda vacío → ERROR.

---

### R02 — Identidad duplicada
**Nivel:** ERROR · **Campos:** `id`, `slug`

**Detecta:** que dos o más registros del **mismo día** compartan `id` o `slug`.

**Por qué es ERROR:** un duplicado rompe los conteos (el mismo vehículo contaría dos veces) y corrompe la tabla de presencia. Además es una señal de que la fuente cambió o de un fallo de paginación en la extracción.

**Ejemplos reales (30-nov-2026):** 8 vehículos con `country_id = null`. Son **los mismos 8** que traen `city_name = "None"`: filas con la ubicación sin rellenar.

**Implementación:** detección por conjunto de valores repetidos sobre la lista del día. Se evalúa **después** de la extracción, como verificación de integridad del lote, no como regla por vehículo.

**Nota de conteo:** los registros duplicados se marcan con ERROR, pero **solo se cuenta una vez** cada `id` en el reporte. Un duplicado no infla el total.

---

### R03 — Año imposible
**Nivel:** ERROR · **Campos:** `year`

**Detecta:** que el año no sea numérico, o esté fuera del rango **[1900 … año actual + 1]**.

**Por qué es ERROR:** un año imposible indica que la ficha muestra datos corruptos. Se ha observado un caso real: un Chevrolet Silverado con el año **"1415"**.

**Ejemplo real:**
```text
id 10775 · Chevrolet Silverado · year = "1415"
```

**Por qué los límites son estos:**
- **Piso 1900:** no hay vehículos de producción en Venezuela anteriores a esa fecha. Es holgado a propósito.
- **Techo año actual + 1** (hoy: 2027): absorbe el patrón local de publicar el próximo modelo antes de que esté disponible. El techo es **dinámico**: se calcula con la fecha del snapshot (el día al que pertenecen los datos), no como constante fija. En la corrida diaria esa fecha es la de hoy; en un reprocesado es la del día guardado, de modo que reprocesar un crudo antiguo da los mismos veredictos (D-032).

**El caso 2029 (decidido el 2026-12-03, D-028):** el Toyota Corolla id 10884 trae `year = "2029"`, fuera de techo. Se discutió como posible "modelo adelantado" legítimo, pero lo más probable es que sea un error de la ficha. **El margen se queda en +1: el 2029 cuenta como ERROR**, igual que el 1415 y el 2506. Admitirlo exigiría un margen de +3, no de +2.

**Implementación:** el año se convierte a entero de forma tolerante (acepta `"2020"` y `2020`). Si no es convertible o está fuera de rango → ERROR.

---

### R04 — Precio ausente o inválido
**Nivel:** ERROR · **Campos:** `price`

**Detecta:** que `price` sea nulo, vacío, no numérico o **≤ 0**.

**Por qué es ERROR:** sin precio la ficha no cumple su función comercial y no puede entrar en la mediana ni en la comparación pedido/cierre.

**Ejemplo:** — (preventiva)

**Implementación:** el precio se normaliza a número antes de evaluar. `0` y los negativos son ERROR: un vehículo "gratis" no es un dato de mercado, es un dato roto.

---

### R05 — Marca o modelo ausente
**Nivel:** ERROR · **Campos:** `brand`, `model`

**Detecta:** que `brand` o `model` estén vacíos, nulos o solo espacios.

**Por qué es ERROR:** sin marca y modelo la ficha no es identificable para el usuario y no se puede incluir en el desglose por modelo vigilado ni en las métricas de mercado.

**Ejemplo:** — (preventiva)

---

### R06 — Ciudad ausente
**Nivel:** ERROR · **Campos:** `city_name`, `city_id`

**Detecta:** que la ciudad esté vacía o que ambos campos de ciudad (`city_name` y `city_id`) estén ausentes.

**Por qué es ERROR:** la ciudad es la variable que segmenta el mercado venezolano. Sin ella, el vehículo no puede entrar en el desglose territorial y no se puede detectar un "gemelo" (R12) con fiabilidad.

**Ejemplo:** — (preventiva)

**Nota:** basta con que **uno** de los dos campos venga informado. Si `city_id` existe y `city_name` está vacío, la ficha es válida (el nombre se puede resolver después).

**Trampa medida (30-nov-2026):** la API no devuelve `null` para la ciudad ausente: devuelve el **string literal `"None"`**, que es *truthy*. Un `if not city_name` normal NO lo detecta. Por eso hay que usar `es_valor_ausente()` (ver `src/utilidades.py`), que reconoce `None`, `""`, `"-"` y los strings `"None"`, `"null"`, `"N/A"`. En la medición, **8 vehículos** traen `city_name = "None"` y son los mismos 8 que traen `country_id = null`.

---

### R07 — Imagen ausente o mal formada
**Nivel:** ERROR · **Campos:** `image`

**Detecta:** que `image` esté vacía, o que no tenga forma de URL (no empieza por `http://` ni `https://`).

**Por qué es ERROR:** una ficha sin foto no es publicable en el portal.

**Ejemplo:** — (preventiva)

**Lo que esta regla NO hace:** no descarga la imagen para verificar que exista. Serían ~3.650 peticiones diarias contra un límite de 200 por ventana. La verificación efectiva de imágenes queda como mejora futura (ver `DECISIONES.md`, D-016).

---

### R08 — Versión ausente
**Nivel:** ADVERTENCIA · **Campos:** `version`

**Detecta:** que `version` esté vacía, nula o solo espacios.

**Por qué es ADVERTENCIA:** la versión es un dato descriptivo, no un identificador. Su ausencia no impide publicar la ficha ni usarla en las métricas. Es una ficha incompleta, no corrupta.

**Ejemplos reales:** Chery Arauca, Jeep Gladiator (varios).

**El string `"-"` cuenta como versión ausente**, no como versión sucia: es un marcador de posición vacía, no contenido corrupto. En la medición del 30-nov-2026, 6 vehículos usan `"-"` y 1.090 no traen versión.

**Nota:** esta regla y R09 se complementan. **Vacío** es advertencia; **basura** es error. La distinción importa: el reporte distingue "fichas completas" de "fichas con contenido corrupto".

---

### R09 — Versión sucia
**Nivel:** ERROR · **Campos:** `version`

**Detecta:** que el contenido de `version` sea texto corrupto. **Dos** patrones concretos:

| Patrón | Descripción | Ejemplo real |
|---|---|---|
| **P1** | Contiene el carácter `#` (etiqueta o hashtag pegado al campo) | `"#toyotakavak #barquisimeto"` — Toyota Hilux id 11550 |
| **P2** | Es un año de 4 dígitos seguido de caracteres no alfanuméricos | `"2025!"` — Suzuki Baleno id 10738 |

**Corrección medida (30-nov-2026):** una versión anterior incluía un tercer patrón ("no contiene ninguna letra"). Medido sobre los 3.963 vehículos del catálogo, ese patrón disparaba **117 veces**, de las cuales **solo 2 eran basura real**: las otras 115 eran valores legítimos como `"2.7"`, `"2.0"`, `"1.8"`, `"4.0"` (cilindrada), `"570"` (Lexus LX), `"300"` (Land Cruiser), `"2026"` (año) o `"2.0 2011"`. La regla se estrechó a P1 + P2: **2 vehículos afectados**, ambos basura confirmada.

**Por qué es ERROR:** a diferencia de R08, aquí el campo **existe** pero no cumple su función. Es contenido corrupto visible en la ficha, no un dato ausente. El usuario lo ve en el portal.

**Decisión documentada:** en la calibración se discutió que esta regla fuera ADVERTENCIA y se aprobó como **ERROR** (`DECISIONES.md`, D-014).

**Implementación:** los tres patrones se evalúan sobre el texto limpio (sin espacios).

---

### R10 — Precio atípico
**Nivel:** ADVERTENCIA · **Campos:** `price`

**Detecta:** que el precio esté fuera del rango **[$1.000 … $500.000]**.

**Por qué es ADVERTENCIA:** un precio fuera de rango no siempre está corrupto. Puede ser un vehículo de lujo, un error de tipeo o un dato todavía en negociación. Merece señalarse, pero no descalifica la ficha.

**El ajuste importante:** el piso original era $100, pero ConduceApp **incluye alquileres de vehículos** con precios cercanos a $100. Con $100, todos los alquileres entrarían como atípicos y contaminarían la mediana. Con **$1.000**, los alquileres quedan fuera sin descartar los vehículos legítimos más baratos (los más baratos del catálogo rondan los $1.500–$2.000).

**Ejemplo real:** un vehículo anunciado en $100 (alquiler).

**Efecto secundario:** los vehículos marcados por R10 **quedan excluidos del cálculo de la mediana** (ver `CONTRATO-DATOS.md`, §3.2 y `DECISIONES.md`, D-017).

**Calibración pendiente:** los umbrales se revisarán con datos de varias corridas antes de congelar una `rules_v3`. El catálogo actual (`rules_v2`) está **congelado** desde el 2026-12-08 (D-032, D-033).

---

### R11 — Año del slug ≠ campo `year`
**Nivel:** ADVERTENCIA · **Campos:** `slug`, `year`

**Detecta:** que el año que aparece en el slug sea distinto del valor del campo `year`.

**Ejemplo real:**
```text
id 10840 · slug dice 2019 · campo year dice 2017
```

**Por qué es ADVERTENCIA:** es un síntoma de que la ficha se editó (o se cambió el año) sin regenerar el slug. No invalida el dato, pero genera ambigüedad: hay que decidir si manda el slug o el campo.

**Regla de resolución (documentada para el pipeline):** para las métricas de mercado **manda el campo `year`**, que es el dato estructurado de la fuente. El slug se usa solo para la identidad.

**Implementación:** se extrae el primer bloque de 4 dígitos del slug (función `anio_de_slug` de `src/utilidades.py`) y se compara con `year`. Si el slug no contiene un año reconocible, la regla no se activa.

---

### R12 — Vehículo "gemelo"
**Nivel:** ADVERTENCIA · **Campos:** `brand`, `model`, `year`, `price`, `city_name`

**Detecta:** dos o más vehículos **distintos** (`id` diferente) que comparten marca, modelo, año, precio y ciudad.

**Implementación (D-033):** la agrupación comprueba que el grupo tenga dos o más `id` **distintos**. Un `id` repetido con la misma clave es un duplicado de identidad, no un gemelo: de eso se ocupa R02, que ya lo marca como ERROR.

**Sin `country_id` (D-036):** la clave **no** incluye el país. Se decidió a propósito: el catálogo es de una sola fuente y de un solo país, y las 8 filas medidas con `country_id` nulo ya están marcadas por R06 y R14. Meterlo cambiaría la semántica de la regla (obligaría a una `rules_v3` con reprocesado del histórico) sin ningún caso medido que lo justifique.

**Ejemplo real:**
```text
Toyota RAV4 Luxury 2026 · Caracas · $56.000
  → id 11619
  → id 11620
```

**Por qué es ADVERTENCIA:** puede ser una publicación legítima repetida (el mismo auto publicado dos veces por el mismo vendedor), un error de carga o una foto reutilizada. Merece señalarse para que el usuario no cuente dos veces el mismo auto, pero no invalida ninguna de las dos fichas.

**Implementación:** se agrupan los vehículos por la clave `(brand, model, year, price, city_name)` y se marca cada miembro del grupo con más de un elemento.

**Consecuencia en las métricas:** los gemelos **sí cuentan** en `total_vehiculos` y en `sin_errores`. Son advertencias, no errores.

**Comparación:** la coincidencia de marca y modelo se hace sobre **texto normalizado** (recortado, sin tildes, con espacios colapsados, en mayúsculas). Es necesario porque la fuente no es uniforme: hay marcas en mayúsculas (JAC, BMW, MG, KTM) y 65 modelos con capitalización irregular (`frontier pro`, `320i`, `FJ Cruiser`). La comparación es por **igualdad**, nunca por subcadena (decisión D-027).

---

### R13 — Tipo de vehículo desconocido
**Nivel:** ADVERTENCIA · **Campos:** `vehicle_type`

**Detecta:** que `vehicle_type` no esté en el conjunto conocido `{car, motorcycle}`.

**Por qué es ADVERTENCIA:** si ConduceApp añade una categoría nueva (camiones,ovar,etc.), el pipeline no debe romperse ni descartar el vehículo. La regla avisa para revisar, no para excluir.

**Ejemplo:** — (preventiva)

**Implementación:** comparación contra el conjunto conocido `MODOS_VEHICULO` de `src/config.py`, que se guarda **ya normalizado en mayúsculas** (`{"CAR", "MOTORCYCLE"}`). La comparación es `normalizar_texto(vehiculo["vehicle_type"]) in MODOS_VEHICULO`: si el conjunto estuviera en crudo ("car"), la comparación nunca casaría y R13 dispararía sobre todo el catálogo. `src/utilidades.py` lo verifica en su autoverificación para que el error no pueda colarse. El valor original del vehículo se conserva sin cambios.

---

### R14 — País distinto de Venezuela
**Nivel:** ADVERTENCIA · **Campos:** `country_id`

**Detecta:** que `country_id` sea distinto de **5** (Venezuela).

**Por qué es ADVERTENCIA:** un vehículo fuera del país no debería contaminar las métricas del mercado venezolano, pero puede ser un dato de configuración errada más que un error real. Se señala para revisar y, si hace falta, excluir en el reprocesado.

**Ejemplo:** — (preventiva)

**Implementación:** comparación numérica con 5. Si `country_id` viene como texto, se convierte de forma tolerante.

---

## 5. VEREDICTO POR VEHÍCULO

**Proceso de evaluación de un vehículo:**

```text
1. Normalizar: recortar espacios en todos los campos de texto
                 y convertir a número los que deben serlo
2. Evaluar cada regla registrada (R01…R14) contra el vehículo
3. Cada regla devuelve: activada (bool) + detalle del hallazgo
4. Si alguna regla de nivel ERROR se activa  → veredicto "error"
5. Si alguna de nivel ADVERTENCIA se activa   → veredicto "advertencia"
6. En otro caso                              → veredicto "ok"
7. Guardar: veredicto + lista de códigos activados + lista de ejemplos
```

**Contrato entre `calidad/reglas.py` y `calidad/evaluador.py`:**

```text
REGLA = función pura:  (vehiculo_normalizado, config) -> ReglaResultado

ReglaResultado:
    codigo:    str          # "R03"
    nivel:     str          # "error" | "advertencia"
    activada:  bool
    detalle:   str | None   # razón concreta, para depurar
```

Cada regla es **una función pura**: sin red, sin disco, sin reloj. Eso permite probarla con un vehículo de ejemplo y ningún mocking. El `config` se pasa explícitamente para que los umbrales (año, precio) sean ajustables sin reescribir la lógica.

**El registro de reglas** mantiene el orden R01→R14 y su nivel, y expone la versión (`rules_v2`) que se graba en cada reporte.

---

## 6. CÓMO LLEGA EL RESULTADO AL REPORTE

| Origen | Destino | Contenido |
|---|---|---|
| Veredicto por vehículo | `D1.reporte_diario` | `sin_errores`, `con_errores`, `con_advertencias` |
| Veredicto por vehículo | `D1.reglas_diarias` | 1 fila por regla activada: `nivel`, `vehiculos_afectados`, `ejemplos` |
| Veredicto por vehículo | `latest.json` → `calidad[]` | Mismo contenido, en JSON público |
| Lista de reglas | `corridas.version_reglas` | `rules_v2` |

**Sobre los ejemplos:** se guardan **hasta 3 slugs** por regla y día. Son datos públicos (el slug ya está en la URL de la ficha), y son los que permiten escribir contenido concreto: "3 fichas tienen la versión con hashtags: Corolla, Hilux, Baleno".

**Sobre las reglas que no se activan:** no se escribe fila en `reglas_diarias` y no aparecen en `calidad[]`. Es la diferencia entre "no pasó nada" y "no se revisó".

---

## 7. VERSIONADO Y REPROCESAMIENTO

**El catálogo tiene versión explícita (`rules_v2`) y cada reporte guarda la versión usada.** Eso es lo que hace comparables los números de hoy con los de dentro de seis meses.

**Proceso para cambiar una regla:**

1. Proponer el cambio con su justificación (ej. "ajustar el piso de R10 a $1.500 porque hay vehículos de $1.100 que no son alquileres").
2. Documentarlo en `DECISIONES.md` con fecha y motivo.
3. Incrementar la versión: `rules_v2` → `rules_v3`.
4. Implementar el cambio en `calidad/reglas.py`.
5. **Opcional:** reprocesar el histórico desde los crudos de R2 con la nueva versión.
6. Publicar con la nueva versión. La web muestra ambas si hace falta.

**Reprocesar significa:** volver a leer los snapshots crudos de R2, reevaluar las reglas con la versión nueva, y regenerar `reporte_diario`, `reglas_diarias` y `history.json` de los días afectados. **No** se vuelve a llamar a la API: los crudos son inmutables.

Esto es exactamente el motivo por el que el crudo se guarda verbatim: permite rehacer el histórico sin gastar una sola petición y sin que los datos cambien bajo los pies.

**Nota sobre comparabilidad:** durante la convivencia de dos versiones del catálogo (por ejemplo `rules_v1` y `rules_v2`), la web puede filtrar la serie por `version_reglas` o mostrar el cambio de versión en la gráfica. Mezclar series con reglas distintas sin declararlo es el error más caro de este pipeline.

---

## 8. PLANTILLA PARA PROPOR UNA REGLA NUEVA

Toda regla propuesta (y las que se rechacen) se documenta con esta ficha antes de entrar al catálogo:

```text
Código:        R## (el siguiente libre)
Nombre:        Nombre corto y legible
Nivel:         ERROR | ADVERTENCIA
Campos:        Campos del vehículo que evalúa
Detección:     Condición exacta y verificable
Ejemplo real:  Slug e id de un caso real del feed (o "preventiva")
Justificación: Por qué ese nivel y no el otro
Impacto:       Cuántos vehículos activa hoy (aprox.)
```

**Criterios de admisión:**
1. Existe un caso real en el feed, o la regla es **preventiva** (protege la integridad del pipeline).
2. La detección es **determinista y verificable** por un humano mirando el JSON.
3. El nivel está justificado: ERROR solo si el dato es imposible o la ficha no es publicable.
4. La regla es una **función pura** sin dependencias externas.

---

## 9. LIMITACIONES CONOCIDAS

| Limitación | Impacto | Mitigación |
|---|---|---|
| El feed de `/sale-prices` tiene anomalías propias (Lancer $70, Tucson 1.400.000 km) | No están cubiertas por estas reglas | Se archivan verbatim y se filtran al analizar; reglas propias en `rules_v3` |
| No se verifica que las imágenes carguen | Fichas con URL rota no se detectan | R07 valida el formato; la descarga real es mejora futura |
| R11 depende del formato del slug | Si ConduceApp cambia el patrón, la regla deja de detectar | Se valida el patrón en la extracción; si cambia, se documenta |
| R12 puede marcar publicaciones legítimas repetidas | Falsos positivos en duplicados | Es ADVERTENCIA a propósito: se informa sin excluir |
| Las razones de las anomalías no están en la API | No sabemos si un precio bajo es error o negociación real | Por eso R10 es advertencia y no error |

---

**Fin del documento REGLAS-CALIDAD.md**  
**Próximo paso:** las 16 piezas están cerradas y la web está activa en `https://datos.maryendigital.com/` (pieza 16, 2026-12-16); D-055 (reproceso de 2026-12-11 a 2026-12-15) está ejecutada y aceptada y la serie de 6 días no tiene cifras viejas; P-002 es riesgo aceptado y P-001/P-005 quedan aparcadas. El detalle está en `docs/WEB.md` y el estado completo en `docs/PENDIENTE.md`.
