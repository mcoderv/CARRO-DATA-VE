# TRAMPAS DE DATOS — CARRO_DATA_VE

> **Todo lo de este archivo fue medido por nosotros** con comandos sobre
> `https://conduceapp.com/api/v1/` en la fecha indicada. Nada está heredado de otro proyecto.
>
> Cuando la fuente cambie, estas son las primeras cosas que hay que volver a medir. Cada corrección
> de la fuente se registra en `docs/DECISIONES.md` y, si afecta al conteo, se reprocesa el histórico
> desde los crudos de R2.

---

## Medición base: 2026-11-30

- Catálogo: **3.963 vehículos**
- Ventas (`/landing/sale-prices`): **470 ventas**, 167 modelos
- Limitación de tasa observada: `x-ratelimit-limit: 200`, `x-ratelimit-remaining: 199` tras la petición

---

## 1 · La API devuelve el STRING "None", no null

**Trampa.** Cuando falta un campo, la API no devuelve `null`: devuelve el **string literal
`"None"`**, que es *truthy*.

| Campo | Consecuencia |
|---|---|
| `city_name` | 8 vehículos con `"None"` |
| `country_id` | esos mismos 8 con `null` real |

Un `if not vehiculo["city_name"]` normal **no detecta nada**. Y un `str(v.get("city_name")) or ""`
tampoco: `"None"` sobrevive al `or`.

**Regla:** usar `es_valor_ausente()` de `src/utilidades.py`, que reconoce `None`, `""`, `"-"` y los
strings `"None"`, `"null"`, `"N/A"`, `"S/D"`. Nunca comparar contra `None` a secas.

**Afecta a:** R06 (ciudad ausente) y R14 (país ≠ Venezuela), que detectan **las mismas 8 filas**.

---

## 2 · "Corolla Cross" NO es un Corolla

**Trampa.** El campo `model` trae `Corolla` (292) y `Corolla Cross` (111) como valores distintos.
Una coincidencia por subcadena cuenta **403** en vez de **292**: un **+38%** de inflado.

La misma trampa se repite en otras familias del catálogo:
`Land Cruiser` (140) / `Land Cruiser Prado` (37) / `Land Cruiser 200` (13) / `Land Cruiser 70 Series` (2),
y `Yaris` (76) / `Yaris Sedán` (11) / `Yaris Cross` (8) / `Yaris iA` (1).

**Regla:** coincidencia por **igualdad sobre texto normalizado**, nunca por subcadena. Un `alias`
declara explícitamente una forma alternativa y sigue siendo coincidencia exacta.
Decisión: `docs/DECISIONES.md`, **D-027**.

---

## 3 · La capitalización de la fuente no es uniforme

**Trampa.** 22 marcas vienen en mayúsculas (`JAC`, `BMW`, `MG`, `KTM`, `BAIC`, `GAC`, `MINI`) y
65 modelos con capitalización irregular (`frontier pro`, `320i`, `FJ Cruiser`, `New Outlook II 175`).

**Regla:** toda comparación pasa por `normalizar_texto()` (recortar, colapsar espacios, quitar
tildes, mayúsculas). Sin eso, `Corolla` y `corolla` son modelos distintos.

---

## 4 · Las versiones son "casi todas ausentes" y "casi nunca sucias"

**Trampa.** Contrario a lo que se suponía, el problema de `version` no es la basura: es la ausencia.

| Patrón | Qué es | Vehículos |
|---|---|---|
| vacío | Versión ausente (R08, advertencia) | 1.090 (27,5%) |
| `"-"` | Marcador de posición vacía → cuenta como **ausente**, no como sucia | 6 |
| `"2.7"`, `"2.0"`, `"1.8"`, `"4.0"` | **Cilindrada**, dato legítimo | muchas |
| `"570"`, `"300"`, `"2500"` | **Designación de modelo**, dato legítimo | muchas |
| `"#toyotakavak #barquisimeto"` | Hashtag pegado al campo → **sucio** | 1 (id 11550) |
| `"2025!"` | Año + signo de exclamación → **sucio** | 1 (id 10738) |

