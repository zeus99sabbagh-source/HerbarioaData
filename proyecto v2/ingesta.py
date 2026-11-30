import csv
import datetime as dt
import json
import math
import os
import re
import sys
import unicodedata
from collections import Counter
from dataclasses import dataclass, field
from itertools import islice

TOTAL_CAMPOS = 50          # Mismo criterio que la app: 50 campos por especie
MAX_EJEMPLOS = 200         # Incidencias con detalle que se guardan (los conteos son todos)
CAMPOS_OBLIGATORIOS = ("id", "scientific")   # Sin estos, el registro se rechaza

# Trefle: 60 peticiones por minuto en cuentas gratuitas
LIMITE_TREFLE_POR_MINUTO = 60

# Valores que significan "no sé" en el banco. Se tratan como faltantes.
VALORES_DESCONOCIDOS = {"unknown", "desconocido", "n/a", "na", "null", "none", "-", "?"}

_DETALLE = {"faltante": "falta el dato", "invalido": "valor no válido"}

class IngestaError(Exception):
    """El banco no se puede leer: archivo inexistente, formato no soportado o estructura inválida."""

#  Alias de campos: nombres que pueden llegar desde distintas fuentes
ALIAS = {
    "id": ("id", "trefle_id", "identificador"),
    "scientific": ("scientific", "scientific_name", "nombre_cientifico", "taxon"),
    "status": ("status", "estado"),
    "commonEn": ("commonEn", "common_en", "common_name", "nombre_comun_en"),
    "commonEs": ("commonEs", "common_es", "nombre_comun_es"),
    "author": ("author", "autor"),
    "bibliography": ("bibliography", "bibliografia"),
    "year": ("year", "anio", "año"),
    "family": ("family", "familia"),
    "rank": ("rank", "rango"),
    "synonyms": ("synonyms", "sinonimos", "sinónimos"),
    "distribution": ("distribution", "distribucion", "distribución"),
    "countries": ("countries", "paises", "países", "country", "pais"),
    "hasImage": ("hasImage", "has_image", "image_url", "con_imagen"),
    "edible": ("edible", "comestible"),
    "edibleParts": ("edibleParts", "edible_part", "partes_comestibles"),
    "vegetable": ("vegetable", "hortaliza"),
    "bloomMonths": ("bloomMonths", "bloom_months", "floracion", "floración"),
    "completeness": ("completeness", "completitud"),
    "completeFields": ("completeFields", "campos_completos"),
    "pendingFields": ("pendingFields", "campos_pendientes"),
    "collector": ("collector", "colector", "recolector"),
    "collectionDate": ("collectionDate", "fecha", "fecha_colecta", "date"),
    "locality": ("locality", "localidad"),
}

#  Utilidades de texto

