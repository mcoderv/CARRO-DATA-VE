# WEB — la parte web de CARRO_DATA_VE 🌐

> **Documento de la pieza 16.** La web de CARRO_DATA_VE: qué se construye, dónde vive y contra qué
> datos. Lo lee quien construya la web, el owner y el auditor.
>
> **La pieza 16 es la web.** El pipeline (piezas 1–15; D-053 aceptada) ya está vivo y publica los
> tres JSON del contrato v1; el cron está configurado, pero su disparo a las 02:30 VET aún no se ha
> observado. La web está activa en `https://datos.maryendigital.com/` (pieza 16 hecha el
> 2026-12-16; D-054).
>
> Se apoya en `docs/CONTRATO-DATOS.md` (los 57 campos y las reglas de lectura) y en las decisiones
> **D-051** (repo nuevo, subdominio nuevo y ampliación del CORS) y **D-054** (hosting con
> Cloudflare Worker `carro-data-web-ve` conectado a Git).

---

## 1 · Qué es este documento y quién lo lee

Este documento describe **la parte web de CARRO_DATA_VE: qué se construye, dónde y contra qué
datos**. No describe el pipeline: para eso están `docs/ARQUITECTURA.md` y `docs/PENDIENTE.md`.

- **La pieza 16 es la web.** Quedó hecha el 2026-12-16: está activa en
  `https://datos.maryendigital.com/` y consume los tres JSON del contrato v1.
- **El pipeline ya está vivo y publica.** Las piezas 1–15 y D-053 están hechas: el workflow
  `reporte-diario` está configurado para las 02:30 VET y escribe `latest.json`, `history.json` y
  `health.json` en el bucket público.
- **Quién lo lee:** quien construya la web, el owner que la encarga y el auditor que revisa que la
  página cumpla el contrato de datos.

---

## 2 · Decisión y su fecha

**Fecha de la decisión: 2026-12-12 (VET) para D-051 y 2026-12-16 para D-054.** Quedan
registradas en `docs/DECISIONES.md`.

La decisión es esta:

1. La web vive en un **repositorio nuevo y dedicado**, creado para esto: `mcoderv/CARRO_DATA_WEB_VE`
   (público, rama `main`). No se reutiliza `maryendigital_page` (el landing "en construcción" de
   la agencia) ni se mete dentro de CARRO_DATA_VE, que queda solo como pipeline.
2. La web se publica en un **subdominio nuevo** del dominio de la agencia:
   `https://datos.maryendigital.com`. Es un origen **distinto** del de los JSON
   (`https://datosve.maryendigital.com`), así que el CORS del bucket hay que **ampliarlo**.
3. El Worker `maryendigital` (que sirve `maryendigital.com`) **no se toca**. Tampoco se usa
   `r2.dev`.
4. **D-054 (2026-12-16):** el hosting es el **Cloudflare Worker `carro-data-web-ve`** con
   Workers Assets/Builds conectado a Git y al repo `mcoderv/CARRO_DATA_WEB_VE` (rama `main`),
   con el asistente de "Comando de compilación" vacío, deploy `npx wrangler deploy` y carpeta de
   assets `./public`. Sustituye solo la parte de hosting de D-051 (Cloudflare Pages); el resto de
   D-051 sigue vigente. Sin pagos.

Antes de esta decisión, varios documentos decían que la web iba en `maryendigital.com`. Eso ya no
es cierto: la web va en `datos.maryendigital.com` y los documentos remiten aquí.

---

## 3 · Dónde vive

| Dato | Valor |
|---|---|
| Repositorio | `mcoderv/CARRO_DATA_WEB_VE` |
| Visibilidad | **público** |
| Rama | `main` |
| Quién lo crea | **El owner.** El agente no crea repositorios ni escribe en GitHub |
| Despliegue | **Cloudflare Worker `carro-data-web-ve`** (Workers Assets/Builds) conectado a Git; build command vacío, deploy `npx wrangler deploy` |
| Carpeta de assets | `./public` (configurada en `wrangler.jsonc`) |
| URL de la web | `https://datos.maryendigital.com` |

El owner creó el Worker conectado al repositorio y apunta el subdominio `datos.maryendigital.com`
a ese Worker. El agente le entrega los archivos con su ruta exacta y su sha256; el commit y el
push los hace el owner.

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
- Las tres URLs respondieron **HTTP 200** en las mediciones del **2026-12-11, el 2026-12-12 y el 2026-12-16**.

---

## 5 · El CORS y lo que implica

El bucket `conduce-publico` está conectado a `datosve.maryendigital.com`. Como la web vive en otro
origen (`https://datos.maryendigital.com`), el navegador aplica **CORS** y el bucket tiene que
autorizar ese origen.

