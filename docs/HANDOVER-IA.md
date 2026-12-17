# HANDOVER-IA — estado del proyecto para quien lo retome

> **Este documento es la memoria de traspaso de CARRO_DATA_VE.** Esta escrito para que una IA (o
> una persona) que abra el repositorio por primera vez sepa exactamente donde esta el proyecto, que
> falta y como se trabaja aqui.
>
> Se actualiza al cerrar cada sesion. Si el repositorio y este documento se contradicen, gana
> `docs/DECISIONES.md`; si los tres se contradicen, pregunta antes de actuar.

Ultima actualizacion: **2026-12-16**. Piezas terminadas: **16 de 16** (D-053 y D-054 aceptadas; web activa).

> El estado completo, pieza a pieza, esta en `docs/PENDIENTE.md` (fuente de verdad, D-041).
> Este documento lo resume; no lo repita aqui, o las cifras envejecen solas.

---

## 1 · Que es este proyecto (y que no es)

**CARRO_DATA_VE** es un pipeline de ingenieria de datos que extrae, valida, transforma y publica
diariamente metricas del mercado automotriz venezolano desde ConduceApp.com, con historico
confiable para tendencias y contenido de mercado.

- **NO es un bot de trading.** No lo era el proyecto del dueno en otro repositorio.
- **NO es el repositorio `toyota_pruebas` (DATA_VEH).** Ahi el vocabulario es otro: decisiones
  `D-01...D-23` (dos digitos), trampas `T-API-*`, `P-*`, `DP-*`, y un estandar de puntuacion
  "oraculo" con DuckDB. **Mezclar ambos ya paso una vez.** Aqui las decisiones son `D-001...D-060`
  (tres digitos), las reglas son `R01...R14` y el contrato v1 tiene 57 campos.
- **Las trampas de `docs/TRAMPAS-DE-DATOS.md` estan medidas por nosotros sobre esta fuente.** Si
  no lo mediste con un comando sobre esta fuente, no lo afirmes.
- Stack: Python 3.12 + GitHub Actions (cron 02:30 VET) + Cloudflare R2 (crudo inmutable) +
  D1 (metricas) + 3 JSON publicos en `datosve.maryendigital.com` + web sin backend en
  `datos.maryendigital.com` (repo nuevo y dedicado; detalle en `docs/WEB.md`).

---

## 2 · Donde esta todo

| Donde | Que |
|---|---|
| Repositorio | `mcoderv/CARRO-DATA-VE` — **privado**, rama `main` |
| Carpeta de trabajo del dueno | `C:\Users\MD\Desktop\VSCODE\CARRO_DATA_VE` (Windows, con venv activo) |
| Documentacion | `docs/`: PLAN, DECISIONES, ARQUITECTURA, CONTRATO-DATOS, REGLAS-CALIDAD, TRAMPAS-DE-DATOS, ESTADO, PENDIENTE |
| Datos crudos | **No se versionan.** `data/` esta en `.gitignore`; el repo lleva el metodo, no el dato |

---

## 3 · Estado: 16 de 16 piezas