def _clave(texto):
    """Clave de comparación: sin acentos, en minúsculas y con espacios simples."""
    s = unicodedata.normalize("NFKD", str(texto))
    s = "".join(c for c in s if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", s).strip().lower()


def _texto(valor):
    """Texto limpio (NFC, espacios colapsados). None si está vacío o es 'unknown'."""
    if valor is None:
        return None
    s = re.sub(r"\s+", " ", unicodedata.normalize("NFC", str(valor))).strip()
    if not s or _clave(s) in VALORES_DESCONOCIDOS:
        return None
    return s


_INDICE_ALIAS = {_clave(alias): canon for canon, aliases in ALIAS.items() for alias in aliases}


def _canonizar_claves(raw):
    """Pasa las claves de un registro a sus nombres canónicos. Ignora las desconocidas."""
    salida = {}
    for k, v in raw.items():
        canon = _INDICE_ALIAS.get(_clave(k))
        if canon is None:
            continue
        if salida.get(canon) in (None, ""):   # Si hay dos alias, gana el primero con valor
            salida[canon] = v
    return salida


def _faltan_obligatorios(claves):
    canon = {_INDICE_ALIAS[_clave(k)] for k in claves if _clave(k) in _INDICE_ALIAS}
    return [c for c in CAMPOS_OBLIGATORIOS if c not in canon]


def intervalo_entre_peticiones(por_minuto=LIMITE_TREFLE_POR_MINUTO, margen=1.1):
    """
    Segundos de pausa entre peticiones para no superar el límite de la API.
    Con 60 por minuto y un margen de 10 %, devuelve 1.1 segundos.
    """
    return round(60 / por_minuto * margen, 2)

#  Normalizadores: cada uno devuelve (valor, problema). problema es None,
#  'faltante' o 'invalido'.
_PALABRA_TAXON = re.compile(r"^[A-Za-zÀ-ÿ][A-Za-zÀ-ÿ-]*$")

def normalizar_taxon(valor):
    """
    'rubus  IDAEUS ' -> 'Rubus idaeus'.
    Admite híbridos con '×' ('Trifolium × hybridum'). El resto (autor, rango
    infraespecífico como 'subsp.') se conserva.
    """
    s = _texto(valor)
    if s is None:
        return None, "faltante"
    partes = s.split(" ")
    if len(partes) >= 3 and partes[1] == "×":
        if not (_PALABRA_TAXON.match(partes[0]) and _PALABRA_TAXON.match(partes[2])):
            return None, "invalido"
        partes[0] = partes[0].capitalize()
        partes[2] = partes[2].lower()
        return " ".join(partes), None
    if len(partes) < 2 or not (_PALABRA_TAXON.match(partes[0]) and _PALABRA_TAXON.match(partes[1])):
        return None, "invalido"
    partes[0] = partes[0].capitalize()
    partes[1] = partes[1].lower()
    return " ".join(partes), None


# Rangos de Trefle (valores de la API: species, ssp, var, form, hybrid, subvar)
# más las formas largas, que también se aceptan.
RANGOS = {
    "species": "Species", "especie": "Species", "sp": "Species", "sp.": "Species",
    "ssp": "Subspecies", "subsp": "Subspecies", "subsp.": "Subspecies",
    "subspecies": "Subspecies", "subespecie": "Subspecies",
    "var": "Variety", "var.": "Variety", "variety": "Variety", "variedad": "Variety",
    "form": "Form", "forma": "Form",
    "hybrid": "Hybrid", "hibrido": "Hybrid",
    "subvar": "Subvariety", "subvar.": "Subvariety", "subvariety": "Subvariety",
    "subvariedad": "Subvariety",
}

def normalizar_rango(valor):
    s = _texto(valor)
    if s is None:
        return None, "faltante"
    canon = RANGOS.get(_clave(s))
    return (canon, None) if canon else (None, "invalido")

def normalizar_texto(valor):
    s = _texto(valor)
    return (s, None) if s else (None, "faltante")

def normalizar_lista_texto(valor, separadores=r"[|;]"):
    """
    Lista de textos sin repetidos. Acepta una lista o un texto separado por
    '|' o ';' (formato de Trefle). Devuelve None si no queda nada.
    """
    if valor is None:
        return None
    if isinstance(valor, str):
        partes = re.split(separadores, valor)
    elif isinstance(valor, (list, tuple)):
        partes = [str(p) for p in valor if p is not None]
    else:
        return None
    limpias = []
    for p in partes:
        s = _texto(p)
        if s and s not in limpias:
            limpias.append(s)
    return limpias or None

def normalizar_colector(valor):
    """Limpia espacios. Acepta 's.n.' (sin número), habitual en herbarios."""
    s = _texto(valor)
    if s is None:
        return None, "faltante"
    if _clave(s) in ("s.n.", "s/n", "sn", "s. n."):
        return "s.n.", None
    if not re.search(r"[A-Za-zÀ-ÿ]{2,}", s):
        return None, "invalido"
    return s, None

_FORMATOS_FECHA = ("%Y-%m-%d", "%Y/%m/%d", "%d/%m/%Y", "%d-%m-%Y", "%d.%m.%Y")

def normalizar_fecha(valor):
    """
    Devuelve 'AAAA-MM-DD' o 'AAAA' si solo hay año.
    Las fechas tipo 05/07/2019 se leen como día/mes/año.
    Rechaza fechas futuras, anteriores a 1700 o imposibles (31/02).
    """
    s = _texto(valor)
    if s is None:
        return None, "faltante"
    hoy = dt.date.today()
    if re.fullmatch(r"\d{4}", s):
        return (s, None) if 1700 <= int(s) <= hoy.year else (None, "invalido")
    for fmt in _FORMATOS_FECHA:
        try:
            d = dt.datetime.strptime(s, fmt).date()
        except ValueError:
            continue
        return (d.isoformat(), None) if (d <= hoy and d.year >= 1700) else (None, "invalido")
    return None, "invalido"

_SI = {"1", "true", "si", "yes", "y", "s"}
_NO = {"0", "false", "no", "n"}

def normalizar_booleano(valor):
    if _texto(valor) is None and not isinstance(valor, bool):
        return None, "faltante"
    if isinstance(valor, bool):
        return valor, None
    s = _clave(valor)
    if s in _SI:
        return True, None
    if s in _NO:
        return False, None
    if s.startswith("http"):          # URL de imagen (formato Trefle): hay imagen
        return True, None
    return None, "invalido"

def normalizar_entero(valor, minimo, maximo):
    s = _texto(valor)
    if s is None:
        return None, "faltante"
    try:
        n = float(s)
    except ValueError:
        return None, "invalido"
    if not math.isfinite(n) or not (minimo <= n <= maximo):
        return None, "invalido"
    return int(round(n)), None

# Meses: Trefle usa abreviaturas en inglés; también se aceptan en español.
# La app espera números del 1 al 12.
MESES = {"jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6,
         "jul": 7, "aug": 8, "sep": 9, "oct": 10, "nov": 11, "dec": 12,
         "ene": 1, "abr": 4, "ago": 8, "dic": 12}

def normalizar_meses(valor):
    """Acepta [5, 6, 7], ['may', 'jun'] o 'jan|feb'. Devuelve números 1-12 ordenados."""
    if isinstance(valor, (list, tuple)):
        elementos = [str(v) for v in valor if v is not None]
    else:
        elementos = normalizar_lista_texto(valor, r"[|,;]") or []
    if not elementos:
        return None, "faltante"
    numeros = set()
    for e in elementos:
        s = _clave(e)
        if s.isdigit() and 1 <= int(s) <= 12:
            numeros.add(int(s))
        elif s in MESES:
            numeros.add(MESES[s])
        else:
            return None, "invalido"
    return sorted(numeros), None

_PAISES_ESTANDAR = {
    "United States of America": ["USA", "US", "EE. UU.", "EE.UU.", "Estados Unidos", "United States"],
    "United Kingdom": ["UK", "Reino Unido", "Gran Bretaña"],
    "Spain": ["España"],
    "France": ["Francia"],
    "Germany": ["Alemania", "Deutschland"],
    "Italy": ["Italia"],
    "Poland": ["Polonia"],
    "Sweden": ["Suecia"],
    "Norway": ["Noruega"],
    "Finland": ["Finlandia"],
    "Russia": ["Rusia", "Federación Rusa"],
    "Ukraine": ["Ucrania"],
    "Turkey": ["Turquía", "Türkiye"],
    "Canada": ["Canadá"],
    "China": [],
    "Iran": ["Irán"],
    "Greece": ["Grecia"],
    "Morocco": ["Marruecos"],
    "Algeria": ["Argelia"],
    "Australia": [],
    "Austria": [],
    "Egypt": ["Egipto"],
    "India": [],
    "Japan": ["Japón"],
    "Mexico": ["México"],
    "New Zealand": ["Nueva Zelanda"],
    "Romania": ["Rumanía", "Rumania"],
    "Switzerland": ["Suiza"],
}
_PAISES = {_clave(v): canon for canon, variantes in _PAISES_ESTANDAR.items()
           for v in [canon, *variantes]}

def normalizar_paises(valor):
    """
    Acepta lista o texto separado por ';' o ','.
    Devuelve (lista_estandarizada, nombres_no_reconocidos).
    Los nombres no reconocidos se conservan tal cual y se reportan.
    """
    if valor is None:
        return None, []
    if isinstance(valor, str):
        partes = re.split(r"[;,]", valor)
    elif isinstance(valor, (list, tuple)):
        partes = [str(p) for p in valor if p is not None]
    else:
        return None, [str(valor)]
    estandar, desconocidos = [], []
    for p in partes:
        s = _texto(p)
        if s is None:
            continue
        canon = _PAISES.get(_clave(s))
        if canon is None:
            desconocidos.append(s)
            canon = s
        if canon not in estandar:
            estandar.append(canon)
    return (estandar or None), desconocidos

#  Incidencias y reporte
@dataclass
class Incidencia:
    registro: str
    campo: str
    tipo: str        # 'faltante' | 'invalido' | 'inconsistente' | 'duplicado' | 'rechazado'
    detalle: str

@dataclass
class ReporteIngesta:
    leidos: int = 0
    aceptados: int = 0
    rechazados: int = 0
    conteo: Counter = field(default_factory=Counter)   # (tipo, campo) -> cuántas veces
    ejemplos: list = field(default_factory=list)       # primeras incidencias con detalle

    def registrar(self, inc):
        self.conteo[(inc.tipo, inc.campo)] += 1
        if len(self.ejemplos) < MAX_EJEMPLOS:
            self.ejemplos.append(inc)

    def resumen(self):
        lineas = [f"Leídos {self.leidos} · aceptados {self.aceptados} · rechazados {self.rechazados}"]
        for (tipo, campo), n in sorted(self.conteo.items(), key=lambda kv: -kv[1]):
            lineas.append(f"  {tipo:<13} {campo:<16} {n}")
        return "\n".join(lineas)

def cobertura(registros, campos):
    """Porcentaje de registros que tienen informado cada campo."""
    n = len(registros)
    if n == 0:
        return {c: 0.0 for c in campos}
    return {c: round(100 * sum(1 for r in registros if r.get(c) not in (None, "", [])) / n, 1)
            for c in campos}


#  Normalización de un registro completo

def normalizar_registro(raw, ubic="?"):
    """
    Normaliza un registro y devuelve (registro, incidencias).
    registro es None si falta un campo obligatorio, el nombre no es válido
    o el registro no es un nombre aceptado. 'raw' no se modifica.
    """
    if not isinstance(raw, dict):
        return None, [Incidencia(ubic, "(registro)", "rechazado", "no es un objeto con campos")]

    c = _canonizar_claves(raw)

    # En Trefle, image_url nulo significa que no hay imagen, no que se desconozca.
    if c.get("hasImage") is None and "image_url" in raw and raw["image_url"] in (None, ""):
        c["hasImage"] = False

    rid = _texto(c.get("id"))
    if rid is None:
        return None, [Incidencia(ubic, "id", "rechazado", "sin identificador")]

    # Solo se guardan nombres aceptados. Los sinónimos se reportan y no se mezclan.
    estado = _texto(c.get("status"))
    if estado is not None and _clave(estado) != "accepted":
        return None, [Incidencia(rid, "status", "rechazado",
                                 f"estado '{estado}': solo se guardan nombres aceptados")]

    sci, problema = normalizar_taxon(c.get("scientific"))
    if problema:
        return None, [Incidencia(rid, "scientific", "rechazado", f"nombre científico: {_DETALLE[problema]}")]

    incs = []

    def revisar(campo, resultado):
        valor, problema = resultado
        if problema:
            incs.append(Incidencia(rid, campo, problema, _DETALLE[problema]))
        return valor

    reg = {"id": rid, "scientific": sci}
    reg["family"] = revisar("family", normalizar_texto(c.get("family")))
    reg["rank"] = revisar("rank", normalizar_rango(c.get("rank")))
    reg["author"] = revisar("author", normalizar_texto(c.get("author")))
    reg["bibliography"] = revisar("bibliography", normalizar_texto(c.get("bibliography")))
    reg["year"] = revisar("year", normalizar_entero(c.get("year"), 1700, dt.date.today().year))

    # Nombres comunes: Trefle puede traer varios separados por '|'.
    nombres_en = normalizar_lista_texto(c.get("commonEn"))
    reg["commonEn"] = revisar("commonEn", (nombres_en[0], None) if nombres_en else (None, "faltante"))
    reg["commonNames"] = nombres_en
    reg["commonEs"] = revisar("commonEs", normalizar_texto(c.get("commonEs")))

    reg["synonyms"] = normalizar_lista_texto(c.get("synonyms")) or []

    reg["hasImage"] = revisar("hasImage", normalizar_booleano(c.get("hasImage")))
    reg["edible"] = revisar("edible", normalizar_booleano(c.get("edible")))
    reg["edibleParts"] = normalizar_lista_texto(c.get("edibleParts"))
    reg["vegetable"] = revisar("vegetable", normalizar_booleano(c.get("vegetable")))
    reg["bloomMonths"] = revisar("bloomMonths", normalizar_meses(c.get("bloomMonths")))

    reg["completeness"] = revisar("completeness", normalizar_entero(c.get("completeness"), 0, 100))
    reg["completeFields"] = revisar("completeFields",
                                    normalizar_entero(c.get("completeFields"), 0, TOTAL_CAMPOS))
    reg["pendingFields"] = revisar("pendingFields",
                                   normalizar_entero(c.get("pendingFields"), 0, TOTAL_CAMPOS))

    reg["collector"] = revisar("collector", normalizar_colector(c.get("collector")))
    reg["collectionDate"] = revisar("collectionDate", normalizar_fecha(c.get("collectionDate")))
    reg["locality"] = revisar("locality", normalizar_texto(c.get("locality")))

    # Distribución: Trefle da regiones (p. ej. 'Europe'), no países.
    # No se convierten en países para no inventar datos.
    dist = c.get("distribution")
    reg["regions"] = None
    if isinstance(dist, dict):
        nativas = normalizar_lista_texto(dist.get("native")) or []
        introducidas = normalizar_lista_texto(dist.get("introduced")) or []
        reg["regions"] = list(dict.fromkeys(nativas + introducidas)) or None

    paises, desconocidos = normalizar_paises(c.get("countries"))
    if paises is None:
        incs.append(Incidencia(rid, "countries", "faltante", _DETALLE["faltante"]))
    for nombre in desconocidos:
        incs.append(Incidencia(rid, "countries", "inconsistente",
                               f"país no estandarizado: '{nombre}' (se conserva el texto original)"))
    reg["countries"] = paises

    # Consistencia entre campos
    if reg["vegetable"] is True and reg["edible"] is False:
        incs.append(Incidencia(rid, "vegetable", "inconsistente",
                               "marcada como hortaliza pero no como comestible"))
    if reg["edible"] is False and reg["edibleParts"]:
        incs.append(Incidencia(rid, "edible", "inconsistente",
                               "marcada como no comestible pero tiene partes comestibles"))
    cf, pf, comp = reg["completeFields"], reg["pendingFields"], reg["completeness"]
    if cf is not None and pf is not None and cf + pf != TOTAL_CAMPOS:
        incs.append(Incidencia(rid, "pendingFields", "inconsistente",
                               f"completos ({cf}) + pendientes ({pf}) ≠ {TOTAL_CAMPOS}"))
    if cf is not None and comp is not None and abs(round(cf / TOTAL_CAMPOS * 100) - comp) > 1:
        incs.append(Incidencia(rid, "completeness", "inconsistente",
                               f"completitud {comp}% no coincide con {cf}/{TOTAL_CAMPOS} campos"))

    # La app concatena y ordena estos campos; None los rompería.
    # Vacío significa 'sin dato' y ya queda reportado arriba.
    for campo in ("family", "commonEn", "commonEs"):
        reg[campo] = reg[campo] or ""
    reg["countries"] = reg["countries"] or []
    reg["bloomMonths"] = reg["bloomMonths"] or []

    return reg, incs

#  Lectura por fuente (sin cargar todo el CSV o JSONL en memoria)
#  Cada fila se entrega como (ubicación, dato_crudo, error_de_lectura)
def _filas_json(ruta):
    with open(ruta, encoding="utf-8") as fh:
        datos = json.load(fh)
    # Trefle envuelve la lista en {"data": [...], "links": {...}}
    if isinstance(datos, dict) and isinstance(datos.get("data"), list):
        datos = datos["data"]
    if not isinstance(datos, list):
        raise IngestaError("El JSON debe ser una lista de registros o un objeto con la lista en 'data'.")
    if datos and isinstance(datos[0], dict):
        faltan = _faltan_obligatorios(datos[0].keys())
        if faltan:
            raise IngestaError(f"Estructura no válida: faltan los campos obligatorios {faltan}.")
    return [(f"registro {i}", r, None) for i, r in enumerate(datos, start=1)]


def _filas_jsonl(ruta):
    with open(ruta, encoding="utf-8") as fh:
        for n, linea in enumerate(fh, start=1):
            if not linea.strip():
                continue
            try:
                yield f"línea {n}", json.loads(linea), None
            except json.JSONDecodeError as exc:
                yield f"línea {n}", None, f"JSON no válido: {exc.msg}"


def _delimitador(ruta):
    with open(ruta, encoding="utf-8-sig", newline="") as fh:
        muestra = fh.read(4096)
    try:
        return csv.Sniffer().sniff(muestra, delimiters=",;\t").delimiter
    except csv.Error:
        return ","


def _validar_csv(ruta):
    """Revisa encabezados antes de leer filas. Devuelve el delimitador detectado."""
    delim = _delimitador(ruta)
    with open(ruta, encoding="utf-8-sig", newline="") as fh:
        encabezados = next(csv.reader(fh, delimiter=delim), None)
    if not encabezados:
        raise IngestaError("El CSV está vacío o no tiene fila de encabezados.")
    faltan = _faltan_obligatorios(encabezados)
    if faltan:
        raise IngestaError(f"Estructura no válida: faltan las columnas obligatorias {faltan}.")
    return delim


def _filas_csv(ruta, delim):
    with open(ruta, encoding="utf-8-sig", newline="") as fh:
        for n, fila in enumerate(csv.DictReader(fh, delimiter=delim), start=2):
            yield f"fila {n}", fila, None


def _por_lotes(iterable, tam):
    it = iter(iterable)
    while True:
        lote = list(islice(it, tam))
        if not lote:
            return
        yield lote


#  Función principal
def ingerir(ruta, tam_lote=1000, progreso=None):
    """
    Lee un banco (.json, .jsonl o .csv) por lotes.
    Devuelve (registros_validos, reporte). El archivo fuente no se modifica.

    progreso: función opcional que recibe el número de filas leídas hasta el momento.
    """
    if not os.path.isfile(ruta):
        raise IngestaError(f"No se encontró el archivo: {ruta}")

    ext = os.path.splitext(ruta)[1].lower()
    if ext == ".json":
        filas = _filas_json(ruta)
    elif ext == ".jsonl":
        filas = _filas_jsonl(ruta)
    elif ext == ".csv":
        filas = _filas_csv(ruta, _validar_csv(ruta))
    else:
        raise IngestaError(f"Formato no soportado: '{ext or 'sin extensión'}'. Usa .json, .jsonl o .csv.")

    reporte = ReporteIngesta()
    validos = []
    ids_vistos = set()
    id_por_nombre = {}

    for lote in _por_lotes(filas, tam_lote):
        for ubic, raw, error in lote:
            reporte.leidos += 1

            if error:
                reporte.registrar(Incidencia(ubic, "(registro)", "rechazado", error))
                reporte.rechazados += 1
                continue

            reg, incs = normalizar_registro(raw, ubic)
            for inc in incs:
                reporte.registrar(inc)
            if reg is None:
                reporte.rechazados += 1
                continue

            if reg["id"] in ids_vistos:
                reporte.registrar(Incidencia(ubic, "id", "duplicado",
                                             f"'{reg['id']}' ya se leyó; se conserva la primera aparición"))
                reporte.rechazados += 1
                continue
            ids_vistos.add(reg["id"])

            nombre = reg["scientific"]
            if nombre in id_por_nombre and id_por_nombre[nombre] != reg["id"]:
                reporte.registrar(Incidencia(reg["id"], "scientific", "inconsistente",
                                             f"'{nombre}' aparece también con el id '{id_por_nombre[nombre]}'"))
            id_por_nombre.setdefault(nombre, reg["id"])

            validos.append(reg)
            reporte.aceptados += 1

        if progreso:
            progreso(reporte.leidos)

    return validos, reporte


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Uso: python ingesta.py <archivo.json|.jsonl|.csv>")
        sys.exit(1)
    try:
        registros, rep = ingerir(sys.argv[1])
    except IngestaError as exc:
        print(f"[Error] {exc}")
        sys.exit(2)
    print(rep.resumen())
    print("\nPrimeras incidencias:")
    for inc in rep.ejemplos[:15]:
        print(f"  {inc.registro:<12} {inc.tipo:<13} {inc.campo:<15} {inc.detalle}")
