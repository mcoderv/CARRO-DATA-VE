# CONTRATO DE DATOS v1 — CARRO_DATA_VE 📋

**Versión del contrato:** v1  
**Fecha:** 2026-12-01  
**Estado:** Aprobado  
**Propietario:** Maryen Digital  
**Ingeniero/Auditor:** Qwen3.8  
**Documentos relacionados:** `docs/PLAN.md`, `docs/DECISIONES.md`, `docs/ARQUITECTURA.md`, `docs/REGLAS-CALIDAD.md`

---

## 1. PROPÓSITO

Este documento define **exactamente** qué campos contiene cada archivo JSON publicado, con qué tipo, qué significan y qué invariantes deben cumplirse.

Los tres JSON los arma `src/publicacion/reporte.py` (pieza 12) y los publica el orquestador
`src/main.py` (pieza 13), que antes de publicar comprueba que la base, `reporte_diario` y el
bloque `cambios_precio` digan lo mismo (D-049). El workflow de GitHub Actions (pieza 15) lo
dispara cada día a las 02:30 VET y también a mano (`workflow_dispatch`).

Es el acuerdo entre dos partes que no se hablan entre sí:

- **El pipeline** (Python) escribe estos archivos.
- **La web** (ver `docs/WEB.md`) los lee con `fetch()`.

Si este documento y el código no coinciden, el error está en el código. Si la web y este documento no coinciden, el error está en la web. En ningún caso se "adapta" el contrato sobre la marcha: se versiona.

---

## 2. REGLAS GENERALES DEL CONTRATO v1

### 2.1 Evolución aditiva

| Permitido | Prohibido |
|---|---|
| Añadir campos nuevos | Renombrar un campo existente |
| Añadir un bloque nuevo | Eliminar un campo existente |
| Cambiar el valor de un ejemplo | Cambiar el tipo de un campo |
| Redactar un campo opcional a `null` | Cambiar el nombre de un campo |

**Consecuencia práctica:** la web debe **ignorar los campos que no conozca**. Es lo que permite evolves el contrato sin redesplegar la página cada vez que se añade una métrica.

### 2.1.1 Estabilidad de nombres y etiquetas visibles (D-057)

Los **nombres de campos de este contrato son API pública estable**: no se renombran para no romper `latest.json`, `history.json`, `health.json`, la web publicada ni otros consumidores. Las **etiquetas visibles** de la web pueden cambiar sin renombrar claves; `desaparecidos` puede mostrarse como "Retirados" y `modelos` como "Modelos seleccionados".

| Nombre en el contrato (estable) | Etiqueta visible en la web |
|---|---|
| `desaparecidos` | Retirados |
| `desaparecidos_vendidos` | vendido(s) |
| `desaparecidos_retirados` | sin venta |
| `modelos` | Modelos seleccionados |

Cualquier renombre de campos internos exige una nueva versión del contrato (v2) o una decisión explícita; nunca por un cambio de copy (D-057).

### 2.2 Tipos y formatos

| Concepto | Formato | Ejemplo | Regla |
|---|---|---|---|
| Fecha de día | `AAAA-MM-DD` | `"2026-11-30"` | Siempre en hora **venezolana** (UTC-4) |
| Instante | ISO-8601 con `Z` | `"2026-11-30T06:31:42Z"` | Siempre en **UTC** |
| Conteo | Entero ≥ 0 | `3650` | Nunca `null`, nunca negativo |
| Dinero | Número (USD) | `24500` | Sin símbolo ni separador de miles |
| Mediana | Número o `null` | `24500` / `null` | `null` solo si no hay datos |
| Versión | Texto | `"v1"`, `"rules_v2"` | Texto, no número |
| Slug | Texto | `"toyota-corolla-2019-abc123"` | Identificador público de ConduceApp |

### 2.3 Reglas de valores

- Los conteos **nunca** son `null`. Si no hay datos, son `0`.
- Las medianas **pueden** ser `null`. La web debe mostrar "—" en ese caso.
- Los números no llevan separador de miles ni decimales innecesarios: `24500`, no `"24.500"` ni `24500.00`.
- Los arrays vacíos son `[]`, nunca `null` (excepto `movimiento` el primer día, ver §3.3).

