# AGENTS.md — manual de trabajo para cualquier IA o agente en este repo

> **Este archivo es para ti, no para el dueño del repo.** Dice qué leer según el encargo, cómo
> se corre y qué reglas no se rompen.

---

## 1 · Mapa de lectura: lee solo lo que tu encargo necesite

No hay que leer todo el repo en cada tarea ni repetir el protocolo completo en cada turno.
Lee solo la sección que tu encargo necesite. **Si una decisión o regla afecta al cambio que vas
a hacer, leerla es obligatorio**: el ahorro de tokens no es excusa para ignorar el contrato ni
las decisiones. Busca por D-0XX, R0x, campo o módulo antes de releer un documento entero.

| Si el encargo trata de… | Lee solo… |
|---|---|
| Estado y qué falta | `docs/PENDIENTE.md` (verdad D-041) |
| Por qué de una decisión | `docs/DECISIONES.md`, solo los D-0XX del tema |
| Campo del contrato o JSON | `docs/CONTRATO-DATOS.md`, sección del campo; si es web, `docs/WEB.md` §6-7 |
| Calidad | `docs/REGLAS-CALIDAD.md`, solo las R0x afectadas; `docs/TRAMPAS-DE-DATOS.md` si toca esa trampa |
| Arquitectura o módulo | `docs/ARQUITECTURA.md`, sección del módulo |
| Git, handover o trabajo en repo | `docs/HANDOVER-IA.md` §9 |
| Onboarding o auditoría completa | los 11 documentos de abajo, una sola vez |

Los 11 documentos del proyecto son: `README.md`, `docs/HANDOVER-IA.md`, `docs/PENDIENTE.md`,
`docs/ESTADO.md`, `docs/DECISIONES.md`, `docs/PLAN.md`, `docs/ARQUITECTURA.md`,
`docs/CONTRATO-DATOS.md`, `docs/REGLAS-CALIDAD.md`, `docs/TRAMPAS-DE-DATOS.md` y
`docs/WEB.md`. Se leen todos solo en onboarding o en una auditoría completa; en el trabajo
normal se leen por secciones.

Además, en `.opencode/skills/` hay dos manuales: **`carro-data-ve.md`** (la doctrina de trabajo
con este dueño y la referencia técnica del proyecto) y **`skill-cloudflare.md`** (cómo montar y
verificar la infraestructura de Cloudflare: es **genérica y reutilizable**, no describe este
proyecto en particular). Léelos también por la sección que necesites.

**Precedencia cuando dos documentos se contradigan:**
`DECISIONES.md` > `ARQUITECTURA.md` > `CONTRATO-DATOS.md` > `REGLAS-CALIDAD.md` > `PLAN.md` > `README.md`.

**Estilo de trabajo (`ponytail`):** la skill `ponytail` y `pstack poteto-mode` rigen cómo trabaja
el Dev: cambio mínimo que resuelve la tarea completa, sin abstracciones ni dependencias
innecesarias, pruebas del módulo afectado mientras trabaja y reporte claro de una leída. No
eximen de §4, de `DECISIONES.md` ni de `CONTRATO-DATOS.md`; si choca, mandan esos. El mapa de
lectura de arriba no contradice a `ponytail`: leer solo lo necesario es parte de su método.

**Para el ESTADO del proyecto (qué está hecho y qué falta) manda `docs/PENDIENTE.md`** (D-041):
los demás documentos remiten a él con una fecha, no repiten cifras. Si dos documentos dan dos
números distintos de piezas hechas, gana `PENDIENTE.md`.

**Si algo contradice el código**, el código está mal: gana la documentación. Si no puedes resolverlo,
anótalo como decisión pendiente en `docs/PENDIENTE.md` y **no lo arregles por tu cuenta**.

---

## 2 · Mapa de módulos y piezas

El estado vigente (qué está hecho y qué falta) está solo en `docs/PENDIENTE.md` (D-041) y
`docs/ESTADO.md`; no se copia aquí. Esta tabla dice dónde vive cada pieza base y cómo se valida.