| # | Pieza | Estado |
|---|---|---|
| 1 | `src/config.py` | HECHO — las constantes del pipeline y las funciones derivadas `zona_horaria()`, `hoy_utc()`, `anio_max()`, `config_con_fecha()`, `cache_habilitada()` |
| 2 | `src/utilidades.py` | HECHO — `normalizar_texto`, `es_valor_ausente`, `a_numero`, `mediana`, `coincide_modelo`, `anio_de_slug` |
| 3 | `src/extracto/cliente_api.py` | HECHO — cliente HTTP (D-029) |
| 4 | `src/extracto/fuentes.py` | HECHO — `catalogo()` y `ventas()` verbatim (D-030) |
| 5 | `src/calidad/reglas.py` | HECHO — R01...R14 como funciones puras + REGISTRY `rules_v2` (D-032, D-033) |
| 6 | `src/calidad/evaluador.py` | HECHO — veredicto ok/advertencia/error; un vehiculo con 3 errores cuenta **una** vez |
| 7 | `src/metricas/diarias.py` | HECHO — total, sin/con errores, con advertencias, dos medianas y desglose por regla |
| 8 | `src/metricas/presencia.py` | HECHO — nuevos, desaparecidos (vendidos vs retirados), desglose Corolla/4Runner (D-035) |
| 9 | `src/metricas/cambios_precio.py` | HECHO — bajadas y subidas frente al ultimo precio (D-020) |
| 10 | `src/almacenamiento/r2.py` | HECHO — crudo inmutable + SHA-256 con clave por corrida `raw/<origen>/<fecha>/<id_corrida>.json`, `id_corrida` obligatorio (D-045, D-046, D-052); publica los 3 JSON y lee el crudo base con GET firmado (D-053) |
| 11 | `src/almacenamiento/d1.py` | HECHO — REST D1, lotes de 200, reintentos; el DDL de las 7 tablas vive aqui (D-047) |
| 12 | `src/publicacion/reporte.py` | HECHO — arma los 3 JSON del contrato v1 (57 campos) y comprueba sus invariantes; es puro (D-048) |
| 13 | `src/main.py` | HECHO — orquestador idempotente: base report-to-report desde el crudo del último reporte publicado, guarda `id_corrida_base` y verifica el invariante antes de publicar (D-053); sube los crudos con su SHA-256, borra y reescribe las 4 tablas del día en D1, actualiza las 2 acumulativas y publica los 3 JSON; `health.json` se escribe siempre (D-049); los crudos van con clave por corrida (D-052) |
| 14 | `tests/` | HECHO — 330 tests en 16 ficheros (reglas, evaluador, metricas, entorno, presencia, configuracion, extraccion, cambios de precio, R2, D1, publicacion, idempotencia, integracion, D-053, reproceso y workflow), sin red y sin credenciales; la suite corre dentro del gate |
| 15 | `.github/workflows/reporte-diario.yml` | HECHO — cron `30 6 * * *` (UTC = 02:30 VET) + `workflow_dispatch`, corre `python -m src.main` desde la raiz y sin `continue-on-error` (D-050) |
| 16 | Integracion web en `datos.maryendigital.com` | HECHO 2026-12-16 — web activa en `https://datos.maryendigital.com/` (HTTP 200), repo `mcoderv/CARRO_DATA_WEB_VE`, Cloudflare Worker `carro-data-web-ve` (D-054), CORS aplicado con 3 orígenes y solo `GET`/`HEAD`; consume `latest.json` y avisa si tiene mas de 48 h. Detalle en `docs/WEB.md`; diccionario R01-R14 en commit `cd311cc` |

> **D-052, D-053 y D-054 están implementadas; D-053 y D-054 están aceptadas (2026-12-16).** Gate
> en 17/17 y 330 tests OK. La primera corrida real con D-053 fue el 2026-12-16 (en local): `CORRIDA OK:
> 2026-12-16 | 4368 vehiculos | 515 ventas | 2 peticiones`, con `movimiento` 50 nuevos / 56
> desaparecidos (1 vendido, 55 retirados), `cambios_precio` 32 (26 bajadas, 6 subidas) e
> invariante 4.374 + 50 - 56 = 4.368. La serie publicada tiene 6 días (2026-12-11 al 2026-12-16);
> los días 11 a 15 quedaron recalculados con D-053 al ejecutar el reproceso de D-055 (`python -m
> src.reproceso 2026-12-11 2026-12-12` y, con el mismo módulo, `13 14 15` porque 13 y 15 no
> cumplían el invariante con las cifras viejas). La serie de 6 días ya no tiene cifras viejas. La web cargó en
> el navegador el reporte 2026-12-16 sin error de CORS (mercado 4.368, movimiento 50/56, cambios
> 26/6, Corolla 314 activos, 4Runner 294 activos, calidad R03..R14 y serie de 6 días).