### 2.4 URLs de consumo

| Archivo | URL |
|---|---|
| Reporte del día | `https://datosve.maryendigital.com/publico/latest.json` |
| Serie histórica | `https://datosve.maryendigital.com/publico/history.json` |
| Estado del pipeline | `https://datosve.maryendigital.com/publico/health.json` |

**CORS:** permitidos únicamente los orígenes `https://maryendigital.com` y `https://www.maryendigital.com` (GET + HEAD). La URL base `r2.dev` no se usa.

---

## 3. `latest.json` — REPORTE DEL DÍA

Es el archivo que consume la web para mostrar el reporte. Se escribe **solo en corridas exitosas**. Contiene 6 bloques.

### 3.1 Bloque `meta` — identificación del reporte

| Campo | Tipo | Obligatorio | Ejemplo | Significado |
|---|---|---|---|---|
| `contrato_version` | entero | Sí | `1` | Versión de este contrato |
| `fecha_reporte` | fecha | Sí | `"2026-11-30"` | Día VET al que corresponde el reporte |
| `generado_utc` | instante | Sí | `"2026-11-30T06:31:42Z"` | Cuándo se generó el archivo |
| `fecha_comparacion` | fecha o `null` | Sí | `"2026-11-29"` | El "ayer" **real** usado (último día exitoso) |
| `version_reglas` | texto | Sí | `"rules_v2"` | Reglas de calidad aplicadas |
| `version_pipeline` | texto | Sí | `"1.0.0"` | Versión del código del pipeline |
| `rango_mediana` | objeto | Sí | `{"min_usd":1000,"max_usd":500000}` | Rango de precios usado para la mediana |

**Sobre `fecha_comparacion`:** si el día anterior falló, se compara contra el **último día exitoso** y se declara aquí. La web puede mostrar "comparado contra el 28 nov (último día con datos)".

### 3.2 Bloque `mercado` — el estado del mercado hoy

| Campo | Tipo | Obligatorio | Ejemplo | Significado |
|---|---|---|---|---|
| `total_vehiculos` | entero | Sí | `3650` | Vehículos activos en el catálogo |
| `sin_errores` | entero | Sí | `3600` | Sin ningún ERROR (incluye los que solo tienen advertencias) |
| `con_errores` | entero | Sí | `50` | Con al menos un ERROR (cada vehículo cuenta una vez) |
| `con_advertencias` | entero | Sí | `210` | Con al menos una ADVERTENCIA (subconjunto de `sin_errores`) |
| `mediana_pedido_usd` | número o `null` | Sí | `24500` | Mediana del precio pedido dentro del rango |
| `mediana_cierre_usd` | número o `null` | Sí | `15900` | Mediana del precio de cierre real (testigo externo) |
| `ventas_reales_total` | entero | Sí | `470` | Ventas presentes en el feed ese día |
| `base_mediana` | entero | Sí | `3200` | Vehículos que entran en el cálculo de la mediana de precio pedido (el tamaño de la muestra). Es `0` si ningún vehículo cumple el rango |

### 3.3 Bloque `movimiento` — comparación con el día anterior

| Campo | Tipo | Obligatorio | Ejemplo | Significado |
|---|---|---|---|---|
| `nuevos` | entero | Sí | `18` | Vehículos vistos por primera vez |
| `desaparecidos` | entero | Sí | `12` | Vehicles que estaban ayer y hoy no |
| `desaparecidos_vendidos` | entero | Sí | `5` | De los desaparecidos, venta confirmada |
| `desaparecidos_retirados` | entero | Sí | `7` | De los desaparecidos, retirado sin venta |

**El bloque completo es `null` el primer día** (no existe un "ayer" contra el que comparar). No es un objeto con ceros: es `null`.

### 3.4 Bloque `cambios_precio` — eventos de precio

| Campo | Tipo | Obligatorio | Ejemplo | Significado |
|---|---|---|---|---|
| `total` | entero | Sí | `23` | Vehículos que cambiaron de precio |
| `bajadas` | entero | Sí | `15` | Cambios a la baja |
| `subidas` | entero | Sí | `8` | Cambios al alza |

### 3.5 Bloque `modelos` — modelos vigilados