### Existe y funciona

| Archivo | Qué hace | Cómo se valida |
|---|---|---|
| `src/config.py` | Las constantes del pipeline + autoverificación | `python src\config.py` |
| `src/entorno.py` | Carga el `.env` local al importar `config.py` (D-034) | `python src\entorno.py` |
| `src/utilidades.py` | Funciones puras compartidas (texto, número, mediana, coincidencia de modelo) | `python src\utilidades.py` |
| `src/extracto/cliente_api.py` | Cliente HTTP: timeout, reintentos, `Retry-After`, rate-limit, caché local y verificación de esquema | `python src\extracto\cliente_api.py` |
| `src/extracto/fuentes.py` | `catalogo()` y `ventas()`: las dos fuentes, **verbatim** | `python src\extracto\fuentes.py` |
| `src/metricas/diarias.py` | Conteos binarios y las dos medianas | `python src\metricas\diarias.py` |
| `src/metricas/presencia.py` | Nuevos, desaparecidos, vendidos vs retirados y desglose por modelo vigilado | `python src\metricas\presencia.py` |
| `src/calidad/reglas.py` | R01–R14 como funciones puras + registro `rules_v2` | `python src\calidad\reglas.py` |
| `src/calidad/evaluador.py` | Veredicto por vehículo (ok / advertencia / error) | `python src\calidad\evaluador.py` |
| `src/main.py` | Orquestador idempotente de 14 pasos: extrae, sube los crudos, escribe en D1 y publica los 3 JSON; `health.json` siempre | `python src\main.py` |
| `tests/` | Suite completa (14 ficheros, 295 tests), sin red y sin credenciales | `python -m unittest discover -s tests -v` |
| `scripts/verificar_coherencia.py` | Comprueba que los 5 documentos de la Fase 1 en `docs/` sean coherentes entre sí | `python scripts\verificar_coherencia.py` |
| `.github/workflows/reporte-diario.yml` | Cron diario a las 02:30 VET y reejecución manual: corre `python -m src.main` desde la raíz | `python scripts\verificar_workflow.py` |
| `scripts/verificar_workflow.py` | Valida el workflow sin PyYAML ni red (cron, disparadores, comando real, secrets) | `python scripts\verificar_workflow.py` |
| `scripts/verificar_todo.py` | Corredor: corre los diecisiete chequeos (los catorce módulos, el validador del workflow, la suite de tests y la coherencia documental) y devuelve un único código de salida | `python scripts\verificar_todo.py` |

Las piezas en curso, pendientes o cerradas (incluida la web) se consultan en `docs/PENDIENTE.md`;
su mapa de módulos y secuencia de corrida, en `docs/ARQUITECTURA.md`.

> ⚠️ **No inventes módulos que no existan en `docs/ARQUITECTURA.md` / `docs/PENDIENTE.md`.**
> Si necesitas una función nueva, va dentro de un módulo existente. Si de verdad hace falta un
> módulo nuevo, se documenta en `docs/ARQUITECTURA.md` **antes** de escribirlo.

---

## 3 · Cómo se corre

```cmd
python -m src.main
```

El pipeline se ejecuta **como paquete** desde la raíz del proyecto. `python src\main.py` **no
funciona**: los módulos se importan como `from src import config`, que requiere que la raíz esté
en el `sys.path`.

**Un solo comando (no requiere credenciales ni red):**

```cmd
python scripts\verificar_todo.py
```

Corre los **17 chequeos** (los catorce módulos con autoverificación, el validador del workflow,
**la suite completa de `tests/`** y la coherencia de los documentos), imprime un resumen y devuelve
código de salida `1` si alguno falla.
Si algo falla, imprime la salida completa de ese chequeo. **Ejecútalo una sola vez al cerrar la
tarea, antes del commit.** Mientras trabajas, corre solo las pruebas del módulo afectado.