La pieza 16 tiene documento propio: **`docs/WEB.md`** (dónde vive la web, de dónde salen los
datos y el CORS ya aplicado).

**Herramientas:** `scripts/verificar_coherencia.py` (56 comprobaciones en 9 grupos) y
`scripts/verificar_todo.py` (corredor de 17 chequeos: los catorce modulos, el validador del workflow, la suite completa de
tests y la coherencia documental; D-031 y D-040).

---

--- Nota D-056/D-057/D-058/D-059/D-060 (Fase 1 C1, etiquetas visibles, identidad visual y sin imagen social, 2026-12-17) ---
D-057: las etiquetas visibles de la web ("Retirados", "vendidos", "sin venta", "Modelos seleccionados") pueden cambiar sin renombrar los campos del contrato v1 ni las claves internas; renombre interno exige contrato v2 o decisión explícita.
D-056 amplió los modelos vigilados de 2 a 15 y D-058 revisa la lista a 9 modelos seleccionados: Toyota Corolla, Toyota 4Runner, Toyota Fortuner, Toyota Land Cruiser, Toyota Corolla Cross, Toyota Hilux, Chevrolet Aveo, Ford Explorer y Chevrolet Optra (lista en `src/config.py`; catálogo 2026-12-17 con 4.397 fichas; suma 1.410). Próxima corrida diaria o `workflow_dispatch` publica 9 modelos; histórico mantiene 2 por día hasta reproceso opcional; web Fase 1 con `MAX_MODELOS_VISIBLES = 9` (9 tarjetas en 3x3 sin botón "Ver todos").
D-059: nueva identidad visual de la web (cambios locales sin commit): encabezado blanco, logo morado `public/logo.png`, H1 «REPORTE DIARIO DEL MERCADO AUTOMOTRIZ VENEZOLANO (versión beta)», paleta morada derivada del logo (`#9440dd` acento) en index, metodo y favicon; semánticos intactos; sin tocar lógica JS, contrato ni etiquetas D-057; el pendiente de `public/og.png` quedó resuelto con D-060.
D-060: retirado el `public/og.png` no aprobado (azul, nombre viejo) y las meta de imagen social (`og:image`, `og:image:width/height/alt`, `twitter:image`, `twitter:card`) en index y metodo; se conservan `og:title`, `og:description`, `og:url`, `og:site_name`, `twitter:title` y `twitter:description`; sin imagen social hasta nueva aprobación del dueño.

## 4 · Comandos

**Un solo comando antes de cada commit** (no requiere red ni credenciales):

    cd /d C:\Users\MD\Desktop\VSCODE\CARRO_DATA_VE
    python scripts\verificar_todo.py

Salida esperada: "RESUMEN: 17 chequeos | 17 correctos | 0 fallos" y "RESULTADO: 56 correctos |
0 fallos | 0 avisos". Ya no hay aviso: todos los modulos de la Fase 2 existen.

Cada chequeo por separado, para depurar uno concreto:

    python src\config.py
    python src\entorno.py
    python src\utilidades.py
    python src\extracto\cliente_api.py
    python src\extracto\fuentes.py
    python src\calidad\reglas.py
    python src\calidad\evaluador.py
    python src\metricas\diarias.py
    python src\metricas\presencia.py
    python src\metricas\cambios_precio.py
    python src\almacenamiento\r2.py
    python src\almacenamiento\d1.py
    python src\publicacion\reporte.py
    python -m unittest discover -s tests -v
    python scripts\verificar_coherencia.py

**`python -m src.main` es la corrida real** (`src/main.py` es la pieza 13) y se ejecuta desde la
raiz del repositorio. `python src\main.py` nunca va a funcionar: los modulos se importan como
`from src import config`.