Es un **array**, siempre en el orden definido en `config.py`. Hoy: 9 modelos seleccionados (Toyota Corolla, Toyota 4Runner, Toyota Fortuner, Toyota Land Cruiser, Toyota Corolla Cross, Toyota Hilux, Chevrolet Aveo, Ford Explorer y Chevrolet Optra; definidos en `src/config.py`, D-058). Si no hay modelos configurados, el array es `[]`.

| Campo | Tipo | Obligatorio | Ejemplo | Significado |
|---|---|---|---|---|
| `marca` | texto | Sí | `"Toyota"` | Marca vigilada |
| `modelo` | texto | Sí | `"Corolla"` | Modelo vigilado |
| `activos` | entero | Sí | `312` | Vehículos del modelo hoy |
| `nuevos` | entero | Sí | `6` | Nuevos del día |
| `desaparecidos` | entero | Sí | `4` | Desaparecidos del día |
| `desaparecidos_vendidos` | entero | Sí | `3` | Con venta confirmada |
| `desaparecidos_retirados` | entero | Sí | `1` | Sin venta confirmada |
| `mediana_pedido_usd` | número o `null` | Sí | `18500` | Mediana de precio pedido del modelo |

**El primer día:** sin un catálogo de ayer con el que comparar, el bloque `movimiento` va en `null` (sección 3.3) y los cuatro campos de movimiento de cada fila de aquí van en `0`, porque el contrato los exige enteros. La web los ignora cuando `movimiento` es `null`.

### 3.6 Bloque `calidad` — desglose por regla

Es un **array** con una entrada por cada regla que activó **al menos un vehículo**. Las reglas que no detectaron nada **no aparecen**. Se ordena por código de regla ascendente.

| Campo | Tipo | Obligatorio | Ejemplo | Significado |
|---|---|---|---|---|
| `codigo` | texto | Sí | `"R03"` | Código de la regla (R01–R14) |
| `nivel` | texto | Sí | `"error"` | `"error"` o `"advertencia"` (en minúsculas) |
| `vehiculos_afectados` | entero | Sí | `1` | Cuántos vehículos la activaron |
| `ejemplos` | array de texto | Sí | `["toyota-hilux-2020-abc"]` | Hasta 3 slugs de ejemplo |

**Los slugs son públicos**: la web puede enlazar cada ejemplo a `https://conduceapp.com/listing/{slug}`.

**Origen en D1:** estos cuatro campos salen de la tabla `reglas_diarias`. El campo `codigo` corresponde a la columna `codigo_regla`; el mapeo lo resuelve `publicacion/reporte.py` al armar el JSON.

### 3.7 Ejemplo completo de `latest.json`

```json
{
  "meta": {
    "contrato_version": 1,
    "fecha_reporte": "2026-11-30",
    "generado_utc": "2026-11-30T06:31:42Z",
    "fecha_comparacion": "2026-11-29",
    "version_reglas": "rules_v2",
    "version_pipeline": "1.0.0",
    "rango_mediana": { "min_usd": 1000, "max_usd": 500000 }
  },
  "mercado": {
    "total_vehiculos": 3650,
    "sin_errores": 3600,
    "con_errores": 50,
    "con_advertencias": 210,
    "mediana_pedido_usd": 24500,
    "mediana_cierre_usd": 15900,
    "ventas_reales_total": 470,
    "base_mediana": 3200
  },
  "movimiento": {
    "nuevos": 18,
    "desaparecidos": 12,
    "desaparecidos_vendidos": 5,
    "desaparecidos_retirados": 7
  },
  "cambios_precio": { "total": 23, "bajadas": 15, "subidas": 8 },
  "modelos": [
    {
      "marca": "Toyota",
      "modelo": "Corolla",
      "activos": 312,
      "nuevos": 6,
      "desaparecidos": 4,
      "desaparecidos_vendidos": 3,
      "desaparecidos_retirados": 1,
      "mediana_pedido_usd": 18500
    },
    {
      "marca": "Toyota",
      "modelo": "4Runner",
      "activos": 58,
      "nuevos": 1,
      "desaparecidos": 0,
      "desaparecidos_vendidos": 0,
      "desaparecidos_retirados": 0,
      "mediana_pedido_usd": 42000
    }
  ],
  "calidad": [
    {
      "codigo": "R03",
      "nivel": "error",
      "vehiculos_afectados": 1,
      "ejemplos": ["chevrolet-silverado-1415-abc123"]
    },
    {
      "codigo": "R09",
      "nivel": "error",
      "vehiculos_afectados": 3,
      "ejemplos": ["toyota-hilux-2020-xyz", "suzuki-baleno-2025-def"]
    },
    {
      "codigo": "R10",
      "nivel": "advertencia",
      "vehiculos_afectados": 12,
      "ejemplos": ["vehiculo-alquiler-100-usd-aaa"]
    }
  ]
}
```

