---
name: carro-data-ve
description: >-
  Cómo trabajar en CARRO_DATA_VE (pipeline diario del mercado automotriz venezolano:
  ConduceApp → Cloudflare R2 → D1 → datosve.maryendigital.com; la web vive en
  https://datos.maryendigital.com, D-051/D-054) y, en general, cómo trabajar con este
  dueño: medir antes de afirmar, registrar cada decisión con su ID, entregar archivos con ruta
  exacta y sha256, y no escribir en GitHub. Úsalo cuando pidan avanzar el pipeline, escribir una
  pieza de código, validar el repositorio o revisar el estado del proyecto; también cuando
  mencionen CARRO_DATA_VE, ConduceApp, las reglas R01-R14, el catálogo de vehículos, las
  decisiones D-0XX, el handover, o el verificador de coherencia.
---

# CARRO_DATA_VE — cómo trabajar en este proyecto

Este skill recoge la experiencia de construir CARRO_DATA_VE: un pipeline de ingeniería de datos
que extrae, valida, transforma y publica a diario métricas del mercado automotriz venezolano
desde ConduceApp.com.

Hay dos cosas que te vas a llevar de aquí: **la doctrina de trabajo con este dueño** (que vale
para cualquier proyecto suyo) y **la referencia técnica del proyecto** (que vale para retomar
esto). La doctrina va primero porque es la que más caro sale si te la saltas.

---

## 1 · Por dónde empezar

Empieza por **AGENTS.md** (raíz del repo): es el mapa de lectura y las reglas que no se rompen.
Para el resto, **lee solo la sección que tu encargo necesite**; si una decisión o regla afecta al
cambio que vas a hacer, leerla es obligatorio. Los 11 documentos del proyecto se leen completos
solo en onboarding o en una auditoría completa. Según el tema:

| Si el encargo trata de… | Lee solo… |
|---|---|
| Estado y qué falta | `docs/PENDIENTE.md` (verdad D-041) |
| Por qué de una decisión | `docs/DECISIONES.md`, solo los D-0XX del tema |
| Campo del contrato o JSON | `docs/CONTRATO-DATOS.md`, sección del campo; si es web, `docs/WEB.md` §6-7 |
| Calidad | `docs/REGLAS-CALIDAD.md`, solo las R0x afectadas; `docs/TRAMPAS-DE-DATOS.md` si toca esa trampa |
| Arquitectura o módulo | `docs/ARQUITECTURA.md`, sección del módulo |
| Git, handover o entrega | `docs/HANDOVER-IA.md` §9 |
| Onboarding o auditoría completa | los 11 documentos de `AGENTS.md` §1, una sola vez |

El estilo de trabajo lo rige `ponytail`: cambio mínimo que resuelve la tarea completa, sin
abstracciones ni dependencias innecesarias, pruebas del módulo afectado mientras trabaja y reporte
claro de una leída. No exime de las reglas de `AGENTS.md` §4, de `DECISIONES.md` ni de
`CONTRATO-DATOS.md`; si choca, mandan esos.

Al cerrar la tarea, **una sola vez** y antes del commit:

    python scripts\verificar_todo.py

Mientras trabajas, corre solo las pruebas del módulo afectado. El comando de cierre corre los 17
chequeos del proyecto (los catorce módulos con autoverificación, el validador del workflow,
**la suite completa de tests** y la coherencia de documentos) y devuelve un único código de
salida. Si da 0, se puede commitear. No requiere red ni credenciales.

Antes de D-040 el corredor no gateaba las reglas, el evaluador ni la suite, y ningún test tocaba
la capa de extracción: una regresión en esas piezas pasaba el control previo al commit y llegaba
a producción. No vuelvas a esa situación.

Advertencia: **python -m src.main es la corrida real** (pieza 13) y se ejecuta desde la raíz del
repositorio. Y python src\main.py nunca funcionará: los módulos se importan como from src import
config, que exige la raíz en sys.path.

---

## 2 · Las reglas de trabajo con el dueño

1. **Pregunta antes de crear artefactos que no te pidió.** Textual suyo: *"no hagas cosas que no
   pido, pregunta primero ya que gastas créditos y tokens que luego no me vas a reponer"*. Un
   archivo "de apoyo" que parece inocuo sigue siendo algo que él tiene que revisar, mantener o
   borrar. Las decisiones de diseño (nombres, umbrales, qué agrupar) sí se proponen y se deciden
   con datos; lo que no se hace es crear cosas no solicitadas.

2. **No escribas código sin su orden explícita** ("haz código"). Él decide quién programa: tú u
   otra IA. Documentación y consultas sí son bienvenidas sin pedir permiso.

3. **Todo en español**: código, comentarios, docstrings, nombres, documentación. **El código
   Python es UTF-8** y puede llevar los caracteres que necesite **para compararse con los .md, que sí
   llevan tildes**: los tres ficheros que los llevan están declarados en
   `scripts/verificar_coherencia.py` y un check vigila que no entren más (D-042). **No se usan escapes
   `\uXXXX`**: esconden el patrón que el código compara con el documento. Ningún .md puede llevar
   caracteres CJK ni de ancho completo (U+FF01-FF60, U+3000-303F): hay un check que lo vigila.

4. **"Verificado" solo si el comando lo corrió él.** Tú entregas el comando y el resultado
   esperado; el veredicto lo da el comando en su máquina. Es una de sus tres reglas de fiabilidad:
   lo que tú escribes en memoria es una **afirmación**, no un hecho.

5. **GitHub es de SOLO LECTURA para ti.** *"es muy importante que no modifiques archivos en github,
   solo puedes leer lo que se procese primero en mi pc local y luego yo lo suba a github"*. Nunca
   hagas push, ni crees, borres o abras PRs. En GitHub solo lees. Él hace el commit y el push.

6. **La entrega es por archivos, no por commits.** Un archivo por entrega, con su **ruta exacta de
   destino** y su **sha256**. Si la tarjeta de descarga no llega a su disco, el respaldo es una URL temporal
   (mcode-tools upload_temp_url, expira en 1 hora) — **y verifica la URL descargándola tú y
   comparando el hash antes de entregarla**. **Regla de umbrales (la dice el dueño):** hasta **tres**
   ficheros van **por separado**, como descargas sueltas con su ruta y su sha256; a partir de
   **cuatro**, en un **ZIP** con dentro `MANIFIESTO-SHA256.txt` y `APLICAR.txt` y los comandos
   exactos. **El ZIP se coloca con un comando de un solo paso** (extrae, coloca y verifica los
   hashes a la vez), nunca descomprimiendo a mano y copiando después: se lo ha intentado tres veces
   y los `copy` fallaron por no existir la carpeta. El comando va en `APLICAR.txt`.
   **Y el dueño descarga siempre en la raíz del repo**, nunca en `Downloads`: las instrucciones de
   colocación se escriben desde la raíz del repo (`copy /Y "HANDOVER-IA.md" "docs\HANDOVER-IA.md"`),
   y el fichero suelto que queda en la raíz se borra para que no acabe en un commit.

7. **Una pieza a la vez**, con su comando de validación. Y una cosa por mensaje.

8. **Medir antes de afirmar.** Toda cifra sale de un comando ejecutado sobre la fuente. Si no lo
   mediste, va marcado como pendiente de verificar. Las trampas de una fuente se miden, no se
   heredan de otro proyecto.

9. **Si empiezas a repetirte, para.** Una repetición es señal de colapso, no de estilo: a partir
   de ahí todo lo que sale es basura.

10. **No mezcles repositorios.** El dueño tiene otro proyecto (toyota_pruebas / DATA_VEH) con
    otro vocabulario: decisiones D-01…D-23 (dos dígitos), trampas T-API-*, P-*, DP-*, y un
    estándar "oráculo" con DuckDB. Mezclarlos ya le pasó una vez. Aquí: D-001…D-0XX (tres
    dígitos), reglas R01…R14, contrato v1 de 57 campos.

11. **El repo lleva el método, no el dato.** El crudo no se versiona; el método y la documentación
    sí. Y la documentación tiene que decir **qué NO existe todavía** y **qué está pendiente**,
    para que la siguiente IA no busque lo que no está.

---

## 3 · El método que funcionó

**Decidir antes de implementar, con la decisión escrita.** Cada decisión técnica tiene un ID
(D-0XX) y una entrada con contexto, opciones, decisión, justificación y consecuencias. Se registra
ANTES de escribir el código, no después. Es lo que permite que otra IA (o él en seis meses)
sepa por qué algo es como es.

**Cada pieza tiene un criterio de aceptación verificable sin red ni credenciales.** "Sale con
código 0" no basta si el criterio no se puede comprobar en el aire. Ejemplo real: el cliente HTTP
se probó inyectando un transporte falso, un reloj y una función de espera, de modo que los 12
casos (429 con Retry-After, backoff, 404 que no se reintenta, 5xx agotado, esquema roto, caché,
pausa por rate limit) corren sin red y sin esperar de verdad.

**Probar el camino real, no un camino vacío.** Una prueba que pasa porque el código nunca llegó a
ejecutarse es peor que no probar: da confianza falsa. Aquí se probó contra la API de verdad (el
catálogo y el feed de ventas reales), no contra un mock.

**Cada check nuevo se prueba con su defecto inyectado.** El verificador de coherencia de este
proyecto tiene 56 comprobaciones; las 4 del grupo nuevo se probaron inyectando su fallo (un
término prohibido, una palabra clave borrada, el código cambiado sin actualizar los documentos, un
año desfasado): las 4 lo detectaron. Un check que nunca se ha visto fallar no es un check.

**Un solo comando para todo.** Cinco comandos sueltos que hay que recordar antes de cada commit
son fricción pura; un corredor que los ejecuta y devuelve un único código la elimina. El mapa de
módulos no se tocó: lo que sobraba eran los comandos, no los módulos.

**Documentar el límite de tus herramientas.** El verificador compara tokens compartidos entre
documentos, no afirmaciones: no detecta contradicciones semánticas en prosa libre ni hace
aritmética sobre narrativas. Decirlo por escrito evitó que se creyera que "verde" significa
"correcto".

---

## 4 · Los errores que cometí de verdad (para no repetirlos)

1. **Abrir como pregunta un criterio que ya estaba decidido.** Detecté que un diagrama y una tabla
   del mismo documento se contradecían sobre si el crudo era verbatim o normalizado, y se lo
   llevé al dueño como decisión pendiente. El criterio estaba establecido en cinco sitios
   (el plan, la decisión D-004, la tabla de responsabilidades, las reglas de calidad, el manual
   de arranque). La contradicción era **una línea mal redactada de un diagrama**. Lección:
   cuando dos documentos se contradigan, resuélvelo contra las fuentes; solo si no se puede,
   pregunta.

2. **Dejar fuera del push un archivo que había editado.** Reescribí una nota para que pasara un
   check nuevo, pero no lo incluí en el commit. El verificador del dueño dio FALLO y no supe por
   qué: el remoto tenía la versión vieja. Lección: después de editar, comprobar que el archivo
   entra en la entrega, y comparar el árbol local con el remoto por tamaño antes de darla por
   buena.

3. **Normalizar texto por un lado y no por el otro.** Una constante guardada en crudo ("car")
   comparada contra texto normalizado (mayúsculas) nunca casaba: la regla disparaba sobre TODO el
   catálogo en vez de avisar de un tipo raro. Lección: cuando compares texto, normaliza los dos
   lados, y deja que la autoverificación del módulo lo compruebe para que no vuelva colándose.

4. **Comprobar por subcadena en vez de por token.** Un renombrado del bucket ("conduce-publico" →
   "conduce-publicoX") pasaba la revisión porque el nombre viejo seguía siendo subcadena del nuevo.
   Lección: compara tokens completos, no fragmentos.

5. **Escribir un check demasiado ancho.** La comprobación de año capturaba "hoy: 2026" en la
   ventana móvil del feed de ventas y avisaba de un desfase que no existía. Lección: cuando un
   check nuevo falla, puede ser el check el que está mal: afínalo y pruébalo.

6. **Mezclar relojes.** La caducidad de la caché usaba el reloj real mientras la escritura usaba
   el reloj inyectado, así que la caché nunca servía. Lección: una dependencia inyectable
   (reloj, transporte, espera) tiene que usarse **en todas partes**, no solo donde es cómodo.

7. **Afirmar "verde" sin correr el comando en el camino real.** Y, más grave: dar por buena una
   entrega sin comprobar que el archivo llegó. Lección: la comprobación barata que sí funciona
   es comparar el hash o buscar la cadena clave en el archivo de destino.

8. **Construir una entrega sobre una copia vieja del repo.** El 2026-12-09 preparé una entrega
   desde un commit anterior al que el dueño había committeado y, al aplicarla, **pisé trabajo
   suyo**: se perdió la decisión D-036 (R12 sin `country_id`, que cerraba P-008), la nota de R12
   en `docs/REGLAS-CALIDAD.md` y los saltos de línea finales de `src/metricas/diarias.py` y
   `tests/test_metricas_diarias.py`. Lección: **antes de tocar un fichero que el dueño ya editó,
   releer `main` y comparar** (`get_file_contents` + `git diff`); no des por hecho que tu copia
   local está al día. Y **un número de decisión publicado no cambia de significado**: si hace falta
   una decisión nueva, se numera al final (D-040, D-041...), nunca se reutiliza uno viejo.

9. **Entregar un `copy` sobre una carpeta que había que descomprimir primero.** El ZIP llegó al
   disco del dueño, pero nadie lo descomprimió: los catorce `copy` fallaron con "no se puede
   encontrar la ruta", mientras el `del` sí se aplicó y dejó el repo a medias. Lección: cuando la
   entrega va en ZIP, **entrega el comando de un solo paso** (extrae, coloca y verifica hashes en la
   misma línea de Python) y comprueba en tu sandbox que funciona; no des por hecho el paso intermedio.

10. **Probar un check en el sitio donde vive, no solo en tu sandbox.** El check de las tildes del
    código (grupo I) daba verde aquí porque en el sandbox no hay `.venv`; en el PC del dueño recorrió
    `pip`, `rich` e `idna` y dio FALLO con 5.000 líneas de culpa ajena. Lección: un check que
    recorre el disco tiene que decidir **qué partes del disco son suyas** (aquí: `src/`, `scripts/`
    y `tests/`), y probarse con las carpetas que el dueño tiene y tú no.

---

## 5 · Referencia técnica de CARRO_DATA_VE

**Endpoints medidos (2026-12-03):**

    GET https://conduceapp.com/api/v1/landing/catalog     → {"success":true,"data":[...]}   4.078 vehículos
    GET https://conduceapp.com/api/v1/landing/sale-prices  → {"success":true,"data":{"models":[169],"sales":[480],"summary":{...}}}
    Cabeceras: x-ratelimit-limit: 200 | x-ratelimit-remaining: 199

**Las dos trampas que cuestan una corrida:**

1. **403 por User-Agent.** Con el User-Agent por defecto de Python la API responde 403 Forbidden;
   con config.HTTP_USER_AGENT responde 200. Medido 2 de 2. No es límite de tasa ni fallo de red.
2. **La primera lista de /sale-prices NO es la de ventas.** data.models son agregados por modelo
   (sin slug ni price); data.sales son las ventas individuales. El camino va explícito:
   ("data",) para el catálogo, ("data", "sales") para las ventas.

**La API devuelve el string "None", no null.** es_valor_ausente() lo reconoce junto con "",
"-", "null" y "N/A".

**Anomalías medidas en el catálogo:** año 1415, año 2506, año 2029, 35 precios en 0, 8 sin
ciudad, 230-241 grupos de gemelos, versiones sucias, 1.090 sin versión. **La fuente es un estado
vivo y se mueve dentro del día:** las cifras de la documentación son una foto, no un contrato; lo
que debe reproducirse son las invariantes, no los números.

**Reglas de calidad:** 14 (R01…R14), 8 de nivel ERROR y 6 de ADVERTENCIA, versionadas como
**rules_v2** (D-032: el techo de R03 se ancla a la fecha del snapshot; D-033: R12 exige
ids distintos). El contrato de cada regla ya está escrito:

    REGLA = función pura: (vehiculo_normalizado, config) -> ReglaResultado
    ReglaResultado: codigo (str) · nivel ("error"|"advertencia") · activada (bool) · detalle (str|None)

Reglas que no se rompen: el crudo se guarda **verbatim** (D-004, D-022) y la normalización ocurre
en la capa Silver; R03 marca como ERROR el año fuera de [1900 … año actual+1] (D-013, techo +1);
R10 usa el rango [$1.000 – $500.000] (D-015); el binario de errores no se altera (D-012); la
coincidencia de modelo es por **igualdad normalizada** con alias explícitos, nunca por subcadena
(D-027, una subcadena daría 403 Corolla en vez de 292); la caché es solo local (D-026); la fecha
de reporte en VET es la clave de idempotencia (D-024).

**Estado:** no se copia aquí. El estado vivo, las cifras y lo que falta están en
**docs/PENDIENTE.md** (fuente de verdad, D-041) y **docs/ESTADO.md**. La web vive en
`https://datos.maryendigital.com/` (repo `mcoderv/CARRO_DATA_WEB_VE`, Worker
`carro-data-web-ve`, D-054); su detalle está en `docs/WEB.md`.

**Infraestructura:** los buckets, la base D1, los secrets, el CORS vigente y lo que dependa del
dueño se consultan en `docs/PENDIENTE.md`, `docs/HANDOVER-IA.md` y `src/config.py`; no se
duplican aquí.

---

## 6 · Lo que NO debes hacer

- No empujar nada a GitHub ni crear, borrar o abrir PRs. Se lee, no se escribe.
- No inventar módulos fuera del mapa de ARQUITECTURA.md: si de verdad hace falta uno nuevo, se
  documenta antes de escribirlo.
- No afirmar cifras que no salgan de un comando ejecutado sobre esta fuente.
- No pedir decisiones sobre cosas ya decididas: búscalas en DECISIONES.md y en el resto de
  documentos antes de preguntar.
- No mezclar cifras, trampas ni vocabulario de otro repositorio del dueño.
- No meter el dato crudo en el repositorio.
- No decir "verificado" si el comando no lo corrió él.
- No rehacer el historial del repositorio sin que te lo pida.