**En local las credenciales se leen del `.env`** (D-034): el archivo va en la raiz del repositorio y esta fuera de git.
`src/config.py` lo carga al importarse, asi que en el PC basta con que exista. El entorno real manda sobre
el archivo: lo que exporte la consola no se pisa. Variables del pipeline: `R2_ACCESS_KEY_ID`,
`R2_SECRET_ACCESS_KEY`, `CF_ACCOUNT_ID`, `CF_API_TOKEN` y `CF_D1_DATABASE_ID`. Para `wrangler` hacen
falta ademas `CLOUDFLARE_API_TOKEN` y `CLOUDFLARE_ACCOUNT_ID` (los dos nombres que lee la CLI).

**Entorno del dueno:** el CMD de siempre esta ocupado por un scheduler 24/7: no lo cierres ni lo
reutilices, abre una ventana CMD nueva (el venv ya esta activo en todas). Para medir el alto real de
un HTML en modo impresion, al generar un PDF, el dueno tiene la herramienta `m5.cjs`.

Sincronizacion con el remoto: `git pull`. Si el merge se aborta por cambios locales,
`git reset --hard origin/main`.

---

## 5 · Reglas que no se rompen

1. **No se escribe codigo sin la orden explicita del dueno ("haz codigo").** El decide quien programa.
2. **Preguntar antes de crear artefactos no pedidos.** Cada archivo de mas son tokens que el dueno
   tiene que revisar, mantener o borrar.
3. **Todo en espanol**: codigo, comentarios, docstrings, nombres, documentacion.
   **El codigo Python es UTF-8** y puede llevar los caracteres que necesite **para compararse con los
   `.md`, que si llevan tildes**: los tres ficheros que los llevan estan declarados en
   `scripts/verificar_coherencia.py` y un check vigila que no entren mas (D-042). Los `.md` si llevan
   tildes.
   Ningun `.md` puede contener caracteres CJK ni de ancho completo (U+FF01-FF60, U+3000-303F).
4. **El crudo se guarda verbatim** (D-004, D-022, PLAN.md). `fuentes.py` devuelve lo que dio la
   API, sin transformar. La normalizacion ocurre en la capa Silver, nunca en la extraccion.
5. **La fecha de reporte en VET es la clave de idempotencia.** Un dia fallido no genera reporte:
   el hueco queda visible.
6. **El contrato v1 es aditivo**: nunca se renombra ni se elimina un campo.
7. **Los secretos son Secrets de GitHub**: nunca en el repositorio, ni en el chat, ni en la web.
8. **La cache de extraccion es solo local** (D-026). En CI se desactiva (`CACHE_HABILITADA=1|0`
   la fuerza).
9. **Toda decision tecnica se registra en `docs/DECISIONES.md` antes de implementarse.**
10. **Una pieza a la vez**, con su comando de validacion.
11. **La API devuelve el string "None"**, no null. `es_valor_ausente()` lo reconoce.

---

## 6 · Lo medido sobre la fuente real (2026-12-03)

    GET https://conduceapp.com/api/v1/landing/catalog     -> {"success":true,"data":[...]}  4.078 vehiculos
    GET https://conduceapp.com/api/v1/landing/sale-prices  -> {"success":true,"data":{"models":[169],"sales":[480],"summary":{...}}}
    Cabeceras: x-ratelimit-limit: 200 | x-ratelimit-remaining: 199

- Catalogo con 13 campos: id, slug, url, image, year (str), brand, model, version, vehicle_type,
  city_id, city_name, country_id, price (int). Ventas con 10: slug, url, year, brand, model,
  version, vehicle_type, mileage, price, sold_date (sin id; la llave es el slug).
- `vehicle_type` en {car, motorcycle}; `country_id` 5 = Venezuela.
- `model` trae `Corolla` (292 a 299), `Corolla Cross` (111 a 110) y `4Runner` (308 a 297).
- 22 marcas en mayusculas (JAC, BMW, MG, KTM), 65 modelos con capitalizacion irregular
  (`frontier pro`, `320i`, `FJ Cruiser`), 609 modelos distintos, ninguno vacio.