### 3.8 Invariantes verificadas por la web

| Invariante | Significado |
|---|---|
| `total_vehiculos = sin_errores + con_errores` | El binario cuadra |
| `con_advertencias ≤ sin_errores` | Las advertencias son un subconjunto |
| `desaparecidos = desaparecidos_vendidos + desaparecidos_retirados` | El desglose es completo |
| `cambios_precio.total = bajadas + subidas` | El desglose de precios cuadra |
| `movimiento` es `null` **solo** si `fecha_comparacion` es `null` | Coherencia del primer día |
| `mediana_pedido_usd` no nula implica `base_mediana > 0` | Si hay mediana, hay muestra |

**La web no debe fallar si una invariante no se cumple**: debe mostrar el dato y registrar el fallo, no ocultar la cifra.

---

## 4. `history.json` — SERIE HISTÓRICA

Es la fuente de las gráficas de tendencias. Un día por fila, **solo días exitosos**.

### 4.1 Estructura

| Campo | Tipo | Descripción |
|---|---|---|
| `meta` | objeto | `contrato_version`, `generado_utc`, `dias` (número de filas de la serie) |
| `serie` | array | Una fila por día exitoso, **ordenada por fecha ascendente** |

### 4.2 Campos de cada fila de la serie

Los nombres coinciden exactamente con los del bloque `mercado` más los del bloque `movimiento`, para que la web pueda reutilizar el mismo renderizador:

`fecha`, `total_vehiculos`, `sin_errores`, `con_errores`, `con_advertencias`, `mediana_pedido_usd`, `mediana_cierre_usd`, `nuevos`, `desaparecidos`, `desaparecidos_vendidos`, `desaparecidos_retirados`, `cambios_bajadas`, `cambios_subidas`, `modelos`.

El array `modelos` de cada fila tiene la misma estructura que en `latest.json`.

### 4.3 Ejemplo

```json
{
  "meta": { "contrato_version": 1, "generado_utc": "2026-11-30T06:31:45Z", "dias": 2 },
  "serie": [
    {
      "fecha": "2026-11-29",
      "total_vehiculos": 3645,
      "sin_errores": 3598,
      "con_errores": 47,
      "con_advertencias": 205,
      "mediana_pedido_usd": 24300,
      "mediana_cierre_usd": 15800,
      "nuevos": 21,
      "desaparecidos": 13,
      "desaparecidos_vendidos": 6,
      "desaparecidos_retirados": 7,
      "cambios_bajadas": 14,
      "cambios_subidas": 9,
      "modelos": [
        { "marca": "Toyota", "modelo": "Corolla", "activos": 308, "nuevos": 4, "desaparecidos": 3,
          "desaparecidos_vendidos": 2, "desaparecidos_retirados": 1, "mediana_pedido_usd": 18400 }
      ]
    },
    {
      "fecha": "2026-11-30",
      "total_vehiculos": 3650,
      "sin_errores": 3600,
      "con_errores": 50,
      "con_advertencias": 210,
      "mediana_pedido_usd": 24500,
      "mediana_cierre_usd": 15900,
      "nuevos": 18,
      "desaparecidos": 12,
      "desaparecidos_vendidos": 5,
      "desaparecidos_retirados": 7,
      "cambios_bajadas": 15,
      "cambios_subidas": 8,
      "modelos": [
        { "marca": "Toyota", "modelo": "Corolla", "activos": 312, "nuevos": 6, "desaparecidos": 4,
          "desaparecidos_vendidos": 3, "desaparecidos_retirados": 1, "mediana_pedido_usd": 18500 }
      ]
    }
  ]
}
```