**Regla:** R09 se queda con **dos** patrones (hashtag, y año de 4 dígitos con símbolos extra).
Una versión anterior incluía "sin letras" y disparaba 117 veces, de las que **115 eran falsos
positivos** (cilindradas y designaciones legítimas).

**Consecuencia de negocio:** el 27,5% de advertencias del reporte está dominado por R08, que es un
dato ausente y no una corrupción. **No afecta al binario "fichas con error"** (~1,2%).

---

## 5 · Los precios de 0 son reales, no ausentes

**Trampa.** 35 vehículos (0,88%) traen `price` exactamente **0**. No es campo vacío: es un cero.

**Regla:** R04 los marca como **ERROR** (precio ≤ 0). Son fichas sin dato de precio, no NULL.
Los 61 precios fuera de rango de R10 incluyen esos 35 (26 más por debajo de $1.000, que son los
alquileres de ~$100 y los de precio negociado bajo).

**Dato de calibración:** el precio máximo real del catálogo es **$370.000**. El techo de R10
($500.000) **nunca se ha disparado** en la medición base. Ningún precio del catálogo es fraccionario.

---

## 6 · El techo de año deja fuera un "modelo adelantado"

**Trampa.** 3 vehículos tienen año fuera del rango [1900 … año actual+1]:

| id | Vehículo | `year` | Lectura |
|---|---|---|---|
| 10775 | Chevrolet Silverado | **1415** | corruption real |
| 10338 | Empire Kee Horse | **2506** | corruption real |
| 10884 | Toyota Corolla | **2029** | **posible "modelo adelantado" legítimo** |

**Regla:** el techo es **dinámico** (`anio_max()` = año actual + 1, hoy 2027), no una constante
fija.

**Resuelto el 2026-12-03 (D-028):** el owner razona que lo más probable es que el año 2029 del
Corolla sea un error de la ficha y no un "modelo adelantado" legítimo. **Se mantiene D-013 sin
cambios: el techo sigue en +1 (2027) y el Corolla 2029 cuenta como ERROR.**

> **Corrección:** la vía que se anotaba aquí ("subir el margen a +2") era incorrecta. Con el año
> actual 2026, `ANIO_MAX_OFFSET = 2` fija el techo en **2028** y el Corolla 2029 seguiría entrando
> como ERROR; admitirlo de verdad exigiría **+3**. La sugerencia queda anulada.

---

## 7 · Los gemelos son grupos de vehículos, no vehículos repetidos

**Trampa.** 230 grupos (5,8% del catálogo) tienen 2 o más vehículos con marca + modelo + año +
precio + ciudad idénticos y `id` distinto.

**Regla:** R12 es **ADVERTENCIA**, no error: una doble publicación puede ser legítima (el mismo
auto publicado dos veces por el mismo vendedor). Los gemelos **sí cuentan** en `total_vehiculos`
y en `sin_errores`.

---

## 8 · La API se mueve dentro de la hora

**Trampa.** El catálogo es un estado vivo, no un archivo fijo: entre dos consultas separadas por
minutos, el mismo conjunto de vehículos puede cambiar.

**Regla:** toda corrida declara su `fecha_reporte` (día VET) y su `generado_utc`. El crudo de cada
día es inmutable y se archiva con su SHA-256: ese es el punto de verdad de ese día, y es lo que
permite reprocesar sin volver a preguntar a la API.

---

## 9 · La caché puede mentir

**Trampa.** Una caché de 6 horas puede devolver un estado que ya no es el del catálogo.

**Regla:** la caché **solo existe en desarrollo local** (D-026). En GitHub Actions se desactiva:
en el cron diario solo interesa el dato fresco, y un archivo de caché en el runner añade estado
que confunde el diagnóstico de fallos. Todo análisis declara su `fecha_captura`.