- Anomalias medidas: anio 1415 (Silverado id 10775), anio 2506 (Empire Kee id 10338),
  anio 2029 (Corolla id 10884), 35 precios en 0, 8 sin ciudad (`city_name = "None"`),
  230-241 grupos de gemelos, versiones sucias id 11550 e id 10738, 6 versiones "-",
  1.090 sin version.
- **La fuente es un estado vivo**: se mueve **dentro del dia** (4.071 por la manana, luego 4.077 y
  4.078). Las cifras de los documentos son una foto, no un contrato: lo que debe reproducirse son
  las invariantes, no los numeros.

### Las dos trampas que cuestan una corrida si no se saben

1. **403 por User-Agent.** Con el User-Agent por defecto de Python la API responde **403 Forbidden**;
   con `config.HTTP_USER_AGENT` (`CARRO_DATA_VE/1.0.0 (+https://conduceapp.com)`) responde 200.
   Medido 2 de 2. El cliente lo manda siempre y su autoverificacion lo comprueba.
2. **La primera lista de `/sale-prices` NO es la de ventas.** `data.models` son agregados por
   modelo (sin slug ni price); `data.sales` son las ventas individuales. El camino se declara
   explicito: `("data",)` para el catalogo y `("data", "sales")` para las ventas.

---

## 7 · El verificador: que comprueba y que no

`scripts/verificar_coherencia.py`, 56 comprobaciones en 9 grupos: A integridad, B decisiones,
C reglas, D contrato contra D1, E constantes, F referencias, G cron, **H, que cruza el codigo con
los documentos**: la palabra "normalizado" escrita en mayusculas esta prohibida en los `.md`, la
palabra "verbatim" es obligatoria en los cinco documentos clave, `ANIO_MAX_OFFSET` del codigo se
compara con las cuatro declaraciones normativas, y el anio literal escrito en los documentos se
compara con el techo recalculado. E **I, que vigila las tildes del codigo**: solo los tres
ficheros declarados pueden llevar caracteres fuera de ASCII, y ni una linea mas (D-042).

**Limite honesto:** comprueba tokens compartidos entre documentos, no afirmaciones. No detecta
contradicciones semanticas en prosa libre ni hace aritmetica sobre narrativas. Por eso los dos
defectos de la Fase 1 (una palabra equivocada en un diagrama y un margen que no cubria el anio
2029) los encontro la lectura, no el script.

---

## 8 · Decisiones vigentes que condicionan el codigo

D-001 dos buckets R2 · D-003 repositorio privado · D-004 separar guardar de publicar · D-007 cron
`30 6 * * *` en UTC (06:30 UTC = 02:30 VET, D-007) · D-012 ERROR/ADVERTENCIA (el binario
no se altera) · D-013 R03: anio valido en [1900 ... anio actual + 1] · D-015 R10 en
[$1.000-$500.000] · D-019 tabla de presencia `vehiculos_vistos` · D-024 idempotencia por fecha VET
· D-025 web sin backend · D-026 cache solo local · D-027 coincidencia de modelo por **igualdad
normalizada** con alias explicitos (una subcadena daria 403 Corolla en vez de 292, +38 %) ·
D-028 el Corolla 2029 cuenta como ERROR (techo +1) · D-029 urllib de la libreria estandar y
User-Agent propio · D-030 `fuentes.py` verbatim y respuesta completa con el cuerpo en bytes ·
D-031 un unico comando de verificacion · D-034 el `.env` local se carga al importar
`config.py` · D-035 la identidad de presencia es el `id` y el cruce de ventas es por `slug` ·
D-036 R12 se queda sin `country_id` · D-038 `base_mediana` entra en el bloque `mercado`
del contrato v1 · D-039 el CORS real del bucket · D-040 el gate incluye las reglas, el evaluador
y la suite completa de tests · D-041 el estado del proyecto vive solo en
`docs/PENDIENTE.md` · D-042 las tildes del codigo solo donde estan declaradas ·
D-043 el bloque `cambios_precio` cuenta comparando precios · D-044 el precio anterior se
busca por el id en texto y por el id del catalogo · D-051 la web va en un repo nuevo y dedicado,
en `datos.maryendigital.com`, sin tocar el Worker `maryendigital`; el detalle esta en
`docs/WEB.md` · D-052 el crudo del bucket privado lleva una clave por corrida
(`raw/<origen>/<fecha>/<id_corrida>.json`), `id_corrida` obligatorio en `subir_crudo`; los crudos
con clave plana no se borran ni se migran · D-053 la base de comparación es el reporte publicado
del día de referencia (report-to-report), leída del crudo en R2 por la cadena
`reporte_diario.id_corrida` -> `corridas.clave_r2_catalogo`; si no se lee, la corrida falla; el
mecanismo de D-049 queda retirado (**implementada y aceptada el 2026-12-16**) · D-054 el hosting de
la web es el Cloudflare Worker `carro-data-web-ve` conectado al repo `mcoderv/CARRO_DATA_WEB_VE`
(sustituye solo el hosting de D-051; **implementada y aceptada el 2026-12-16**).