### 4.4 Tamaño y crecimiento

- Tamaño estimado: **~200 KB/año**.
- El archivo se reescribe **completo** en cada corrida. Es la fuente de verdad de la serie, no un log incremental.
- Cuando el tamaño lo vuelva incómodo o el JSON sea antiguo, se particiona por año: `history-2027.json`, `history-2028.json`. La partición **no rompe el contrato**: `history.json` sigue siendo el archivo principal y sigue siendo válido.
- Los **días fallidos no aparecen** en la serie. El hueco es visible: si el 28 no está, el 29 está.

---

## 5. `health.json` — ESTADO DEL PIPELINE

Es el archivo que vigila UptimeRobot. Se escribe en **toda** corrida, incluso las fallidas.

| Campo | Tipo | Obligatorio | Ejemplo | Significado |
|---|---|---|---|---|
| `estado` | texto | Sí | `"ok"` | `"ok"` o `"fallo"`. Único valor que dispara la alerta |
| `fecha_ultimo_reporte` | fecha o `null` | Sí | `"2026-11-30"` | Último día con reporte exitoso |
| `ultimo_exito_utc` | instante o `null` | Sí | `"2026-11-30T06:31:42Z"` | Cuándo terminó la última corrida exitosa |
| `ultimo_intento_utc` | instante | Sí | `"2026-11-30T06:31:42Z"` | Cuándo empezó esta corrida |
| `mensaje_error` | texto o `null` | Sí | `null` | Descripción del fallo; `null` si `estado` es `"ok"` |
| `version_pipeline` | texto | Sí | `"1.0.0"` | Versión del código |

### 5.1 Ejemplos

**Corrida exitosa:**
```json
{
  "estado": "ok",
  "fecha_ultimo_reporte": "2026-11-30",
  "ultimo_exito_utc": "2026-11-30T06:31:42Z",
  "ultimo_intento_utc": "2026-11-30T06:30:11Z",
  "mensaje_error": null,
  "version_pipeline": "1.0.0"
}
```

**Corrida fallida:**
```json
{
  "estado": "fallo",
  "fecha_ultimo_reporte": "2026-11-29",
  "ultimo_exito_utc": "2026-11-29T06:31:42Z",
  "ultimo_intento_utc": "2026-11-30T06:30:11Z",
  "mensaje_error": "TimeoutError: /landing/catalog no respondió en 30 s tras 3 reintentos",
  "version_pipeline": "1.0.0"
}
```

### 5.2 Monitor de UptimeRobot

| Propiedad | Valor |
|---|---|
| Tipo | Keyword monitor |
| URL | `https://datosve.maryendigital.com/publico/health.json` |
| Intervalo | 5 minutos |
| Keyword de alerta | `fallo` |
| Condición | Estado `fallo` |

**Nota de robustez:** el monitor busca la cadena `fallo` en el cuerpo. `mensaje_error` describe el fallo real, pero **la palabra que dispara la alerta es siempre el valor de `estado`**.

### 5.3 Riesgo residual

Si el cron de GitHub no llega a dispararse, `health.json` **no se escribe** y el monitor ve el archivo viejo (con `estado: "ok"`), sin alertar. Este riesgo está documentado en `PLAN.md` (mitigación futura: heartbeat externo) y en `DECISIONES.md` (D-008).

---

## 6. RESUMEN MAESTRO DE CAMPOS

| Archivo | Bloque | Campos | Obligatorios |
|---|---|---|---|
| `latest.json` | `meta` | 7 | 7 |
| `latest.json` | `mercado` | 8 | 8 |
| `latest.json` | `movimiento` | 4 | 4 (o el bloque es `null`) |
| `latest.json` | `cambios_precio` | 3 | 3 |
| `latest.json` | `modelos[]` | 8 | 8 por modelo |
| `latest.json` | `calidad[]` | 4 | 4 por regla |
| `history.json` | `meta` | 3 | 3 |
| `history.json` | `serie[]` | 14 | 14 por día |
| `health.json` | raíz | 6 | 6 |

