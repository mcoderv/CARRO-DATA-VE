# WEB — la parte web de CARRO_DATA_VE 🌐

> **Documento de la pieza 16.** La web de CARRO_DATA_VE: qué se construye, dónde vive y contra qué
> datos. Lo lee quien construya la web, el owner y el auditor.
>
> **La pieza 16 es la web.** El pipeline (piezas 1–15, 15 de 16) ya está vivo y publica los tres
> JSON del contrato v1; el cron está configurado, pero su disparo a las 02:30 VET aún no se ha
> observado. Lo que falta es la página que los lee.
>
> Se apoya en `docs/CONTRATO-DATOS.md` (los 57 campos y las reglas de lectura) y en la decisión
> **D-051** de `docs/DECISIONES.md` (repo nuevo, subdominio nuevo y ampliación del CORS).

---

## 1 · Qué es este documento y quién lo lee

Este documento describe **la parte web de CARRO_DATA_VE: qué se construye, dónde y contra qué
datos**. No describe el pipeline: para eso están `docs/ARQUITECTURA.md` y `docs/PENDIENTE.md`.

- **La pieza 16 es la web.** Es la única pieza que falta de las 16 del proyecto.
- **El pipeline ya está vivo y publica.** Las piezas 1–15 están hechas: el workflow
  `reporte-diario` corre a las 02:30 VET y escribe `latest.json`, `history.json` y `health.json`
  en el bucket público.
- **Quién lo lee:** quien construya la web, el owner que la encarga y el auditor que revisa que la
  página cumpla el contrato de datos.

---

## 2 · Decisión y su fecha

**Fecha de la decisión: 2026-12-12 (VET).** Queda registrada como **D-051** en
`docs/DECISIONES.md`.

La decisión es esta:

1. La web vive en un **repositorio nuevo y dedicado**, creado para esto. No se reutiliza
   `maryendigital_page` (el landing "en construcción" de la agencia) ni se mete dentro de
   CARRO_DATA_VE, que queda solo como pipeline.
2. La web se publica en un **subdominio nuevo** del dominio de la agencia:
   `https://datos.maryendigital.com`. Es un origen **distinto** del de los JSON
   (`https://datosve.maryendigital.com`), así que el CORS del bucket hay que **ampliarlo**.
3. El Worker `maryendigital` (que sirve `maryendigital.com`) **no se toca**. Tampoco se usa
   `r2.dev`.

Antes de esta decisión, varios documentos decían que la web iba en `maryendigital.com`. Eso ya no
es cierto: la web va en `datos.maryendigital.com` y los documentos remiten aquí.

---

## 3 · Dónde vive

| Dato | Valor |
|---|---|
| Repositorio | `mcoderv/CARRO-DATA-WEB` |
| Visibilidad | **público** |
| Quién lo crea | **El owner.** El agente no crea repositorios ni escribe en GitHub |
| Despliegue | **Cloudflare Pages**, conectado a ese repositorio |
| URL de la web | `https://datos.maryendigital.com` |

El owner crea el repositorio nuevo, conecta Cloudflare Pages y apunta el subdominio
`datos.maryendigital.com` a ese proyecto de Pages. El agente le entrega los archivos con su ruta
exacta y su sha256; el commit y el push los hace el owner.

**NO se toca:**

- **`maryendigital_page`**: es el landing "en construcción" de la agencia. No es la web de datos.
- **El Worker `maryendigital`**: sigue sirviendo `maryendigital.com` tal como está hoy.

---

## 4 · De dónde salen los datos

La web es estática: no tiene backend. Lee tres archivos JSON públicos con `fetch()`.

| Archivo | URL | Qué es |
|---|---|---|
| `latest.json` | `https://datosve.maryendigital.com/publico/latest.json` | Reporte completo del **último día exitoso** (6 bloques del contrato v1) |
| `history.json` | `https://datosve.maryendigital.com/publico/history.json` | Serie histórica compacta, **solo con días exitosos** |
| `health.json` | `https://datosve.maryendigital.com/publico/health.json` | Estado del pipeline (`ok` o `fallo`) para el monitor |

**Reglas de lectura de los tres archivos:**

- **`latest.json` se reescribe cada día con el último día exitoso.** No es un histórico: si el
  reporte de hoy es el del 2026-12-11, el día anterior (2026-12-10) se lee de `history.json`, no
  de `latest.json`.