Desde D-040 el gate incluye las reglas, el evaluador y la suite: antes una regresión en esas
piezas pasaba el control previo al commit y llegaba a producción.

Cada chequeo también se puede correr por separado (así se depura uno concreto):

```cmd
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
```

---

## 4 · Reglas que no se rompen

1. **No escribas código sin la orden explícita del dueño ("haz código").** El dueño decide quién
   programa: esta IA u otra.
2. **Todo va en español**: código, comentarios, docstrings, nombres de variables, documentación.
3. **El crudo se guarda verbatim.** Nunca se transforma lo que devuelve la API al archivarlo. Las
   transformaciones van en la capa Silver, y si las reglas cambian se reprocesa desde el crudo.
   Consecuencia concreta: `extracto/fuentes.py` devuelve la respuesta de la API **tal cual**,
   sin normalizar ni limpiar nada (D-004, D-022, `PLAN.md`).
4. **La fecha de reporte (VET) es la clave de idempotencia.** Un día fallido **no** genera reporte:
   el hueco queda visible.
5. **El contrato de datos v1 es aditivo.** Nunca se renombra ni se elimina un campo dentro de v1.
6. **Los secretos son Secrets de GitHub.** Nunca en el repo, nunca en el chat, nunca en la web.
7. **La caché de extracción es solo local.** En GitHub Actions se desactiva (D-026).
8. **Toda decisión técnica se registra** en `docs/DECISIONES.md` antes de implementarse.
9. **GitHub es de SOLO LECTURA para el agente.** El owner hace el commit y el push; el agente le
   entrega los archivos con su ruta exacta de destino y su sha256 (ver `docs/HANDOVER-IA.md` §9).
   En GitHub solo se lee: nada de push, ni crear, ni borrar, ni abrir PRs.

---

## 5 · Vocabulario de este proyecto (y por qué importa)

Este repo es **CARRO_DATA_VE**. Su vocabulario es propio:

| Elemento | En CARRO_DATA_VE |
|---|---|
| Decisiones | `D-001` … `D-051` (tres dígitos) |
| Reglas de calidad | `R01` … `R14` |
| Contrato de datos | `v1`, 57 campos |
| Versión de reglas | `rules_v2` |
| Buckets R2 | `conduce-raw` (privado) / `conduce-publico` (público) |
| Dominio de datos | `datosve.maryendigital.com` |

> ⚠️ **El dueño tiene otro repositorio (`toyota_pruebas` / DATA_VEH) que usa OTRO vocabulario:**
> decisiones `D-01…D-23` (dos dígitos), trampas `T-API-*`, `T-ML-*`, `T-CD-*`, `P-*`, `DP-*`, y un
> estándar de puntuación "oráculo" con DuckDB que **aquí no existe**.
>
> **Mezclar ambos ya pasó una vez**: se escribieron en la memoria de un repo cifras y trampas que
> eran del otro. Si algo no lo mediste con un comando **sobre CARRO_DATA_VE**, no lo afirmes.
> En particular: las trampas de `docs/TRAMPAS-DE-DATOS.md` son **medidas por nosotros en esta
> fuente**, no heredadas de ningún otro proyecto.

---

## 6 · Verificación antes de commit

```cmd
python scripts\verificar_todo.py
```

Debe salir con código `0` y con `RESUMEN: 17 chequeos | 17 correctos | 0 fallos`. Si algún
chequeo falla, **el commit no se hace**: significa que la documentación y el código se
contradicen, o que una regla, el evaluador o la suite se han roto. El runner dice cuál fue el
chequeo que falló y muestra su salida, así que no hay que ir a buscar qué se rompió.

---

## 7 · Estado actual

No se copia aquí: el estado y las cifras vigentes están en **`docs/PENDIENTE.md`** (fuente de
verdad, D-041) y en **`docs/ESTADO.md`**. Si algún documento o tabla de este archivo contradice
a `PENDIENTE.md`, gana `PENDIENTE.md`.