P-004 queda resuelta y cerrada por D-055 (reproceso puntual de 11 a 15 ejecutado y aceptado el
2026-12-16). P-002 es riesgo aceptado explicitamente por el dueno (sin mitigacion por ahora).
P-001 (feed) y P-005 (imagenes) quedan aparcadas por decision del dueno.
Aplazado por el dueno: vigilar `Corolla Cross` como tercer modelo (no bloquea).

---

## 9 · Como se entrega el trabajo — GitHub es de SOLO LECTURA para el agente

**Regla del dueno:** *"es muy importante que no modifiques archivos en github, solo puedes leer lo
que se procese primero en mi pc local y luego yo lo suba a github"*. Aplica a todos sus repos.

1. **Cero escrituras en GitHub.** El agente nunca empuja, ni crea, ni borra, ni abre PRs. En GitHub
   solo lee: `get_repository_tree`, `get_file_contents`, `list_commits`.
2. **La entrega es por archivos**, no por commits: un archivo por entrega, con su **ruta exacta de
   destino** y su **sha256**. Si la tarjeta de descarga no llega al disco, la via que funciona es una
   URL temporal (`mcode-tools upload_temp_url`, expira en 1 hora, se baja con `curl -o`).
   **Regla de umbrales (2026-12-09, la dice el dueno):** hasta **tres** ficheros se entregan **por
   separado**, como descargas sueltas con su ruta y su sha256. A partir de **cuatro**, se entrega un
   **ZIP** con dentro un `MANIFIESTO-SHA256.txt` y un `APLICAR.txt` con los comandos exactos. El ZIP
   no sustituye a la lista con ruta y hash.
3. **El dueno hace el commit y el push**, y corre `python scripts\verificar_todo.py` en su PC.
   **El veredicto lo da el comando en su maquina, no el agente.**
4. **Al comparar hashes, normalizar los fines de linea**: git en Windows convierte LF y CRLF al
   hacer checkout, asi que el hash del disco puede no coincidir con el del repositorio sin que
   falte nada. Por eso el sha canonico de `docs/PLAN.md` en el repo es el de la version con LF, no
   el del adjunto original.
5. **Comprobar que el archivo destino no se solapa con una version vieja**: una vez se quedo fuera
   un archivo editado y el verificador dio FALLO porque en el repositorio seguia la version anterior.