- **`history.json` solo trae días exitosos.** Un día fallido **no aparece**: el hueco es visible y
  honesto, no se rellena con ceros.
- **`health.json` se escribe en toda corrida, incluso en las fallidas.** Es el archivo que vigila
  UptimeRobot; `estado = "fallo"` es lo que dispara la alerta.
- Las tres URLs respondieron **HTTP 200** en las mediciones del **2026-12-11 y el 2026-12-12**.

---

## 5 · El CORS y lo que implica

El bucket `conduce-publico` está conectado a `datosve.maryendigital.com`. Como la web vive en otro
origen (`https://datos.maryendigital.com`), el navegador aplica **CORS** y el bucket tiene que
autorizar ese origen.

**CORS real medido el 2026-12-09 (D-039):**

- Orígenes permitidos: `https://maryendigital.com` y `https://www.maryendigital.com`.
- Métodos: solo `GET` y `HEAD`.
- `ORIGENES_CORS` en `src/config.py` refleja exactamente esa lista.

El origen de la web nueva, `https://datos.maryendigital.com`, **no está en esa lista**. Hay que
añadirlo. Es un cambio de **código + infraestructura** y exige la orden del owner; el agente lo
documenta, no lo ejecuta.

### 5.1 · Cambio pendiente en el código

En `src/config.py`, añadir el origen nuevo a la tupla `ORIGENES_CORS` para que la constante siga
reflejando el CORS real (D-039):

```text
("https://maryendigital.com", "https://www.maryendigital.com", "https://datos.maryendigital.com")
```

La constante es **declarativa**: ningún código la consume. Aun así se mantiene alineada con el
bucket para que la documentación y la infraestructura no se contradigan.

### 5.2 · Cambio pendiente en el bucket

El owner ejecuta estos comandos (el formato es el de la **API de Workers** de `wrangler`, no el
`put-bucket-cors` de S3):

```cmd
python -c "import json,pathlib; pathlib.Path('cors.json').write_text(json.dumps({'rules':[{'allowed':{'origins':['https://maryendigital.com','https://www.maryendigital.com','https://datos.maryendigital.com'],'methods':['GET','HEAD']}}]}, indent=2), encoding='utf-8')"
wrangler r2 bucket cors set conduce-publico --file cors.json --env-file .env --force
wrangler r2 bucket cors list conduce-publico --env-file .env
```

El primer comando escribe `cors.json` en el directorio actual. **Ese archivo no se versiona**:
ejecuta los comandos desde una carpeta temporal o bórralo después.

El `cors list` final debe mostrar los **tres** orígenes y solo `GET` y `HEAD`. Si falta el origen
nuevo, la web no funciona aunque el código sea correcto.

### 5.3 · El síntoma si se olvida

El navegador bloquea el `fetch()` por CORS y **la página se ve vacía, sin un error visible**. No es
un fallo del pipeline ni del JSON: es el navegador negándose a entregar la respuesta a un origen no
autorizado. Por eso este cambio **no es opcional**.

---

## 6 · Qué muestra la página y su criterio de aceptación

La página muestra **los números del día** que vienen en `latest.json`:

1. **Bloque `mercado`:** `total_vehiculos`, `sin_errores`, `con_errores`, `con_advertencias`, las
   dos medianas (`mediana_pedido_usd` y `mediana_cierre_usd`), `ventas_reales_total` y
   `base_mediana`.
2. **Bloque `modelos`:** el desglose de los modelos vigilados (Toyota Corolla y Toyota 4Runner):
   `activos`, `nuevos`, `desaparecidos`, `desaparecidos_vendidos`, `desaparecidos_retirados` y
   `mediana_pedido_usd`.
3. **Bloque `calidad`:** una fila por regla activada, con `codigo`, `nivel`,
   `vehiculos_afectados` y `ejemplos`.
4. **Aviso de "datos desactualizados":** aparece de forma **visible** cuando
   `meta.fecha_reporte` tiene **más de 48 h** respecto del momento de la visita.

**Criterio de cierre de la pieza 16 (literal):**

