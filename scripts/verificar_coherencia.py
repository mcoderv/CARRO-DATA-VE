#!/usr/bin/env python3
"""
verificar_coherencia.py -- CARRO_DATA_VE

Verifica que los documentos de la Fase 1 sean coherentes entre si:
referencias cruzadas, versiones, constantes criticas y campos del contrato.

Grupos: A (integridad), B (decisiones), C (reglas), D (contrato <-> D1),
E (constantes criticas), F (referencias internas), G (cron y zona horaria),
H (el crudo es verbatim y el techo de anos coincide con el codigo).

El grupo H es el primero que cruza CODIGO y DOCUMENTACION: hasta ahi el
script solo comparaba documentos entre si, y por eso pasaron inadvertidas
una linea del mapa de modulos que contradicia a la tabla de
responsabilidades, y un margen +2 que no llegaba a cubrir el ano 2029.

Uso (desde la raiz del proyecto):
    python scripts\\verificar_coherencia.py

Codigo de salida:
    0  = todo correcto (puede haber AVISOS pendientes)
    1  = hay al menos un FALLO

Sin dependencias externas. Salida en ASCII puro para no sufrir con la
pagina de codigos de la consola de Windows.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"

# Documentos de la Fase 1 que deben existir
DOCS_FASE1 = [
    "PLAN.md",
    "DECISIONES.md",
    "ARQUITECTURA.md",
    "CONTRATO-DATOS.md",
    "REGLAS-CALIDAD.md",
]

# Campos del contrato publicado que NO se almacenan en reporte_diario
# porque se derivan en el momento de publicar. Documentado aqui para que
# cualquier campo nuevo tenga que declararse explicitamente.
CAMPOS_DERIVADOS = {
    "contrato_version",    # constante del contrato
    "rango_mediana",       # viene de config.py
    "ventas_reales_total",  # se cuenta sobre el feed de ventas
    "total",               # agregado de la tabla cambios_precio
    "bajadas",             # agregado de la tabla cambios_precio
    "subidas",             # agregado de la tabla cambios_precio
}

# Correspondencia nombre_json <-> columna_d1 cuando difieren
MAPEO_CAMPOS = {
    "codigo": "codigo_regla",
}

# Ficheros .py que SI pueden llevar caracteres fuera de ASCII, con el numero
# de lineas que los llevan. Son los que comparan texto con los .md (que si
# llevan tildes): 6 lineas aqui (la tabla de normalizacion, 3 titulos con
# tilde, la raya de los ids de regla y el patron de "ano actual"), 3 en
# config.py (docstrings y un comentario) y 8 en utilidades.py (docstrings y
# los casos de prueba con "Jose"). Cambiar cualquiera de ellas es una
# decision, no un refactor silencioso: por eso se declaran aqui y se
# comprueban (D-042).
# El valor es (lineas, caracteres) con algo fuera de ASCII. Se cuentan los
# caracteres y no solo las lineas para que anadir un acento a una linea que ya
# los tenia tambien se note.
PY_CON_TILDES_ESPERADOS: dict[str, tuple[int, int]] = {
    "scripts/verificar_coherencia.py": (6, 39),
    "src/config.py": (3, 6),
    "src/utilidades.py": (8, 18),
}

resultados: list[tuple[str, str, str, str]] = []  # (grupo, estado, nombre, detalle)


def registrar(grupo: str, estado: str, nombre: str, detalle: str = "") -> None:
    resultados.append((grupo, estado, nombre, detalle))


def ok(grupo, nombre, detalle=""):
    registrar(grupo, "OK", nombre, detalle)


def fallo(grupo, nombre, detalle=""):
    registrar(grupo, "FALLO", nombre, detalle)


def aviso(grupo, nombre, detalle=""):
    registrar(grupo, "AVISO", nombre, detalle)


def leer(nombre: str) -> str | None:
    """Busca el documento en docs/ y, como alternativa, en la raiz."""
    for ruta in (DOCS / nombre, ROOT / nombre):
        if ruta.is_file():
            return ruta.read_text(encoding="utf-8")
    return None


def leer_config() -> tuple[int, int] | None:
    """(margen, techo) del codigo real, o None si no se pudo leer.

    Es el primer cruce entre codigo y documentacion: el valor que vale es
    el que ejecuta el pipeline, no el que dice un documento.
    """
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    try:
        from src import config
    except Exception:
        return None
    try:
        return int(config.ANIO_MAX_OFFSET), int(config.anio_max())
    except Exception:
        return None


def seccion(texto: str, patron: str) -> str:
    """Contenido de una seccion markdown, hasta el proximo titulo de nivel
    igual o superior al de la seccion (los subtitulos #### quedan dentro)."""
    m = re.search(patron, texto, re.M)
    if not m:
        return ""
    inicio = texto.rfind("\n", 0, m.start()) + 1
    fin = texto.find("\n", m.start())
    linea = texto[inicio:fin if fin != -1 else len(texto)]
    nivel = len(linea) - len(linea.lstrip("#"))
    desde = m.end()
    for h in re.finditer(r"\n(#{1,6}) ", texto[desde:]):
        if len(h.group(1)) <= nivel:
            return texto[desde:desde + h.start()]
    return texto[desde:]


def campos_tabla(texto: str) -> list[str]:
    """Extrae los nombres de campo de una tabla markdown (celdas con backticks)."""
    return re.findall(r"^\| `([a-zA-Z_][a-zA-Z_0-9]*)`", texto, re.M)


def contiene_token(texto: str, token: str) -> bool:
    """True si `token` aparece como pieza completa, no como parte de otra palabra.

    Sin esto, un renombrado como "conduce-publico" -> "conduce-publicoX" pasaria
    inadvertido: el nombre viejo sigue siendo subcadena del nuevo y el chequeo
    de constantes lo daria por bueno.
    """
    patron = r"(?<![\w.-])" + re.escape(token) + r"(?![\w.-])"
    return re.search(patron, texto) is not None


def acentos_no_ascii(ruta: Path) -> tuple[int, int]:
    """(lineas, caracteres) del fichero con algo fuera de ASCII."""
    lineas = 0
    caracteres = 0
    for linea in ruta.read_bytes().split(b"\n"):
        cuantos = sum(1 for byte in linea if byte > 127)
        if cuantos:
            lineas += 1
            caracteres += cuantos
    return lineas, caracteres


def normalizar(texto: str) -> str:
    """Quita acentos y pasa a mayusculas, para comparar de forma robusta."""
    tabla = str.maketrans("áéíóúÁÉÍÓÚñÑüÜ", "aeiouAEIOUnNuU")
    return texto.translate(tabla).upper()


def main() -> int:
    # ------------------------------------------------------------------
    # A. Integridad de los archivos
    # ------------------------------------------------------------------
    textos: dict[str, str] = {}
    faltantes = []
    for nombre in DOCS_FASE1:
        contenido = leer(nombre)
        if contenido is None:
            faltantes.append(nombre)
        else:
            textos[nombre] = contenido

    if faltantes:
        fallo("A", "Los 5 documentos de la Fase 1 existen",
              "faltan: " + ", ".join(faltantes))
    else:
        ok("A", "Los 5 documentos de la Fase 1 existen")

    for nombre, contenido in textos.items():
        lineas = contenido.count("\n")
        if lineas < 100:
            fallo("A", f"{nombre} tiene contenido completo", f"solo {lineas} lineas")
        else:
            ok("A", f"{nombre} tiene contenido completo", f"{lineas} lineas")

    # Caracteres que se colaron de otros alfabetos (comillas de ancho completo, CJK)
    # Se comprueba en TODOS los .md del proyecto, no solo en los 5 de la Fase 1.
    todos_md = {}
    for ruta in sorted(ROOT.glob("*.md")) + sorted(DOCS.glob("*.md")):
        todos_md[ruta.name] = ruta.read_text(encoding="utf-8")
    for nombre, contenido in todos_md.items():
        sucios = {
            ch for ch in contenido
            if 0xFF01 <= ord(ch) <= 0xFF60
            or 0x3000 <= ord(ch) <= 0x303F
            or 0x4E00 <= ord(ch) <= 0x9FFF
        }
        if sucios:
            fallo("A", f"{nombre} sin caracteres de otro alfabeto",
                  " ".join(f"U+{ord(c):04X}" for c in sorted(sucios)))
    if not any(r[1] == "FALLO" and "alfabeto" in r[2] for r in resultados):
        ok("A", f"Los {len(todos_md)} archivos .md del proyecto sin caracteres de otro alfabeto")

    for nombre, contenido in textos.items():
        sucios = {
            ch for ch in contenido
            if 0xFF01 <= ord(ch) <= 0xFF60
            or 0x3000 <= ord(ch) <= 0x303F
            or 0x4E00 <= ord(ch) <= 0x9FFF
        }
    # README.md y .gitignore son entregables de la Fase 1 todavia opcionales
    for pendiente in ("README.md", ".gitignore"):
        if leer(pendiente) is None:
            aviso("A", f"{pendiente} presente en el proyecto",
                  "entregable pendiente de la Fase 1")
        else:
            ok("A", f"{pendiente} presente en el proyecto")

    # AGENTS.md: manual de arranque para cualquier IA. Debe existir y apuntar a la memoria.
    agentes = leer("AGENTS.md")
    if agentes is None:
        fallo("A", "AGENTS.md existe (manual de arranque para cualquier IA)")
    else:
        ok("A", "AGENTS.md existe (manual de arranque para cualquier IA)")
        referenciados = ["docs/PENDIENTE.md", "docs/ESTADO.md", "docs/DECISIONES.md",
                         "docs/TRAMPAS-DE-DATOS.md"]
        faltan_ag = [r for r in referenciados if r not in agentes]
        if faltan_ag:
            fallo("A", "AGENTS.md apunta a los documentos de memoria",
                  "no menciona: " + ", ".join(faltan_ag))
        else:
            ok("A", "AGENTS.md apunta a los documentos de memoria",
               f"{len(referenciados)} referencias")

    if faltantes:
        # sin documentos no se puede seguir verificando
        return imprimir()

    plan = textos["PLAN.md"]
    decisiones = textos["DECISIONES.md"]
    arquitectura = textos["ARQUITECTURA.md"]
    contrato = textos["CONTRATO-DATOS.md"]
    reglas = textos["REGLAS-CALIDAD.md"]

    # ------------------------------------------------------------------
    # B. Decisiones D-XXX
    # ------------------------------------------------------------------
    entradas = re.findall(r"^### (D-\d{3}):", decisiones, re.M)
    idx = seccion(decisiones, r"^## 4\. ÍNDICE DE DECISIONES")
    idx_ids = re.findall(r"^\| (D-\d{3}) \|", idx, re.M)

    if len(entradas) == len(set(entradas)):
        ok("B", "Los IDs de decision son unicos", f"{len(entradas)} decisiones")
    else:
        fallo("B", "Los IDs de decision son unicos", "hay IDs repetidos")

    if set(entradas) == set(idx_ids):
        ok("B", "El indice y las entradas coinciden",
           f"{len(idx_ids)} entradas indexadas")
    else:
        solo_idx = sorted(set(idx_ids) - set(entradas))
        solo_cuerpo = sorted(set(entradas) - set(idx_ids))
        fallo("B", "El indice y las entradas coinciden",
              f"solo en indice: {solo_idx} | solo en cuerpo: {solo_cuerpo}")

    for nombre, contenido in [("PLAN.md", plan),
                               ("ARQUITECTURA.md", arquitectura),
                               ("CONTRATO-DATOS.md", contrato),
                               ("REGLAS-CALIDAD.md", reglas)]:
        referidas = set(re.findall(r"D-\d{3}", contenido))
        huerfanas = sorted(referidas - set(entradas))
        if huerfanas:
            fallo("B", f"Las referencias de {nombre} existen",
                  "no existen: " + ", ".join(huerfanas))
        elif referidas:
            ok("B", f"Las referencias de {nombre} existen",
               f"{len(referidas)} referidas")
        else:
            ok("B", f"Las referencias de {nombre} existen", "sin referencias")

    # ------------------------------------------------------------------
    # C. Reglas R01-R14
    # ------------------------------------------------------------------
    resumen = seccion(reglas, r"^## 3\. RESUMEN DEL CATÁLOGO")
    detalle = seccion(reglas, r"^## 4\. CATÁLOGO DETALLADO")
    resumen_ids = re.findall(r"^\| (R\d{2}) \|", resumen, re.M)
    detalle_ids = re.findall(r"^### (R\d{2}) —", detalle, re.M)

    if resumen_ids == detalle_ids:
        ok("C", "El resumen y el detalle de reglas coinciden",
           f"{len(resumen_ids)} reglas")
    else:
        fallo("C", "El resumen y el detalle de reglas coinciden",
              f"resumen: {resumen_ids} / detalle: {detalle_ids}")

    esperados = [f"R{i:02d}" for i in range(1, 15)]
    if resumen_ids == esperados:
        ok("C", "Las 14 reglas R01-R14 estan catalogadas")
    else:
        fallo("C", "Las 14 reglas R01-R14 estan catalogadas",
              "faltan o sobran: " + ", ".join(
                  sorted(set(esperados) ^ set(resumen_ids))))

    # conteo de niveles declarado en el texto vs. niveles de la tabla resumen
    niveles_resumen = {}
    for linea in resumen.splitlines():
        m = re.match(r"^\| (R\d{2}) \|.*\| (\*\*)?(ERROR|ADVERTENCIA)(\*\*)? \|", linea)
        if m:
            niveles_resumen[m.group(1)] = m.group(3)
    n_err = sum(1 for v in niveles_resumen.values() if v == "ERROR")
    n_adv = sum(1 for v in niveles_resumen.values() if v == "ADVERTENCIA")
    declaracion = re.search(r"(\d+) reglas . (\d+) de nivel ERROR . (\d+) de nivel ADVERTENCIA", reglas)
    if declaracion:
        d_reg, d_err, d_adv = (int(g) for g in declaracion.groups())
        if (d_reg, d_err, d_adv) == (len(niveles_resumen), n_err, n_adv):
            ok("C", "El conteo de niveles declarado coincide con la tabla",
               f"{n_err} ERROR / {n_adv} ADVERTENCIA")
        else:
            fallo("C", "El conteo de niveles declarado coincide con la tabla",
                  f"declarado {d_reg}/{d_err}/{d_adv} vs real "
                  f"{len(niveles_resumen)}/{n_err}/{n_adv}")
    else:
        fallo("C", "El conteo de niveles declarado coincide con la tabla",
              "no se encontro la frase de totales")

    for nombre, contenido in [("PLAN.md", plan), ("ARQUITECTURA.md", arquitectura),
                               ("CONTRATO-DATOS.md", contrato),
                               ("DECISIONES.md", decisiones)]:
        citadas = set(re.findall(r"\bR\d{2}\b", contenido))
        huerfanas = sorted(citadas - set(resumen_ids))
        if huerfanas:
            fallo("C", f"Las reglas citadas en {nombre} existen",
                  "no existen: " + ", ".join(huerfanas))
        elif citadas:
            ok("C", f"Las reglas citadas en {nombre} existen",
               f"{len(citadas)} citadas")

    # ------------------------------------------------------------------
    # D. Contrato de datos <-> esquema D1
    # ------------------------------------------------------------------
    tablas_d1 = {
        t: seccion(arquitectura, rf"^#### `{t}`")
        for t in ("corridas", "reporte_diario", "metricas_modelo", "reglas_diarias",
                  "vehiculos_vistos", "ventas_reales", "cambios_precio")
    }
    cols_d1 = set()
    for t in ("corridas", "reporte_diario", "metricas_modelo", "reglas_diarias",
              "vehiculos_vistos", "ventas_reales", "cambios_precio"):
        cols_d1 |= set(campos_tabla(tablas_d1[t]))

    bloques = {
        "meta": seccion(contrato, r"^### 3\.1 Bloque `meta`"),
        "mercado": seccion(contrato, r"^### 3\.2 Bloque `mercado`"),
        "movimiento": seccion(contrato, r"^### 3\.3 Bloque `movimiento`"),
        "cambios_precio": seccion(contrato, r"^### 3\.4 Bloque `cambios_precio`"),
        "modelos": seccion(contrato, r"^### 3\.5 Bloque `modelos`"),
        "calidad": seccion(contrato, r"^### 3\.6 Bloque `calidad`"),
    }
    for nombre, bloque in bloques.items():
        if not bloque.strip():
            fallo("D", f"El bloque '{nombre}' esta especificado en el contrato")
        else:
            ok("D", f"El bloque '{nombre}' esta especificado en el contrato")

    publicados = []
    for nombre in ("meta", "mercado", "movimiento", "cambios_precio"):
        publicados += campos_tabla(bloques[nombre])
    publicados += campos_tabla(bloques["modelos"])
    publicados += campos_tabla(bloques["calidad"])

    sin_respaldo = [c for c in publicados
                    if MAPEO_CAMPOS.get(c, c) not in cols_d1
                    and c not in CAMPOS_DERIVADOS]
    if sin_respaldo:
        fallo("D", "Todo campo publicado existe en D1 o es derivado",
              "sin respaldo: " + ", ".join(sin_respaldo))
    else:
        ok("D", "Todo campo publicado existe en D1 o es derivado",
           f"{len(publicados)} campos publicados")

    mapeadas = [c for c in publicados if c in MAPEO_CAMPOS]
    sin_documentar = [
        c for c in mapeadas
        if not (f"`{c}`" in arquitectura and MAPEO_CAMPOS[c] in arquitectura
                and f"`{c}`" in contrato and MAPEO_CAMPOS[c] in contrato)
    ]
    if sin_documentar:
        fallo("D", "Los nombres de campo con equivalencia estan documentados",
              "sin documentar: " + ", ".join(sin_documentar))
    else:
        ok("D", "Los nombres de campo con equivalencia estan documentados",
           ", ".join(f"{c} -> {MAPEO_CAMPOS[c]}" for c in mapeadas) or "sin equivalencias")

    # conteo de campos declarado en el resumen maestro
    sec_conteo = seccion(contrato, r"^## 6\. RESUMEN MAESTRO DE CAMPOS")
    filas = re.findall(r"^\| `[^`]+` \| `?([^|]+?)`? \| (\d+) \|", sec_conteo, re.M)
    if filas:
        total_calc = sum(int(n) for _, n in filas)
        declarado = re.search(r"Total de campos del contrato v1: (\d+)", contrato)
        if not declarado:
            fallo("D", "El total de campos del contrato coincide con el resumen",
                  "no se encontro el total declarado")
        elif int(declarado.group(1)) == total_calc:
            ok("D", "El total de campos del contrato coincide con el resumen",
               f"{total_calc} campos")
        else:
            fallo("D", "El total de campos del contrato coincide con el resumen",
                  f"declarado {declarado.group(1)} vs calculado {total_calc}")
    else:
        fallo("D", "El total de campos del contrato coincide con el resumen",
              "no se pudo leer la tabla resumen")

    # invariantes declaradas en el contrato
    for invariante in ("total_vehiculos = sin_errores + con_errores",
                       "desaparecidos = desaparecidos_vendidos + desaparecidos_retirados"):
        if invariante in contrato:
            ok("D", f"Invariante presente: {invariante}")
        else:
            fallo("D", f"Invariante presente: {invariante}")

    # ------------------------------------------------------------------
    # E. Constantes criticas: una sola definicion en todos los documentos
    # ------------------------------------------------------------------
    # Cada constante acepta varias formas legitimas (el PLAN usa "VET/UTC-4",
    # la arquitectura usa la zona IANA). Se listan los documentos donde debe
    # aparecer y se acepta cualquiera de las formas alternativas.
    docs_txt = {
        "PLAN.md": plan, "DECISIONES.md": decisiones, "ARQUITECTURA.md": arquitectura,
        "CONTRATO-DATOS.md": contrato, "REGLAS-CALIDAD.md": reglas,
    }
    constantes = [
        ("bucket privado", ["conduce-raw"],
         ["PLAN.md", "DECISIONES.md", "ARQUITECTURA.md"]),
        ("bucket publico", ["conduce-publico"],
         ["PLAN.md", "DECISIONES.md", "ARQUITECTURA.md"]),
        ("dominio de datos", ["datosve.maryendigital.com"],
         ["PLAN.md", "DECISIONES.md", "ARQUITECTURA.md", "CONTRATO-DATOS.md"]),
        ("zona horaria", ["America/Caracas", "UTC-4"],
         ["PLAN.md", "DECISIONES.md", "ARQUITECTURA.md"]),
        ("version de reglas", ["rules_v2"],
         ["PLAN.md", "DECISIONES.md", "ARQUITECTURA.md", "CONTRATO-DATOS.md",
          "REGLAS-CALIDAD.md"]),
        ("version del pipeline", ["1.0.0", "version_pipeline"],
         ["ARQUITECTURA.md", "CONTRATO-DATOS.md"]),
        ("nombre del pipeline", ["CARRO_DATA_VE"],
         ["PLAN.md", "DECISIONES.md", "ARQUITECTURA.md", "CONTRATO-DATOS.md",
          "REGLAS-CALIDAD.md"]),
    ]
    patron_contrato = re.compile(r"contrato de datos.{0,30}?v1", re.I | re.S)
    if all(patron_contrato.search(docs_txt[d])
           for d in ("PLAN.md", "ARQUITECTURA.md", "CONTRATO-DATOS.md")):
        ok("E", "Constante 'version del contrato' = v1 esta en todos los documentos")
    else:
        faltan = [d for d in ("PLAN.md", "ARQUITECTURA.md", "CONTRATO-DATOS.md")
                  if not patron_contrato.search(docs_txt[d])]
        fallo("E", "Constante 'version del contrato' = v1 esta en todos los documentos",
              "falta en: " + ", ".join(faltan))

    for etiqueta, formas, requeridos in constantes:
        faltan = [d for d in requeridos
                  if not any(contiene_token(docs_txt[d], f) for f in formas)]
        if faltan:
            fallo("E", f"Constante '{etiqueta}' esta en todos los documentos",
                  "falta en: " + ", ".join(faltan))
        else:
            ok("E", f"Constante '{etiqueta}' esta en todos los documentos",
               " / ".join(formas[:2]))

    # umbral de precio: coherente entre reglas y arquitectura
    for etiqueta, formas in (("piso de precio", ["1000", "1.000", "$1.000"]),
                              ("techo de precio", ["500000", "500.000", "$500.000"])):
        en_reglas = any(f in reglas for f in formas)
        en_arq = any(f in arquitectura for f in formas)
        if en_reglas and en_arq:
            ok("E", f"Umbral de precio ({etiqueta}) coincide en reglas y arquitectura")
        else:
            fallo("E", f"Umbral de precio ({etiqueta}) coincide en reglas y arquitectura",
                  f"reglas={en_reglas} arquitectura={en_arq}")

    if "1900" in reglas and "1900" in arquitectura:
        ok("E", "Piso de ano 1900 coincide en reglas y arquitectura")
    else:
        fallo("E", "Piso de ano 1900 coincide en reglas y arquitectura")

    # r2.dev solo puede aparecer como opcion descartada, nunca como URL de consumo
    if contiene_token(contrato, "r2.dev"):
        contexto = contrato[max(0, contrato.find("r2.dev") - 120):contrato.find("r2.dev") + 120]
        if "no se usa" in contexto or "descartad" in contexto.lower():
            ok("E", "r2.dev solo aparece como opcion descartada")
        else:
            fallo("E", "r2.dev solo aparece como opcion descartada",
                  "apareceria como URL de consumo")
    else:
        ok("E", "r2.dev solo aparece como opcion descartada", "no aparece")

    # ------------------------------------------------------------------
    # F. Referencias internas entre documentos
    # ------------------------------------------------------------------
    referenciados = set()
    for contenido in (plan, decisiones, arquitectura, contrato, reglas):
        referenciados |= set(re.findall(r"docs/([A-Za-z0-9\-_]+\.md)", contenido))
    faltan = sorted(r for r in referenciados if leer(r) is None)
    if faltan:
        fallo("F", "Los documentos referenciados existen",
              "no existen: " + ", ".join(faltan))
    else:
        ok("F", "Los documentos referenciados existen",
           f"{len(referenciados)} referenciados")

    # modulos src/ citados en la arquitectura
    # El patron admite digitos: sin ellos, "src/almacenamiento/r2.py" y
    # "src/almacenamiento/d1.py" escapaban del aviso y el gate daba una
    # falsa sensacion de completitud.
    modulos = set(re.findall(r"src/[A-Za-z0-9_/]+\.py", arquitectura))
    ausentes = sorted(m for m in modulos if not (ROOT / m).is_file())
    if modulos:
        if ausentes:
            aviso("F", "Los modulos citados en la arquitectura existen",
                  "aun no creados (Fase 2): " + ", ".join(ausentes[:6])
                  + ("..." if len(ausentes) > 6 else ""))
        else:
            ok("F", "Los modulos citados en la arquitectura existen",
               f"{len(modulos)} modulos")
    else:
        ok("F", "Los modulos citados en la arquitectura existen", "sin referencias")

    # ------------------------------------------------------------------
    # G. Coherencia del plan (documento inmutable: solo se reporta)
    # ------------------------------------------------------------------
    if "30 2 * * *" in arquitectura and "06:30" in plan and "02:30" in plan:
        ok("G", "El cron del plan y el de la arquitectura son equivalentes",
           "30 2 * * * (America/Caracas) = 06:30 UTC = 02:30 VET")
    else:
        aviso("G", "El cron del plan y el de la arquitectura son equivalentes",
              "revisar 30 2 * * * / 02:30 VET / 06:30 UTC")

    if "06:30" in contrato or "America/Caracas" in contrato:
        ok("G", "El contrato declara la zona horaria de la corrida")
    else:
        aviso("G", "El contrato declara la zona horaria de la corrida",
              "no menciona America/Caracas ni 06:30")

    # ------------------------------------------------------------------
    # ------------------------------------------------------------------
    # H. El crudo es verbatim y el techo de anos coincide con el codigo
    # ------------------------------------------------------------------

    # H1a: el crudo no puede describirse como "normalizado". En minuscula la
    # palabra es legitima (texto normalizado, MODOS_VEHICULO); en mayusculas
    # solo aparecia en la linea equivocada del diagrama de modulos.
    usos_mayusculas = []
    for ruta in sorted(ROOT.glob("*.md")) + sorted(DOCS.glob("*.md")):
        for numero, linea in enumerate(ruta.read_text(encoding="utf-8").splitlines(), 1):
            if "NORMALIZAD" in linea:
                usos_mayusculas.append(f"{ruta.name}:{numero}")
    if usos_mayusculas:
        fallo("H", "El crudo no se describe como 'normalizado' en ningun documento",
              "en mayusculas: " + ", ".join(usos_mayusculas[:6]))
    else:
        ok("H", "El crudo no se describe como 'normalizado' en ningun documento")

    # H1b: la convencion "verbatim" tiene que estar declarada donde manda.
    documentos_verbatim = ("PLAN.md", "DECISIONES.md", "ARQUITECTURA.md",
                            "REGLAS-CALIDAD.md", "AGENTS.md")
    faltan_verbatim = [d for d in documentos_verbatim
                        if "verbatim" not in (leer(d) or "").lower()]
    if faltan_verbatim:
        fallo("H", "La convencion 'verbatim' esta declarada en los documentos clave",
              "no aparece en: " + ", ".join(faltan_verbatim))
    else:
        ok("H", "La convencion 'verbatim' esta declarada en los documentos clave",
           f"{len(documentos_verbatim)} documentos")

    # H2: el techo de anos del codigo es el que vale; los documentos deben
    # decir lo mismo. Si el codigo cambia y el documento no, esto falla.
    config_codigo = leer_config()
    if config_codigo is None:
        fallo("H", "El techo de anos del codigo coincide con el de los documentos",
              "no se pudo leer src/config.py")
    else:
        margen_codigo, techo_codigo = config_codigo

        declarados = []
        tabla_config = re.search(r"ANIO_MAX_OFFSET[^0-9]{0,20}?([0-9]+)", arquitectura)
        if tabla_config:
            declarados.append(("ARQUITECTURA.md tabla de configuracion",
                               int(tabla_config.group(1))))
        for texto, nombre in ((reglas, "REGLAS-CALIDAD.md"),
                               (decisiones, "DECISIONES.md"),
                               (leer("TRAMPAS-DE-DATOS.md") or "", "TRAMPAS-DE-DATOS.md")):
            for valor in re.findall(r"a[ñn]o actual *\+ *([0-9]+)", texto, re.I):
                declarados.append((nombre, int(valor)))

        if not declarados:
            fallo("H", "El techo de anos del codigo coincide con el de los documentos",
                  "no se encontro ningun techo declarado en los documentos")
        else:
            erroneos = [f"{d}: {v}" for d, v in declarados if v != margen_codigo]
            if erroneos:
                fallo("H", "El techo de anos del codigo coincide con el de los documentos",
                      f"el codigo usa +{margen_codigo} y los documentos dicen: "
                      + "; ".join(erroneos[:5]))
            else:
                ok("H", "El techo de anos del codigo coincide con el de los documentos",
                   f"margen +{margen_codigo} en {len(declarados)} sitios")

        # El ano literal escrito en los documentos envejece solo: en enero de
        # 2027 seguira diciendo 2027 cuando el techo real sera 2028.
        anios = []
        for texto, nombre in ((reglas, "REGLAS-CALIDAD.md"),
                               (decisiones, "DECISIONES.md"),
                               (leer("TRAMPAS-DE-DATOS.md") or "", "TRAMPAS-DE-DATOS.md")):
            for valor in re.findall(r"hoy:? *([0-9]{4})(?!-)", texto, re.I):
                anios.append((nombre, int(valor)))
        desfasados = sorted({f"{d}: {v}" for d, v in anios if v != techo_codigo})
        if desfasados:
            aviso("H", "El ano del techo escrito en los documentos esta al dia",
                  f"el techo recalculado hoy es {techo_codigo} y los documentos dicen: "
                  + "; ".join(desfasados[:5]))
        else:
            ok("H", "El ano del techo escrito en los documentos esta al dia",
               str(techo_codigo))

    # ------------------------------------------------------------------
    # I. Portabilidad del codigo: las tildes solo donde estan declaradas
    # ------------------------------------------------------------------
    invasores = []
    movidos = []
    # Solo el codigo del proyecto. Nada mas: .venv, site-packages y demas carpetas
    # ajenas no son codigo nuestro y tienen tildeslegitimas (pip, rich, idna...).
    for carpeta in ("src", "scripts", "tests"):
        base = ROOT / carpeta
        if not base.is_dir():
            continue
        for ruta in sorted(base.rglob("*.py")):
            rel = ruta.relative_to(ROOT).as_posix()
            if "__pycache__" in rel:
                continue
            lineas, caracteres = acentos_no_ascii(ruta)
            esperado = PY_CON_TILDES_ESPERADOS.get(rel)
            if esperado is None:
                if lineas:
                    invasores.append(
                        f"{rel} ({lineas} lineas, {caracteres} caracteres)")
            elif (lineas, caracteres) != esperado:
                movidos.append(
                    f"{rel}: {lineas} lineas y {caracteres} caracteres "
                    f"(se esperaban {esperado[0]} y {esperado[1]})")
    if invasores:
        fallo("I", "Las tildes del codigo Python solo estan donde estan declaradas",
              "sin declarar: " + "; ".join(invasores))
    elif movidos:
        aviso("I", "Las tildes del codigo Python solo estan donde estan declaradas",
              "; ".join(movidos))
    else:
        ok("I", "Las tildes del codigo Python solo estan donde estan declaradas",
           f"{len(PY_CON_TILDES_ESPERADOS)} ficheros declarados, "
           f"{sum(v[0] for v in PY_CON_TILDES_ESPERADOS.values())} lineas en total")

    return imprimir()


def imprimir() -> int:
    print("")
    print("=" * 78)
    print(" VERIFICACION DE COHERENCIA -- CARRO_DATA_VE (Fase 1 + codigo)")
    print("=" * 78)
    grupo_actual = None
    for grupo, estado, nombre, detalle in resultados:
        if grupo != grupo_actual:
            grupo_actual = grupo
            print("")
            print(f"--- Grupo {grupo} ---")
        marca = {"OK": "[ OK ]", "FALLO": "[FALLO]", "AVISO": "[AVISO]"}[estado]
        linea = f"{marca} {nombre}"
        if detalle:
            linea += f"  ({detalle})"
        print(linea)
    n_ok = sum(1 for r in resultados if r[1] == "OK")
    n_fallo = sum(1 for r in resultados if r[1] == "FALLO")
    n_aviso = sum(1 for r in resultados if r[1] == "AVISO")
    print("")
    print("=" * 78)
    print(f" RESULTADO: {n_ok} correctos | {n_fallo} fallos | {n_aviso} avisos")
    if n_fallo:
        print(" La Fase 1 NO debe cerrarse hasta resolver los fallos.")
    else:
        print(" Documentos y codigo coherentes entre si.")
    print("=" * 78)
    return 1 if n_fallo else 0


if __name__ == "__main__":
    sys.exit(main())
