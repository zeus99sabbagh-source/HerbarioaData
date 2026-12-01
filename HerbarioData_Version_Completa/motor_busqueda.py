#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Módulo de búsqueda, filtrado, sugerencias, tabla pivote y utilidades
para HerbarioData.
"""
import csv
import math
import os
import re
import unicodedata
from dataclasses import dataclass

try:
    import pandas as pd
    import matplotlib.pyplot as plt
    PANDAS_MPL_OK = True
except Exception:
    pd = None
    plt = None
    PANDAS_MPL_OK = False

AQUI = os.path.dirname(os.path.abspath(__file__))
RUTA_DATOS = os.path.join(AQUI, "datos_especies.json")

TOTAL_CAMPOS = 50
PAISES_ES = {}

FILTROS_BASE = {
    "search": "",
    "family": "Todas",
    "rank": "Todos",
    "country": "Todos",
    "sort": "complete",
    "images": False,
    "edible": False,
    "veg": False,
    "high": False,
    "exact": False,
}

_CAMPOS_TEXTO = ("scientific", "commonEs", "commonEn", "family", "bioregion")
_RE_TOKEN = re.compile(r'"[^"]*"|-?"[^"]*"|[^\s]+')
_RE_PALABRA = re.compile(r"[a-z0-9]+")
_ALIAS_CAMPO = {
    "familia": "family",
    "family": "family",
    "rango": "rank",
    "rank": "rank",
    "pais": "country",
    "país": "country",
    "country": "country",
    "bioregion": "bioregion",
    "biogeografia": "bioregion",
    "biogeografía": "bioregion",
}


def normalizar(txt):
    """Minúsculas, sin tildes ni diacríticos."""
    nfkd = unicodedata.normalize("NFKD", str(txt or "").lower())
    return "".join(ch for ch in nfkd if not unicodedata.combining(ch))


def _palabras(txt):
    return _RE_PALABRA.findall(normalizar(txt))


def _bigramas(txt):
    s = normalizar(txt)
    if len(s) < 2:
        return {s} if s else set()
    return {s[i:i + 2] for i in range(len(s) - 1)}


def _damerau_levenshtein_acotada(a, b, limite=2):
    """Distancia de Damerau-Levenshtein con corte temprano si supera `limite`."""
    if a == b:
        return 0
    la, lb = len(a), len(b)
    if abs(la - lb) > limite:
        return limite + 1
    if la == 0:
        return lb
    if lb == 0:
        return la

    d = [[0] * (lb + 1) for _ in range(la + 1)]
    for i in range(la + 1):
        d[i][0] = i
    for j in range(lb + 1):
        d[0][j] = j

    for i in range(1, la + 1):
        fila_min = la + lb + 1
        ca = a[i - 1]
        for j in range(1, lb + 1):
            cb = b[j - 1]
            coste = 0 if ca == cb else 1
            val = min(
                d[i - 1][j] + 1,
                d[i][j - 1] + 1,
                d[i - 1][j - 1] + coste,
            )
            if (
                i > 1
                and j > 1
                and ca == b[j - 2]
                and a[i - 2] == cb
            ):
                val = min(val, d[i - 2][j - 2] + 1)
            d[i][j] = val
            if val < fila_min:
                fila_min = val
        if fila_min > limite:
            return limite + 1

    return d[la][lb] if d[la][lb] <= limite else limite + 1


def analizar_consulta(texto, forzar_exacta=False):
    """
    Parsea consultas con:
      - "frase exacta"
      - -termino o -"frase excluida"
      - campo:valor (ej. familia:rosaceae, pais:espana)
      - palabras normales
    """
    incluidos = []
    excluidos = []
    por_campo = {}
    palabras_libres = []

    for bruto in _RE_TOKEN.findall(str(texto or "")):
        negado = bruto.startswith("-")
        cuerpo = bruto[1:] if negado else bruto
        es_frase = len(cuerpo) >= 2 and cuerpo.startswith('"') and cuerpo.endswith('"')
        limpio = normalizar(cuerpo[1:-1] if es_frase else cuerpo).strip()
        if not limpio:
            continue

        if not negado and not es_frase and ":" in limpio:
            clave, val = limpio.split(":", 1)
            campo_destino = _ALIAS_CAMPO.get(clave.strip())
            val = val.strip()
            if campo_destino and val:
                por_campo.setdefault(campo_destino, []).append(val)
                continue

        if negado:
            excluidos.append(limpio)
        else:
            exacta = bool(forzar_exacta or es_frase)
            incluidos.append((limpio, exacta))
            if not exacta:
                palabras_libres.extend(_RE_PALABRA.findall(limpio))

    return {
        "incluidos": incluidos,
        "excluidos": excluidos,
        "por_campo": por_campo,
        "palabras_libres": palabras_libres,
    }


def _coincide_texto(sp, consulta):
    """Evalúa si una especie cumple la consulta de texto estructurada."""
    if not (consulta["incluidos"] or consulta["excluidos"] or consulta["por_campo"]):
        return True

    texto_base = " ".join(normalizar(sp.get(c, "")) for c in _CAMPOS_TEXTO)

    for campo, valores in consulta["por_campo"].items():
        if campo == "country":
            paises_sp = [
                normalizar(p) + " " + normalizar(PAISES_ES.get(p, ""))
                for p in sp.get("countries", [])
            ]
            hay = " | ".join(paises_sp)
            if not all(v in hay for v in valores):
                return False
        else:
            val_sp = normalizar(sp.get(campo, ""))
            if not all(v in val_sp for v in valores):
                return False

    for exc in consulta["excluidos"]:
        if exc in texto_base:
            return False

    for term, exacta in consulta["incluidos"]:
        if exacta:
            if not re.search(r"(?<![a-z0-9])" + re.escape(term) + r"(?![a-z0-9])", texto_base):
                return False
        else:
            if term not in texto_base:
                return False

    return True


def filtrar(datos, f=None):
    """Filtra y ordena la lista de especies según el diccionario `f`."""
    cfg = dict(FILTROS_BASE)
    if f:
        cfg.update(f)

    consulta = analizar_consulta(cfg.get("search", ""), forzar_exacta=bool(cfg.get("exact")))
    fam = cfg.get("family", "Todas")
    rank = cfg.get("rank", "Todos")
    pais = cfg.get("country", "Todos")
    sort = cfg.get("sort", "complete")

    salida = []
    for sp in datos:
        if fam != "Todas" and sp.get("family") != fam:
            continue
        if rank != "Todos" and sp.get("rank") != rank:
            continue
        if pais != "Todos" and pais not in sp.get("countries", []):
            continue
        if cfg.get("images") and not sp.get("hasImage"):
            continue
        if cfg.get("edible") and not sp.get("edible"):
            continue
        if cfg.get("veg") and not sp.get("vegetable"):
            continue
        if cfg.get("high") and int(sp.get("completeness", 0)) < 60:
            continue
        if not _coincide_texto(sp, consulta):
            continue
        salida.append(sp)

    if sort == "alpha":
        salida.sort(key=lambda x: normalizar(x.get("scientific", "")))
    elif sort == "countries":
        salida.sort(key=lambda x: (-len(x.get("countries", [])), -int(x.get("completeness", 0)), x.get("scientific", "")))
    elif sort == "recent":
        salida.sort(key=lambda x: (int(x.get("recentOrder", 999999)), x.get("scientific", "")))
    else:
        salida.sort(key=lambda x: (-int(x.get("completeness", 0)), -len(x.get("countries", [])), x.get("scientific", "")))

    return salida


def restricciones_activas(f):
    """Cuenta cuántas restricciones están activas en el panel de filtros."""
    if not f:
        return 0
    n = 0
    if str(f.get("search", "")).strip():
        n += 1
    if f.get("family", "Todas") != "Todas":
        n += 1
    if f.get("rank", "Todos") != "Todos":
        n += 1
    if f.get("country", "Todos") != "Todos":
        n += 1
    for k in ("images", "edible", "veg", "high", "exact"):
        if f.get(k):
            n += 1
    return n


def conteo_por_pais(lista):
    """Devuelve {pais_en: [especies...]}."""
    cnt = {}
    for sp in lista:
        for p in sp.get("countries", []):
            cnt.setdefault(p, []).append(sp)
    return cnt


def _valor_agrupacion(sp, clave):
    if clave == "family":
        return sp.get("family") or "Desconocida"
    if clave == "bioregion":
        return sp.get("bioregion") or "Global"
    if clave == "completenessBand":
        c = int(sp.get("completeness", 0))
        if c >= 62:
            return "Alta (≥62%)"
        if c >= 58:
            return "Media (58–61%)"
        return "Baja (<58%)"
    if clave == "attributeGroup":
        if sp.get("vegetable"):
            return "Hortaliza"
        if sp.get("edible"):
            return "Comestible no hortaliza"
        return "Silvestre / otro"
    if clave == "imageStatus":
        return "Con imagen" if sp.get("hasImage") else "Sin imagen"
    return "General"


def pivote(lista, fila_key, col_key, metrica="count"):
    """Calcula tabla pivote dinámica: (filas, cols, matriz, tot_filas, tot_cols, total_gral)."""
    filas = sorted({_valor_agrupacion(sp, fila_key) for sp in lista})
    cols = sorted({_valor_agrupacion(sp, col_key) for sp in lista})
    celdas = {(r, c): [] for r in filas for c in cols}

    for sp in lista:
        r = _valor_agrupacion(sp, fila_key)
        c = _valor_agrupacion(sp, col_key)
        celdas[(r, c)].append(sp)

    def _agg(grupo):
        if not grupo:
            return None
        if metrica == "count":
            return len(grupo)
        if metrica == "avgComplete":
            return sum(int(x.get("completeness", 0)) for x in grupo) / len(grupo)
        if metrica == "avgCountries":
            return sum(len(x.get("countries", [])) for x in grupo) / len(grupo)
        return len(grupo)

    mat = [[_agg(celdas[(r, c)]) for c in cols] for r in filas]
    tf = [_agg([sp for sp in lista if _valor_agrupacion(sp, fila_key) == r]) for r in filas]
    tc = [_agg([sp for sp in lista if _valor_agrupacion(sp, col_key) == c]) for c in cols]
    tot = _agg(lista)
    return filas, cols, mat, tf, tc, tot


def exportar_csv(ruta, lista):
    """Exporta una lista de especies a CSV UTF-8."""
    campos = ["id", "scientific", "commonEs", "commonEn", "family", "rank",
              "completeness", "completeFields", "pendingFields", "edible", "vegetable", "hasImage", "countries"]
    with open(ruta, "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.writer(fh)
        w.writerow(campos)
        for sp in lista:
            w.writerow([
                sp.get("id", ""),
                sp.get("scientific", ""),
                sp.get("commonEs", ""),
                sp.get("commonEn", ""),
                sp.get("family", ""),
                sp.get("rank", ""),
                sp.get("completeness", 0),
                sp.get("completeFields", 0),
                sp.get("pendingFields", 0),
                sp.get("edible", False),
                sp.get("vegetable", False),
                sp.get("hasImage", False),
                "; ".join(PAISES_ES.get(p, p) for p in sp.get("countries", [])),
            ])


def especies_a_dataframe(lista):
    if not PANDAS_MPL_OK:
        return None
    filas = [
        {
            "id": sp.get("id"),
            "especie": sp.get("scientific"),
            "nombre_es": sp.get("commonEs"),
            "familia": sp.get("family"),
            "rango": sp.get("rank"),
            "completitud": sp.get("completeness", 0),
            "paises_count": len(sp.get("countries", [])),
            "comestible": bool(sp.get("edible")),
            "hortaliza": bool(sp.get("vegetable")),
            "con_imagen": bool(sp.get("hasImage")),
        }
        for sp in lista
    ]
    return pd.DataFrame(filas)


def graficar_familias(df, top_n=15):
    if not PANDAS_MPL_OK or df is None or df.empty:
        return None
    resumen = (
        df.groupby("familia", as_index=False)
        .agg(conteo=("especie", "count"), completitud_media=("completitud", "mean"))
        .sort_values(["conteo", "completitud_media"], ascending=[False, False])
        .head(top_n)
    )
    fig, ax = plt.subplots(figsize=(8, 4.5), dpi=100)
    fig.patch.set_facecolor("#EEE5D4")
    ax.set_facecolor("#FBF8F0")
    ax.barh(resumen["familia"][::-1], resumen["conteo"][::-1], color="#519D7A", edgecolor="#1D4A35")
    ax.set_title(f"Top {len(resumen)} familias por número de especies", fontsize=11, fontweight="bold", color="#1D4A35")
    ax.set_xlabel("Cantidad de especies", color="#163628")
    ax.tick_params(colors="#163628")
    fig.tight_layout()
    return fig


@dataclass(frozen=True)
class Sugerencia:
    nombre: str
    etiqueta: str
    similar: bool = False


class MotorBusqueda:
    """Índice en memoria para consultas rápidas, conteo de chips y sugerencias."""

    def __init__(self, datos=None):
        self._datos = []
        self._indice_palabras = {}
        self._indice_bigramas = {}
        self._vocabulario = []
        self.actualizar(datos or [], reconstruir=True)

    def actualizar(self, datos, reconstruir=True):
        self._datos = list(datos or [])
        if reconstruir:
            self._construir_indices()

    def _construir_indices(self):
        idx_pal = {}
        idx_bg = {}
        vocab = set()

        for pos, sp in enumerate(self._datos):
            for campo in ("scientific", "commonEs", "commonEn", "family"):
                val = sp.get(campo, "")
                for w in _palabras(val):
                    if len(w) >= 2:
                        idx_pal.setdefault(w, set()).add(pos)
                        vocab.add(w)
                for bg in _bigramas(val):
                    idx_bg.setdefault(bg, set()).add(pos)

        self._indice_palabras = idx_pal
        self._indice_bigramas = idx_bg
        self._vocabulario = sorted(vocab)

    def consultar(self, filtros=None):
        return filtrar(self._datos, filtros)

    def cuentas(self):
        return {
            "images": sum(1 for x in self._datos if x.get("hasImage")),
            "edible": sum(1 for x in self._datos if x.get("edible")),
            "veg": sum(1 for x in self._datos if x.get("vegetable")),
            "high": sum(1 for x in self._datos if int(x.get("completeness", 0)) >= 60),
        }

    def _palabras_cercanas(self, term, limite=5):
        """Busca palabras del vocabulario cercanas a `term` usando bigramas y Damerau-Levenshtein."""
        t = normalizar(term).strip()
        if len(t) < 2:
            return []

        candidatos = set()
        for bg in _bigramas(t):
            for pos in self._indice_bigramas.get(bg, ()):
                for campo in ("scientific", "commonEs", "commonEn", "family"):
                    for w in _palabras(self._datos[pos].get(campo, "")):
                        if abs(len(w) - len(t)) <= 2 and len(w) >= 2:
                            candidatos.add(w)

        if not candidatos:
            candidatos = {w for w in self._vocabulario if abs(len(w) - len(t)) <= 2}

        max_dist = 2 if len(t) >= 5 else 1
        puntuados = []
        for w in candidatos:
            if w == t:
                continue
            dist = _damerau_levenshtein_acotada(t, w, limite=max_dist)
            if dist <= max_dist:
                puntuados.append((dist, abs(len(w) - len(t)), w))

        puntuados.sort(key=lambda item: (item[0], item[1], item[2]))
        return [w for _, _, w in puntuados[:limite]]

    def sugerir(self, texto, limite=5):
        """
        Devuelve sugerencias por prefijo (autocompletado) o por similitud
        (tolerancia a erratas) cuando no hay coincidencia de prefijo.
        """
        q = normalizar(texto).strip()
        if not q:
            return []

        tokens = q.split()
        ultimo = tokens[-1]
        if len(ultimo) < 2:
            return []

        prefijos = []
        vistos = set()

        for sp in self._datos:
            sci = sp.get("scientific", "")
            es = sp.get("commonEs", "")
            fam = sp.get("family", "")
            campos_busqueda = [
                (sci, f"{sci} · {es}" if es and normalizar(es) != normalizar(sci) else sci),
                (es, f"{es} ({sci})" if sci else es),
                (fam, f"{fam} (familia)"),
            ]
            for raw_val, etiqueta in campos_busqueda:
                pal_norm = _palabras(raw_val)
                if any(p.startswith(ultimo) for p in pal_norm) or normalizar(raw_val).startswith(ultimo):
                    clave = normalizar(raw_val)
                    if clave not in vistos:
                        vistos.add(clave)
                        nombre_sug = raw_val if len(tokens) == 1 else " ".join(tokens[:-1] + [raw_val])
                        prefijos.append(Sugerencia(nombre=nombre_sug, etiqueta=etiqueta, similar=False))
                        if len(prefijos) >= limite:
                            return prefijos

        if prefijos:
            return prefijos[:limite]

        cercanas = self._palabras_cercanas(ultimo, limite=limite)
        sugerencias_sim = []
        for palabra_ok in cercanas:
            for sp in self._datos:
                sci = sp.get("scientific", "")
                es = sp.get("commonEs", "")
                if palabra_ok in _palabras(sci) or palabra_ok in _palabras(es):
                    base_nombre = sci if palabra_ok in _palabras(sci) else es
                    clave = normalizar(base_nombre)
                    if clave not in vistos:
                        vistos.add(clave)
                        nombre_sug = base_nombre if len(tokens) == 1 else " ".join(tokens[:-1] + [palabra_ok])
                        etiqueta = f"{base_nombre} · ¿quisiste decir '{palabra_ok}'?"
                        sugerencias_sim.append(Sugerencia(nombre=nombre_sug, etiqueta=etiqueta, similar=True))
                        break
            if len(sugerencias_sim) >= limite:
                break

        return sugerencias_sim[:limite]


def cargar_datos(ruta=RUTA_DATOS):
    """Carga una lista de especies desde JSON de forma segura."""
    if not ruta or not os.path.exists(ruta):
        return []
    try:
        with open(ruta, encoding="utf-8") as fh:
            datos = json_load_seguro(fh.read())
        return datos if isinstance(datos, list) else []
    except OSError:
        return []


def json_load_seguro(contenido):
    import json
    try:
        return json.loads(contenido)
    except ValueError:
        return []