- [ ] La web carga `latest.json` sin error de CORS.
- [ ] Muestra los bloques `mercado`, `modelos` y `calidad` con los números del día.
- [ ] El aviso de "datos desactualizados" aparece cuando `meta.fecha_reporte` tiene más de 48 h.

---

## 7 · Reglas de lectura que la web DEBE respetar

Estas reglas **ya están escritas** en `docs/CONTRATO-DATOS.md`; aquí solo se citan, no se
reescriben:

- **Ignorar los campos que no conozca.** El contrato v1 es aditivo: pueden aparecer campos nuevos
  sin que la página se rompa (`CONTRATO-DATOS.md` §2.1).
- **Mostrar "—" cuando una mediana sea `null`.** Nunca un `0` falso ni un hueco (`§2.3` y `§8`).
- **No ocultar una cifra si se rompe una invariante.** Si una invariante no se cumple, la web
  muestra el dato y **registra el fallo**; no lo esconde (`§3.8`).
- **Los slugs son públicos:** cada ejemplo de `calidad[].ejemplos` se puede enlazar a
  `https://conduceapp.com/listing/{slug}` (`§3.6`).
- **El primer día, `movimiento` va en `null`** y `meta.fecha_comparacion` declara contra qué día
  se comparó. La web no muestra la sección de movimiento cuando el bloque es `null` (`§3.1`,
  `§3.3` y `§8`).

---

## 8 · Qué NO se toca

- **El Worker `maryendigital`.** Sigue sirviendo `maryendigital.com`; no se modifica ni se
  redirige.
- **`maryendigital_page`.** Es el landing de la agencia; no es la web de datos.
- **`r2.dev`.** No se usa como URL de consumo.
- **El bucket crudo `conduce-raw`.** No tiene dominio público y la web no lo lee.
- **Los secretos.** Van como Secrets del repositorio de la web si algún día hacen falta; **nunca**
  en el código, ni en el repo, ni en el chat, ni en la página.

---

## 9 · Estado al escribir

**Lo que ya está publicado** (medido con peticiones el **2026-12-12**, consultado en D1 tabla
`reporte_diario`):

- Los tres JSON responden **HTTP 200** en `https://datosve.maryendigital.com/publico/`.
- El primer reporte publicado es el del **2026-12-11** (corrida `deabc27a` a las 23:48 UTC):
  **4.295** vehículos, **4.230** sin errores, **65** con errores, **1.625** con advertencias,
  mediana de pedido **$26.000**, mediana de cierre **$16.137,50**, **514** ventas reales y
  `base_mediana` **4.229**, 21 bajadas y 3 subidas de precio.
- El segundo reporte es el del **2026-12-12** (corrida `1abba5bd` a las 15:53 UTC, manual):
  **4.279** vehículos, **4.214** sin errores, **65** con errores, **1.617** con advertencias,
  mediana de pedido **$26.000**, mediana de cierre **$16.000**, **515** ventas reales y
  `base_mediana` **4.213**, nuevos 1, desaparecidos 57, vendidos 1, retirados 56, cambios 0/0.
- Desglose de modelos vigilados (2026-12-12): **Corolla 316 activos** (mediana **$28.500**) y
  **4Runner 295** (mediana **$75.000**).
- La serie (`history.json`) tiene **2 puntos**: `["2026-12-11","2026-12-12"]`.

**Lo que todavía NO hay (pendiente de tercer día):**

- `movimiento` con datos para 2026-12-13 en adelante.
- `cambios_precio` distinto de 0 para 2026-12-13 en adelante.

**Notas técnicas medidas el 2026-12-12 (PC del owner):**

- **403 / User-Agent**: `curl`/`urllib` con User-Agent de navegador = 200; User-Agent por defecto
  de Python = 403; IP de centro de datos = 403 incluso con User-Agent de navegador. El cliente
  HTTP (`src/extracto/cliente_api.py`) usa UA de navegador.
- **Cron 2026-12-12 no disparó**: el cron `30 6 * * *` (06:30 UTC = 02:30 VET) configurado en el
  workflow no ejecutó la corrida del 2026-12-12; la corrida existente es manual (`workflow_dispatch`
  a las 15:53 UTC).

Las cifras son una **foto** de un día, no un contrato: la fuente es un estado vivo y se mueve.
Lo que debe reproducirse son las invariantes, no los números.

---

**Fin del documento WEB.md**