6. **El ZIP se coloca con un comando de UN SOLO PASO**, no descomprimiendo a mano y despues copiando.
   El dueno lo descomprimio tres veces tarde y los `copy` fallaron con "no se puede encontrar la
   ruta"; el `del` si se aplico y el repo quedo a medias. El comando que funciona extrae el ZIP,
   coloca cada fichero en su ruta y comprueba el sha256 de cada uno contra el manifiesto, todo en
   una sola linea de Python (va en `APLICAR.txt` dentro del ZIP):

   ```bat
   python -c "import zipfile,hashlib,pathlib;z=zipfile.ZipFile('X.zip');pre='X/';man=z.read(pre+'MANIFIESTO-SHA256.txt').decode();ent=[l.split(None,1) for l in man.splitlines() if l.strip()];[pathlib.Path(n).parent.mkdir(parents=True,exist_ok=True) for h,n in ent];[pathlib.Path(n).write_bytes(z.read(pre+n)) for h,n in ent];[print(('OK    ' if hashlib.sha256(pathlib.Path(n).read_bytes()).hexdigest()==h else 'FALLA ')+n) for h,n in ent]"
   ```

7. **Antes de tocar un fichero que el dueno ya haya editado, releer `main` y comparar.** El
   2026-12-09 una entrega se construyo sobre una copia vieja del repo y **piso trabajo ya
   commiteado**: se perdio la decision D-036 (R12 sin `country_id`, que cerraba P-008) y los saltos
   de linea finales de `src/metricas/diarias.py` y `tests/test_metricas_diarias.py`. Procedimiento:
   `get_file_contents` del fichero en `main`, `git diff` contra esa version, y no dar por hecho
   que la copia local esta al dia. **Un numero de decision publicado no cambia de significado**:
   si hace falta una decision nueva, se numera al final (D-040, D-041...).
8. **El dueno descarga siempre en la raiz del repo**, nunca en la carpeta `Downloads` del sistema.
   Las instrucciones de colocacion se escriben desde la raiz del repo, y por eso la copia se ve
   asi: `copy /Y "HANDOVER-IA.md" "docs\HANDOVER-IA.md"` (el fichero recien descargado esta en la
   raiz y se mueve a su sitio). Si despues de colocarlo queda un fichero suelto en la raiz, se borra:
   no debe colarse en un commit.

---

## 10 · Primeras tres acciones para quien siga

1. **Las 16 piezas estan cerradas (2026-12-16).** La web se publica en
   `https://datos.maryendigital.com/` desde el repo `mcoderv/CARRO_DATA_WEB_VE` (rama `main`,
   commit `84dae77`) con el Cloudflare Worker `carro-data-web-ve` (D-054); el CORS del bucket
   `conduce-publico` esta aplicado con los 3 origenes y solo `GET`/`HEAD`, verificado en vivo. El
   detalle completo esta en `docs/WEB.md`. D-055 (reproceso de los dias 11 a 15 con
   `python -m src.reproceso`) esta ejecutada y aceptada: la serie de 6 dias cuadra y no tiene
   cifras viejas. P-002 es riesgo aceptado; P-001 y P-005 quedan aparcadas
   (ver `docs/PENDIENTE.md`).
2. **Medir antes de afirmar.** La linea base de R01...R14 esta en `docs/REGLAS-CALIDAD.md` (medida
   el 30-nov-2026) y hay deriva medida (03-dic-2026). Si una cifra no sale de un comando, no se escribe.
3. **Infraestructura de Cloudflare creada y verificada** (2026-12-08): buckets `conduce-raw`
   (privado) y `conduce-publico` (publico, con CORS aplicado el 2026-12-16), base D1
   `carro-data-ve`, dominio `datosve.maryendigital.com` (no `r2.dev`) y los 5 secrets cargados en
   GitHub: `R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY`, `CF_ACCOUNT_ID`, `CF_API_TOKEN`,
   `CF_D1_DATABASE_ID`. No hay acciones del dueno pendientes de la pieza web.
4. **El commit actual no se escribe en ningun documento**: envejece solo, y el unico HEAD que habia
   quedo desfasado en el mismo commit que lo actualizo. Se lee con `git log --oneline -1`.
