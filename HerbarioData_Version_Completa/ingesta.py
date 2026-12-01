#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Módulo de ingesta y normalización de bancos de especies para HerbarioData.
Soporta archivos JSON, JSONL y CSV, valida registros y genera un reporte de ingesta.
"""
import csv
import json
import os

TOTAL_CAMPOS = 50
RANGOS_VALIDOS = {"Species", "Subspecies", "Variety", "Form", "Hybrid", "Subvariety"}


class IngestaError(Exception):
    """Error controlado durante la lectura o validación de archivos de ingesta."""


class ReporteIngesta:
    """Resumen de registros aceptados, rechazados y motivos de rechazo."""

    def __init__(self, ruta_archivo, total_leidos=0, aceptados=0, rechazados=0, motivos=None):
        self.ruta_archivo = ruta_archivo
        self.total_leidos = total_leidos
        self.aceptados = aceptados
        self.rechazados = rechazados
        self.motivos = motivos or []

    def resumen(self):
        lineas = [
            f"Archivo: {os.path.basename(self.ruta_archivo)}",
            f"Registros leídos: {self.total_leidos}",
            f"Registros aceptados: {self.aceptados}",
            f"Registros rechazados: {self.rechazados}",
        ]
        if self.motivos:
            lineas.append("")
            lineas.append("Detalle de rechazos (primeros 10):")
            for m in self.motivos[:10]:
                lineas.append(f"• {m}")
            if len(self.motivos) > 10:
                lineas.append(f"• ... y {len(self.motivos) - 10} más.")
        return "\n".join(lineas)


def intervalo_entre_peticiones(por_minuto=60, margen=1.1):
    """Calcula el intervalo seguro en segundos entre peticiones a la API."""
    por_minuto = max(1, int(por_minuto))
    return round(60.0 / por_minuto * margen, 2)


def _a_bool(valor, defecto=False):
    if isinstance(valor, bool):
        return valor
    if valor is None:
        return defecto
    if isinstance(valor, (int, float)):
        return bool(valor)
    txt = str(valor).strip().lower()
    if txt in ("true", "1", "sí", "si", "yes", "y", "s"):
        return True
    if txt in ("false", "0", "no", "n", ""):
        return False
    return defecto


def _a_lista_str(valor):
    if isinstance(valor, list):
        return [str(x).strip() for x in valor if str(x).strip()]
    if isinstance(valor, str):
        s = valor.strip()
        if not s:
            return []
        if s.startswith("["):
            try:
                parsed = json.loads(s)
                if isinstance(parsed, list):
                    return [str(x).strip() for x in parsed if str(x).strip()]
            except ValueError:
                pass
        sep = ";" if ";" in s else ","
        return [parte.strip() for parte in s.split(sep) if parte.strip()]
    return []


def _a_lista_meses(valor, defecto):
    meses = []
    if isinstance(valor, list):
        raw_items = valor
    elif isinstance(valor, str):
        s = valor.strip()
        if not s:
            return list(defecto)
        if s.startswith("["):
            try:
                parsed = json.loads(s)
                raw_items = parsed if isinstance(parsed, list) else []
            except ValueError:
                raw_items = s.split(",")
        else:
            raw_items = s.split(",")
    else:
        return list(defecto)

    for item in raw_items:
        try:
            m = int(str(item).strip())
            if 1 <= m <= 12 and m not in meses:
                meses.append(m)
        except ValueError:
            continue
    return meses or list(defecto)


def _a_dominios(valor, has_image):
    base = {
        "taxonomy": 8.0,
        "morphology": 6.5 if has_image else 4.5,
        "distribution": 6.0,
        "ecology": 5.5,
        "usesMedia": 5.5 if has_image else 3.0,
    }
    if isinstance(valor, dict):
        for k in base:
            if k in valor:
                try:
                    base[k] = float(valor[k])
                except (ValueError, TypeError):
                    pass
    elif isinstance(valor, str) and valor.strip().startswith("{"):
        try:
            parsed = json.loads(valor)
            if isinstance(parsed, dict):
                return _a_dominios(parsed, has_image)
        except ValueError:
            pass
    return base


def _slug_id(scientific, idx):
    limpio = "".join(ch.lower() if ch.isalnum() else "-" for ch in scientific.strip()).strip("-")
    while "--" in limpio:
        limpio = limpio.replace("--", "-")
    return f"{limpio or 'taxon'}_{idx}"


def normalizar_registro(raw, idx=0):
    """
    Valida y normaliza un diccionario crudo a la estructura esperada por SQLite y la UI.
    Lanza ValueError si el registro no es válido.
    """
    if not isinstance(raw, dict):
        raise ValueError(f"Fila/registro #{idx + 1}: no es un objeto válido.")

    scientific = str(
        raw.get("scientific")
        or raw.get("scientific_name")
        or raw.get("Nombre_Cientifico")
        or ""
    ).strip()
    if not scientific:
        raise ValueError(f"Fila/registro #{idx + 1}: falta el nombre científico.")

    common_en = str(
        raw.get("commonEn")
        or raw.get("common_en")
        or raw.get("common_name")
        or raw.get("Nombre_Comun_EN")
        or scientific
    ).strip()

    common_es = str(
        raw.get("commonEs")
        or raw.get("common_es")
        or raw.get("Nombre_Comun_ES")
        or common_en
    ).strip()

    family = str(
        raw.get("family")
        or raw.get("Familia")
        or "Desconocida"
    ).strip() or "Desconocida"

    rank_raw = str(raw.get("rank") or raw.get("Rango") or "Species").strip().capitalize()
    rank = rank_raw if rank_raw in RANGOS_VALIDOS else "Species"

    countries_raw = raw.get("countries")
    if countries_raw is None:
        countries_raw = raw.get("Paises_ISO_EN") or raw.get("Paises_ES") or []
    countries = _a_lista_str(countries_raw)

    has_image = _a_bool(
        raw.get("hasImage") if "hasImage" in raw else raw.get("has_image", raw.get("Con_Imagen", bool(raw.get("image_url")))),
        defecto=False,
    )
    edible = _a_bool(
        raw.get("edible") if "edible" in raw else raw.get("Comestible", False),
        defecto=False,
    )
    vegetable = _a_bool(
        raw.get("vegetable") if "vegetable" in raw else raw.get("Hortaliza", False),
        defecto=False,
    )

    bloom_months = _a_lista_meses(
        raw.get("bloomMonths") if "bloomMonths" in raw else raw.get("bloom_months_json", raw.get("Meses_Floracion")),
        defecto=[5, 6, 7],
    )
    prep_months = _a_lista_meses(
        raw.get("prepMonths") if "prepMonths" in raw else raw.get("prep_months_json"),
        defecto=[4, 8],
    )

    missing_raw = raw.get("missingList") if "missingList" in raw else raw.get("missing_json", raw.get("Campos_Faltantes_Detalle"))
    if isinstance(missing_raw, str) and "|" in missing_raw and not missing_raw.strip().startswith("["):
        missing_list = [x.strip() for x in missing_raw.split("|") if x.strip()]
    else:
        missing_list = _a_lista_str(missing_raw)

    domains = _a_dominios(raw.get("domains") or raw.get("domains_json"), has_image)

    cf_raw = raw.get("completeFields") if "completeFields" in raw else raw.get("complete_fields", raw.get("Campos_Completos"))
    if cf_raw is not None and str(cf_raw).strip() != "":
        try:
            complete_fields = max(0, min(TOTAL_CAMPOS, int(float(cf_raw))))
        except ValueError:
            complete_fields = 25
    else:
        criterios = [
            bool(scientific),
            bool(common_es),
            bool(common_en),
            family != "Desconocida",
            bool(rank),
            bool(countries),
            has_image,
            edible,
            bool(bloom_months),
        ]
        complete_fields = min(TOTAL_CAMPOS, max(15, 18 + sum(criterios) * 2))

    pf_raw = raw.get("pendingFields") if "pendingFields" in raw else raw.get("pending_fields", raw.get("Campos_Pendientes"))
    if pf_raw is not None and str(pf_raw).strip() != "":
        try:
            pending_fields = max(0, min(TOTAL_CAMPOS, int(float(pf_raw))))
        except ValueError:
            pending_fields = TOTAL_CAMPOS - complete_fields
    else:
        pending_fields = TOTAL_CAMPOS - complete_fields

    comp_raw = raw.get("completeness") if "completeness" in raw else raw.get("Completitud_Pct")
    if comp_raw is not None and str(comp_raw).strip() != "":
        try:
            completeness = max(0, min(100, int(round(float(comp_raw)))))
        except ValueError:
            completeness = round(complete_fields / TOTAL_CAMPOS * 100)
    else:
        completeness = round(complete_fields / TOTAL_CAMPOS * 100)

    bioregion = str(
        raw.get("bioregion")
        or raw.get("Biogeografia")
        or "Global"
    ).strip() or "Global"

    rec_raw = raw.get("recentOrder") if "recentOrder" in raw else raw.get("recent_order", idx)
    try:
        recent_order = int(float(rec_raw))
    except (ValueError, TypeError):
        recent_order = idx

    rec_id = str(raw.get("id") or raw.get("ID") or "").strip() or _slug_id(scientific, idx)

    return {
        "id": rec_id,
        "scientific": scientific,
        "commonEn": common_en,
        "commonEs": common_es,
        "family": family,
        "rank": rank,
        "countries": countries,
        "hasImage": has_image,
        "edible": edible,
        "vegetable": vegetable,
        "completeness": completeness,
        "completeFields": complete_fields,
        "pendingFields": pending_fields,
        "missingList": missing_list,
        "recentOrder": recent_order,
        "bioregion": bioregion,
        "bloomMonths": bloom_months,
        "prepMonths": prep_months,
        "domains": domains,
    }


def _leer_crudos(ruta):
    if not os.path.exists(ruta):
        raise IngestaError(f"El archivo no existe:\n{ruta}")

    ext = os.path.splitext(ruta)[1].lower()
    if ext == ".json":
        try:
            with open(ruta, encoding="utf-8-sig") as fh:
                payload = json.load(fh)
        except (OSError, ValueError) as exc:
            raise IngestaError(f"No se pudo leer el JSON '{os.path.basename(ruta)}': {exc}") from exc

        if isinstance(payload, list):
            return payload
        if isinstance(payload, dict):
            for clave in ("data", "registros", "especies", "items"):
                if isinstance(payload.get(clave), list):
                    return payload[clave]
        raise IngestaError("El archivo JSON debe contener una lista de especies o un objeto con 'data'/'registros'.")

    if ext == ".jsonl":
        items = []
        try:
            with open(ruta, encoding="utf-8-sig") as fh:
                for num_linea, linea in enumerate(fh, start=1):
                    txt = linea.strip()
                    if not txt:
                        continue
                    try:
                        items.append(json.loads(txt))
                    except ValueError as exc:
                        raise IngestaError(f"JSONL inválido en la línea {num_linea}: {exc}") from exc
        except OSError as exc:
            raise IngestaError(f"No se pudo abrir '{os.path.basename(ruta)}': {exc}") from exc
        return items

    if ext == ".csv":
        try:
            with open(ruta, encoding="utf-8-sig", newline="") as fh:
                muestra = fh.read(2048)
                fh.seek(0)
                try:
                    dialect = csv.Sniffer().sniff(muestra, delimiters=",;\t")
                except csv.Error:
                    dialect = csv.excel
                reader = csv.DictReader(fh, dialect=dialect)
                if not reader.fieldnames:
                    raise IngestaError("El archivo CSV no tiene encabezados.")
                return [dict(row) for row in reader]
        except OSError as exc:
            raise IngestaError(f"No se pudo leer el CSV '{os.path.basename(ruta)}': {exc}") from exc

    raise IngestaError(f"Formato no soportado ('{ext}'). Usa .json, .jsonl o .csv.")


def ingerir(ruta):
    """
    Lee y valida un banco de especies desde `ruta` (.json, .jsonl, .csv).
    Retorna `(validos, reporte)`.
    """
    crudos = _leer_crudos(ruta)
    validos = []
    motivos = []

    for idx, item in enumerate(crudos):
        try:
            validos.append(normalizar_registro(item, idx=idx))
        except ValueError as exc:
            motivos.append(str(exc))

    reporte = ReporteIngesta(
        ruta_archivo=ruta,
        total_leidos=len(crudos),
        aceptados=len(validos),
        rechazados=len(motivos),
        motivos=motivos,
    )
    return validos, reporte


def cobertura(registros):
    """Devuelve el porcentaje promedio de completitud de una lista de especies."""
    if not registros:
        return 0.0
    return round(sum(float(r.get("completeness", 0)) for r in registros) / len(registros), 1)