---

## 10 · Límite de tasa: 200 por ventana

**Medido.** Las cabeceras de respuesta de `/landing/catalog` y `/landing/sale-prices` traen:

```text
x-ratelimit-limit: 200
x-ratelimit-remaining: 199
```

**Regla:** el pipeline solo hace **2 peticiones por corrida** (catálogo + ventas), muy por debajo
del límite. Aun así, `src/extracto/cliente_api.py` (ya construido el 2026-12-03) lo cumple:
- lee `x-ratelimit-remaining` y pausa de forma proporcional cuando baja del umbral (`HTTP_UMBRAL_RATE_LIMIT`),
- respeta `Retry-After` cuando la API devuelva `429`,
- aplica backoff exponencial con jitter entre reintentos (2 s, 4 s, 8 s),
- **nunca** reintenta un `429` a ciegas: primero espera lo que diga `Retry-After`.

---

## 11 · La API rechaza el User-Agent por defecto de Python (403)

**Trampa.** Si pides la API con el User-Agent que trae Python por defecto
(`Python-urllib/3.11`), la respuesta es **403 Forbidden**. La misma URL, con
nuestro User-Agent, devuelve **200**.

**Medido el 2026-12-03:** dos peticiones con `Python-urllib/3.11` → 403; dos con
`CARRO_DATA_VE/1.0.0 (+https://conduceapp.com)` → 200. Un User-Agent de
navegador real también devuelve 200.

**Regla:** toda petición envía `config.HTTP_USER_AGENT`. El cliente HTTP no
tiene opción de no enviarlo, y su autoverificación comprueba que la constante
no sea el UA por defecto de Python. El 403 tampoco es un límite de tasa ni un
fallo de red: si aparece, lo primero es mirar el User-Agent.

---

## 12 · En `/sale-prices` la primera lista NO es la de ventas

**Trampa.** `/landing/sale-prices` no devuelve una lista de ventas, sino un
objeto con tres claves:

```text
{
  "success": true,
  "data": {
    "models":  [ ... 169 resumenes por modelo ... ],
    "sales":   [ ... 480 ventas individuales ... ],
    "summary": { first_sale, last_sale, median_overall, models_count, total_sales }
  }
}
```

`data.models` son agregados por modelo (`brand`, `model`, `sales`, `median`,
`min`, `max`, `last_sale`, `year_from`, `year_to`) y **no** traen `slug`,
`price` ni `sold_date`. `data.sales` trae una venta por fila (`slug`, `url`,
`year`, `brand`, `model`, `version`, `vehicle_type`, `mileage`, `price`,
`sold_date`).

**Regla:** el camino hasta los registros se declara de forma explicita:
`("data",)` para el catalogo y `("data", "sales")` para las ventas. Nunca se
toma "la primera lista que aparezca": un cliente que coja `data.models` por
error creera que hay 169 ventas y no encontrara ni un `slug`.

**Medido el 2026-12-03:** catalogo 4.077 vehiculos, ventas 480, `models` 169.

---

## 13 · Lo que NO sabemos (y no hay que afirmar)

| Pregunta | Estado |
|---|---|
| ¿Por qué 35 vehículos tienen precio 0? | Desconocido. La API no lo explica. |
| ¿Por qué el Silverado tiene año 1415? | Desconocido. |
| ¿El Corolla 2029 es "modelo adelantado" o error? | Discutible. Hoy se cuenta como error (D-013). |
| ¿Quévehículos de los 8 sin ciudad son de Venezuela? | `country_id` viene null. No se puede afirmar que sean ascended. |
| ¿La de un vehículo significa venta? | No se puede afirmar sin cruce con `/sale-prices`. |

**Regla:** si no está medido con un comando sobre esta fuente, no se afirma. Una cifra de otro
proyecto del dueño no es una cifra de este.