**Total de campos del contrato v1: 57.** (`base_mediana` se añadió al bloque `mercado` el
2026-12-09, decisión D-038. v1 es aditivo: añadir un campo no rompe el contrato.) Todos obligatorios salvo los marcados explícitamente como `null` permitted (`mediana_pedido_usd`, `mediana_cierre_usd`, `mediana_pedido_usd` de cada modelo, `fecha_comparacion`, `mensaje_error`, `fecha_ultimo_reporte`, `ultimo_exito_utc`).

---

## 7. VERSIONADO Y EVOLUCIÓN

| Cambio | Versión | Acción |
|---|---|---|
| Añadir un campo | v1 (aditivo) | Se publica de inmediato; la web lo ignora hasta que lo use |
| Añadir un bloque | v1 (aditivo) | Se publica de inmediato |
| Cambiar un tipo | **v2** | Se crea `latest.v2.json` en paralelo; la web migra y luego se retira v1 |
| Renombrar o eliminar | **v2** | Igual: convivencia y migración explícita |
| Cambiar la semántica de un campo | **v2** | Es el cambio más peligroso: altera el significado sin cambiar la forma |

**Proceso para una v2:**
1. Proponer el cambio con justificación en `DECISIONES.md`.
2. Documentar el nuevo contrato en una versión nueva de este archivo.
3. Publicar v1 y v2 **simultáneamente** durante el período de transición.
4. Migrar la web.
5. Retirar v1 solo cuando la web no la use.

---

## 8. GUÍA DE CONSUMO PARA LA WEB

Checklist para quien implemente el `fetch()`:

- [ ] Leer `latest.json` al cargar la página y refrescarlo cada 15 minutos.
- [ ] Formatear los números con locale `es-VE` (separador de miles con punto).
- [ ] Mostrar "—" cuando una mediana sea `null`.
- [ ] Si `base_mediana` es `0`, no hay muestra: la mediana de pedido no se publica.
- [ ] Si `meta.movimiento` (o el bloque `movimiento`) sea `null`, no mostrar la sección de movimiento.
- [ ] Si `fecha_reporte` sea más de 48 horas antigua, mostrar el aviso de "datos desactualizados".
- [ ] Si `fecha_comparacion` sea distinta de ayer, indicar contra qué fecha se comparó.
- [ ] Enlazar los slugs de `calidad[].ejemplos` a `https://conduceapp.com/listing/{slug}`.
- [ ] No romper la web si un campo nuevo aparece: **ignorar lo desconocido**.
- [ ] No romper la web si el fetch falla: mostrar el estado anterior y una nota.
- [ ] El selector ES/EN actual **no se toca**: el reporte se muestra en español por ahora.

---

## 9. CASOS LÍMITE

| Caso | Comportamiento esperado |
|---|---|
| Primer día sin histórico | `movimiento` es `null`; `fecha_comparacion` es `null`; la serie tiene 1 fila |
| Corrida fallida | `health.json` dice `fallo`; `latest.json` **no se escribe**; `history.json` no cambia |
| El feed de ventas llega vacío | `ventas_reales_total` = 0, `mediana_cierre_usd` = `null`, `desaparecidos_vendidos` = 0 |
| Ningún vehículo cumple el rango de la mediana | `mediana_pedido_usd` = `null`, `base_mediana` = 0 |
| Ninguna regla se activa | `calidad` = `[]` |
| Sin modelos vigilados | `modelos` = `[]` |
| Un vehículo viola 3 reglas | Cuenta **una vez** en `con_errores`; aparece en las 3 entradas de `calidad` |
| Reejecución del mismo día | El archivo se sobrescribe con contenido equivalente; `history.json` no duplica la fecha |

---

**Fin del documento CONTRATO-DATOS.md**  
**Próximo paso:** las 16 piezas están cerradas y la web está activa en `https://datos.maryendigital.com/` (pieza 16, 2026-12-16); D-055 (reproceso de 2026-12-11 a 2026-12-15) está ejecutada y aceptada y la serie de 6 días no tiene cifras viejas; P-002 es riesgo aceptado y P-001/P-005 quedan aparcadas. El detalle está en `docs/WEB.md` y el estado completo en `docs/PENDIENTE.md`.