**CORS real aplicado el 2026-12-16 (D-039 + D-054):**

- Orígenes permitidos en el bucket: `https://maryendigital.com`, `https://www.maryendigital.com`
  y `https://datos.maryendigital.com`.
- Métodos: solo `GET` y `HEAD`.
- Medido el 2026-12-09 (D-039) con los dos primeros orígenes; el 2026-12-16 el owner añadió
  `https://datos.maryendigital.com` con `wrangler` y `wrangler r2 bucket cors list` confirmó los
  tres orígenes con `GET` y `HEAD`.
- Verificado en vivo: `Access-Control-Allow-Origin: https://datos.maryendigital.com` en 6 de 6
  peticiones a `latest.json`.

### 5.1 · Cambio en el código (hecho)

En `src/config.py`, la tupla `ORIGENES_CORS` ya incluye el origen nuevo (D-051, D-054):

```text
("https://maryendigital.com", "https://www.maryendigital.com", "https://datos.maryendigital.com")
```

La constante es **declarativa**: ningún código la consume. Ya coincide con el CORS aplicado en el
bucket (§5.2).

### 5.2 · Cambio en el bucket (aplicado el 2026-12-16)

El owner aplicó estos comandos (el formato es el de la **API de Workers** de `wrangler`, no el
`put-bucket-cors` de S3):

```cmd
python -c "import json,pathlib; pathlib.Path('cors.json').write_text(json.dumps({'rules':[{'allowed':{'origins':['https://maryendigital.com','https://www.maryendigital.com','https://datos.maryendigital.com'],'methods':['GET','HEAD']}}]}, indent=2), encoding='utf-8')"
wrangler r2 bucket cors set conduce-publico --file cors.json --env-file .env --force
wrangler r2 bucket cors list conduce-publico --env-file .env
```

El primer comando escribe `cors.json` en el directorio actual. **Ese archivo no se versiona**:
ejecuta los comandos desde una carpeta temporal o bórralo después.

El `cors list` mostró los **tres** orígenes y solo `GET` y `HEAD` (aplicado el 2026-12-16).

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
2. **Bloque `modelos`:** el desglose de los 9 modelos seleccionados (Toyota Corolla, Toyota 4Runner, Toyota Fortuner, Toyota Land Cruiser, Toyota Corolla Cross, Toyota Hilux, Chevrolet Aveo, Ford Explorer y Chevrolet Optra; lista en `src/config.py`, D-058). La web muestra las 9 tarjetas en rejilla 3x3 sin botón "Ver todos" (`MAX_MODELOS_VISIBLES = 9` en `public/index.html`);
   `activos`, `nuevos`, `desaparecidos`, `desaparecidos_vendidos`, `desaparecidos_retirados` y
   `mediana_pedido_usd`.
3. **Bloque `calidad`:** una fila por regla activada, con `codigo`, `nivel`,
   `vehiculos_afectados` y `ejemplos`.
4. **Aviso de "datos desactualizados":** aparece de forma **visible** cuando
   `meta.fecha_reporte` tiene **más de 48 h** respecto del momento de la visita.

**Criterio de cierre de la pieza 16 (literal):**

- [x] La web carga `latest.json` sin error de CORS.
- [x] Muestra los bloques `mercado`, `modelos` y `calidad` con los números del día.
- [x] El aviso de "datos desactualizados" aparece cuando `meta.fecha_reporte` tiene más de 48 h.

**Etiquetas visibles vs. nombres del contrato (D-057):** la web puede cambiar el texto visible ("Retirados", "vendidos", "sin venta", "Modelos seleccionados") sin renombrar los campos internos del JSON ni las claves del JS. Los nombres del contrato v1 son API pública estable; cualquier renombre interno exige contrato v2 o decisión explícita, nunca un cambio de copy.

| Campo del contrato | Etiqueta visible |
|---|---|
| `desaparecidos` | Retirados |
| `desaparecidos_vendidos` | vendido(s) |
| `desaparecidos_retirados` | sin venta |
| `modelos` | Modelos seleccionados |

**Descripciones de reglas R01-R14:** la página muestra, junto a cada código R, un texto corto de qué detecta (diccionario `DESCRIPCIONES_CALIDAD` embebido en `public/index.html`, sin cambio de contrato de datos v1). Los códigos desconocidos (p. ej. R15 futuro) se muestran solo como código, sin romper ni inventar texto. Título tipo "R03 · Año imposible" y debajo nivel + vehículos afectados + ejemplos enlazados.

**Identidad visual (D-059, cambios locales sin commit):** `index.html` y `metodo.html` llevan encabezado con fondo blanco, logo a la izquierda (`public/logo.png`, copia exacta del logo del dueño, morado `#9440dd`) y H1 «REPORTE DIARIO DEL MERCADO AUTOMOTRIZ VENEZOLANO (versión beta)». En `index` se eliminó el subtítulo duplicado; en `metodo` se conserva «Método y estado técnico» y el enlace «← Volver al reporte» en morado. La paleta morada derivada del logo se aplica en ambas páginas y en el favicon: `#9440dd` acento, `#7a2fc2` hover, `#f2e8fc` acento suave, `#d9c2f2` borde de acento, `#f7f5fa` fondo, `#241a33` texto, `#655a78` texto suave y `#e3d9f0` bordes; los semánticos verde/ámbar/rojo quedan intactos. `theme-color`, títulos y metadatos visibles usan el nuevo nombre; se conservan las menciones a `CARRO_DATA_VE` en el pie de contrato y la consola. No se tocó lógica JS, contrato, campos internos ni textos D-057. Según D-060, el `public/og.png` antiguo (azul, nombre viejo) no estaba aprobado y se retiró: no hay imagen social ni meta `og:image`/`twitter:image` en `index.html` ni `metodo.html` (también se retiraron `og:image:width/height/alt` y `twitter:card`); se conservan `og:title`, `og:description`, `og:url`, `og:site_name`, `twitter:title` y `twitter:description`. Si el dueño quiere miniatura social, se decidirá más adelante.

**Evidencia de cierre (2026-12-16):** la web activa en `https://datos.maryendigital.com/`
respondió HTTP 200 con el título «CARRO_DATA_VE — Mercado automotriz venezolano» (comprobada contra
DNS público `172.64.80.1` y desde móvil). En el navegador cargó el reporte 2026-12-16 comparado con
2026-12-15, `rules_v2`, pipeline 1.0.0; `mercado` 4.368 / sin errores 4.304 / con errores 64 /
advertencias 1.644 / mediana pedido $26.180 / mediana cierre $15.900 / ventas 515 / base mediana
4.300; movimiento 50 nuevos / 56 desaparecidos (1 vendido, 55 retirados); cambios 32 (26 bajadas,
6 subidas); Corolla 314 activos y 4Runner 294 activos; bloque `calidad` con R03..R14 y ejemplos
enlazados; serie de 6 días; `health` ok. Sin error de CORS.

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

**Estado el 2026-12-16:** la pieza 16 está hecha (16 de 16): la web está **activa** en
`https://datos.maryendigital.com/` (HTTP 200, Worker `carro-data-web-ve` conectado a
`mcoderv/CARRO_DATA_WEB_VE`, commit `84dae77` y `cd311cc`, D-054) y el CORS del bucket está aplicado con los
tres orígenes y solo `GET`/`HEAD` (verificado en vivo en 6 de 6 peticiones a `latest.json`).

**Lo que ya está publicado** (medido con peticiones el **2026-12-16**):

- Los tres JSON responden **HTTP 200** en `https://datosve.maryendigital.com/publico/`.
- El último reporte es el del **2026-12-16**, primera corrida real con D-053 (en local):
  `CORRIDA OK: 2026-12-16 | 4368 vehiculos | 515 ventas | 2 peticiones`. `health.json`:
  `{"estado":"ok","fecha_ultimo_reporte":"2026-12-16","version_pipeline":"1.0.0"}`.
- `latest.json`: `meta.fecha_comparacion = "2026-12-15"`, `contrato_version` 1,
  `version_reglas` `rules_v2`, **4.368** vehículos, movimiento **50 nuevos / 56 desaparecidos**
  (1 vendido, 55 retirados), cambios de precio **32** (26 bajadas, 6 subidas). Invariante:
  4.374 (base del 15-dic) + 50 - 56 = 4.368.
- La serie (`history.json`) tiene **6 días** (del 2026-12-11 al 2026-12-16), recalculada con D-053
  tras el reproceso de D-055: 11-dic 4.295 veh (0/0, 0/0, día 1); 12-dic 4.293 (35/37, 4/2);
  13-dic 4.330 (55/18, 18/1); 14-dic 4.348 (146/128, 33/5); 15-dic 4.374 (90/64, 31/3); 16-dic
  4.368 (50/56, 26/6). Los días 11 a 15 se reprocesaron el 2026-12-16 con
  `python -m src.reproceso 2026-12-11 2026-12-12` y, con el mismo módulo, `13 14 15` porque 13 y 15
  no cumplían el invariante con las cifras viejas. `latest.json` y `health.json` no cambiaron.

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
