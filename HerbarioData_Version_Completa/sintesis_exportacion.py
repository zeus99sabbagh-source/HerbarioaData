#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
4. Síntesis y exportación de resultados
Cálculo de indicadores rápidos sobre datos filtrados (total de registros,
cobertura y calidad de campos) y generación de archivos limpios (CSV, XLSX,
JSON y reporte ejecutivo en Markdown).
"""
import csv
import datetime as dt
import json
import os
from collections import Counter

try:
    from ingesta import TOTAL_CAMPOS, cobertura as calcular_cobertura_ingesta
except Exception:
    TOTAL_CAMPOS = 50
    calcular_cobertura_ingesta = None

try:
    import openpyxl
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils import get_column_letter
    OPENPYXL_OK = True
except Exception:
    OPENPYXL_OK = False


CAMPOS_AUDITADOS = [
    ("scientific", "Nombre científico"),
    ("commonEs", "Nombre común (ES)"),
    ("commonEn", "Nombre común (EN)"),
    ("family", "Familia botánica"),
    ("rank", "Rango taxonómico"),
    ("countries", "Distribución por países"),
    ("bioregion", "Biogeografía"),
    ("hasImage", "Disponibilidad de imagen"),
    ("edible", "Uso comestible"),
    ("bloomMonths", "Meses de floración"),
]


def _cobertura_campos(registros):
    """Calcula el % de cobertura de cada campo clave sobre los registros filtrados."""
    n = len(registros)
    if n == 0:
        return {k: 0.0 for k, _ in CAMPOS_AUDITADOS}

    resultado = {}
    for clave, _ in CAMPOS_AUDITADOS:
        if clave in ("hasImage", "edible", "vegetable"):
            presentes = sum(1 for r in registros if bool(r.get(clave)))
        elif clave == "bioregion":
            presentes = sum(1 for r in registros if r.get(clave) not in (None, "", "Global", "Desconocida"))
        elif clave == "family":
            presentes = sum(1 for r in registros if r.get(clave) not in (None, "", "Desconocida", "Sin familia"))
        else:
            presentes = sum(1 for r in registros if r.get(clave) not in (None, "", []))
        resultado[clave] = round(presentes / n * 100, 1)
    return resultado


def calcular_sintesis(registros_filtrados, total_base=None, filtros_activos=None, cola_correcciones=None):
    """
    Calcula indicadores rápidos de volumen, cobertura y calidad sobre el subconjunto filtrado.
    Devuelve un diccionario estructurado listo para UI, tablas o exportación.
    """
    n = len(registros_filtrados)
    total_universo = total_base if total_base is not None else n
    pct_seleccion = round((n / total_universo * 100), 1) if total_universo else 0.0

    filtros_aplicados = {
        k: v for k, v in (filtros_activos or {}).items()
        if k != "sort" and v not in ("", "Todas", "Todos", False, None)
    }

    if n == 0:
        return {
            "fecha_generacion": dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "total_filtrados": 0,
            "total_base": total_universo,
            "porcentaje_muestra": 0.0,
            "filtros_activos": filtros_aplicados,
            "calidad": {
                "completitud_promedio": 0.0,
                "completitud_min": 0,
                "completitud_max": 0,
                "campos_completos_promedio": 0.0,
                "campos_pendientes_promedio": float(TOTAL_CAMPOS),
                "registros_alta_calidad": 0,
                "pct_alta_calidad": 0.0,
                "sin_campos_pendientes": 0,
            },
            "cobertura_campos": [
                {"campo": k, "etiqueta": etq, "cobertura_pct": 0.0, "registros_con_dato": 0}
                for k, etq in CAMPOS_AUDITADOS
            ],
            "top_familias": [],
            "top_paises": [],
            "top_faltantes": [],
            "curacion": {"pendientes": 0, "aprobadas": 0},
        }

    completitudes = [int(r.get("completeness", 0)) for r in registros_filtrados]
    campos_comp = [int(r.get("completeFields", 0)) for r in registros_filtrados]
    campos_pend = [int(r.get("pendingFields", TOTAL_CAMPOS)) for r in registros_filtrados]
    alta_calidad = sum(1 for c in completitudes if c >= 60)

    cob_raw = _cobertura_campos(registros_filtrados)
    cobertura_detalle = [
        {
            "campo": k,
            "etiqueta": etq,
            "cobertura_pct": cob_raw[k],
            "registros_con_dato": int(round(cob_raw[k] * n / 100)),
        }
        for k, etq in CAMPOS_AUDITADOS
    ]

    familias = Counter(r.get("family") or "Sin familia" for r in registros_filtrados)
    paises = Counter(p for r in registros_filtrados for p in (r.get("countries") or []))
    faltantes = Counter(m for r in registros_filtrados for m in (r.get("missingList") or []))

    ids_filtrados = {r["id"] for r in registros_filtrados}
    corr_filtradas = [c for c in (cola_correcciones or []) if c.get("speciesId") in ids_filtrados]

    return {
        "fecha_generacion": dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "total_filtrados": n,
        "total_base": total_universo,
        "porcentaje_muestra": pct_seleccion,
        "filtros_activos": filtros_aplicados,
        "calidad": {
            "completitud_promedio": round(sum(completitudes) / n, 1),
            "completitud_min": min(completitudes),
            "completitud_max": max(completitudes),
            "campos_completos_promedio": round(sum(campos_comp) / n, 1),
            "campos_pendientes_promedio": round(sum(campos_pend) / n, 1),
            "registros_alta_calidad": alta_calidad,
            "pct_alta_calidad": round(alta_calidad / n * 100, 1),
            "sin_campos_pendientes": sum(1 for p in campos_pend if p == 0),
        },
        "cobertura_campos": cobertura_detalle,
        "top_familias": [{"familia": f, "especies": cnt} for f, cnt in familias.most_common(10)],
        "top_paises": [{"pais": p, "especies": cnt} for p, cnt in paises.most_common(10)],
        "top_faltantes": [{"campo_faltante": m, "especies_afectadas": cnt} for m, cnt in faltantes.most_common(10)],
        "curacion": {
            "pendientes": sum(1 for c in corr_filtradas if c.get("status") == "pending"),
            "aprobadas": sum(1 for c in corr_filtradas if c.get("status") == "approved"),
        },
    }


def _fila_limpia(sp, paises_es=None):
    """Normaliza un registro para exportación tabular plana sin valores nulos ni listas crudas."""
    paises_es = paises_es or {}
    paises_raw = sp.get("countries") or []
    paises_trad = [paises_es.get(p, p) for p in paises_raw]
    dom = sp.get("domains") or {}
    return {
        "ID": sp.get("id", ""),
        "Nombre_Cientifico": (sp.get("scientific") or "").strip(),
        "Nombre_Comun_ES": (sp.get("commonEs") or "").strip(),
        "Nombre_Comun_EN": (sp.get("commonEn") or "").strip(),
        "Familia": (sp.get("family") or "Sin familia").strip(),
        "Rango": sp.get("rank") or "Species",
        "Biogeografia": sp.get("bioregion") or "Global",
        "Completitud_Pct": int(sp.get("completeness", 0)),
        "Campos_Completos": int(sp.get("completeFields", 0)),
        "Campos_Pendientes": int(sp.get("pendingFields", 0)),
        "Total_Paises": len(paises_raw),
        "Paises_ES": "; ".join(paises_trad),
        "Paises_ISO_EN": "; ".join(paises_raw),
        "Con_Imagen": "Sí" if sp.get("hasImage") else "No",
        "Comestible": "Sí" if sp.get("edible") else "No",
        "Hortaliza": "Sí" if sp.get("vegetable") else "No",
        "Meses_Floracion": ", ".join(str(m) for m in (sp.get("bloomMonths") or [])),
        "Dom_Taxonomia": dom.get("taxonomy", 0),
        "Dom_Morfologia": dom.get("morphology", 0),
        "Dom_Distribucion": dom.get("distribution", 0),
        "Dom_Ecologia": dom.get("ecology", 0),
        "Dom_Usos_Media": dom.get("usesMedia", 0),
        "Campos_Faltantes_Detalle": " | ".join(sp.get("missingList") or []),
    }


def exportar_csv_limpio(ruta, registros_filtrados, paises_es=None):
    """Exporta una tabla plana limpia en UTF-8 con BOM lista para R, pandas, PowerBI o Excel."""
    filas = [_fila_limpia(sp, paises_es) for sp in registros_filtrados]
    columnas = list(filas[0].keys()) if filas else list(_fila_limpia({}).keys())
    with open(ruta, "w", newline="", encoding="utf-8-sig") as fh:
        writer = csv.DictWriter(fh, fieldnames=columnas)
        writer.writeheader()
        writer.writerows(filas)
    return ruta


def exportar_json_analitico(ruta, registros_filtrados, sintesis):
    """Exporta un paquete JSON estructurado con metadatos de calidad + registros limpios."""
    paquete = {
        "meta": {
            "generado_en": sintesis["fecha_generacion"],
            "total_registros": sintesis["total_filtrados"],
            "total_catalogo_base": sintesis["total_base"],
            "filtros_aplicados": sintesis["filtros_activos"],
        },
        "indicadores_calidad": sintesis["calidad"],
        "cobertura_campos": sintesis["cobertura_campos"],
        "distribuciones": {
            "top_familias": sintesis["top_familias"],
            "top_paises": sintesis["top_paises"],
            "top_campos_faltantes": sintesis["top_faltantes"],
        },
        "registros": registros_filtrados,
    }
    with open(ruta, "w", encoding="utf-8") as fh:
        json.dump(paquete, fh, ensure_ascii=False, indent=2)
    return ruta


def exportar_reporte_markdown(ruta, sintesis, registros_filtrados, paises_es=None):
    """Genera un reporte ejecutivo en Markdown listo para documentación o conversión a PDF."""
    cal = sintesis["calidad"]
    filtros_txt = (
        ", ".join(f"`{k}={v}`" for k, v in sintesis["filtros_activos"].items())
        if sintesis["filtros_activos"]
        else "Ninguno (catálogo completo)"
    )

    lineas = [
        "# Reporte de Síntesis Taxonómica y Calidad de Datos · HerbarioData",
        "",
        f"- **Fecha de generación:** {sintesis['fecha_generacion']}",
        f"- **Registros en selección:** {sintesis['total_filtrados']} de {sintesis['total_base']} ({sintesis['porcentaje_muestra']}%)",
        f"- **Filtros aplicados:** {filtros_txt}",
        "",
        "## 1. Indicadores Rápidos de Calidad",
        "",
        "| Indicador | Valor |",
        "| :--- | :--- |",
        f"| Completitud promedio | **{cal['completitud_promedio']}%** (rango: {cal['completitud_min']}% – {cal['completitud_max']}%) |",
        f"| Campos completos promedio | {cal['campos_completos_promedio']} / {TOTAL_CAMPOS} |",
        f"| Campos pendientes promedio | {cal['campos_pendientes_promedio']} / {TOTAL_CAMPOS} |",
        f"| Registros con alta completitud (≥ 60%) | {cal['registros_alta_calidad']} ({cal['pct_alta_calidad']}%) |",
        f"| Correcciones en cola (aprobadas / pendientes) | {sintesis['curacion']['aprobadas']} / {sintesis['curacion']['pendientes']} |",
        "",
        "## 2. Cobertura por Campo Auditado",
        "",
        "| Campo | Registros con dato | Cobertura (%) |",
        "| :--- | :---: | :---: |",
    ]
    for c in sintesis["cobertura_campos"]:
        lineas.append(f"| {c['etiqueta']} | {c['registros_con_dato']} / {sintesis['total_filtrados']} | {c['cobertura_pct']}% |")

    lineas.extend([
        "",
        "## 3. Principales Brechas de Información (Campos Faltantes)",
        "",
        "| Campo pendiente | Especies afectadas |",
        "| :--- | :---: |",
    ])
    for item in sintesis["top_faltantes"]:
        lineas.append(f"| {item['campo_faltante']} | {item['especies_afectadas']} |")

    lineas.extend([
        "",
        "## 4. Listado Limpio de Especies Filtradas",
        "",
        "| Especie científica | Nombre común (ES) | Familia | Completitud | Países |",
        "| :--- | :--- | :--- | :---: | :---: |",
    ])
    for sp in registros_filtrados:
        lineas.append(
            f"| *{sp.get('scientific', '')}* | {sp.get('commonEs', '—') or '—'} | "
            f"{sp.get('family', '—')} | {sp.get('completeness', 0)}% | {len(sp.get('countries') or [])} |"
        )

    with open(ruta, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lineas) + "\n")
    return ruta


def exportar_excel_reporte(ruta, registros_filtrados, sintesis, paises_es=None):
    """
    Genera un libro Excel (.xlsx) profesional con 3 hojas:
      1. Resumen_Ejecutivo (KPIs, cobertura de campos y brechas)
      2. Especies_Limpias (Tabla normalizada con filtros y formato)
      3. Brechas_y_Familias (Desglose de brechas y familias dominantes)
    """
    if not OPENPYXL_OK:
        ruta_csv = os.path.splitext(ruta)[0] + "_sin_openpyxl.csv"
        exportar_csv_limpio(ruta_csv, registros_filtrados, paises_es)
        raise RuntimeError(
            f"La librería 'openpyxl' no está instalada. Se generó un CSV limpio alternativo en:\n{ruta_csv}"
        )

    wb = openpyxl.Workbook()
    fill_header = PatternFill("solid", fgColor="1D4A35")
    fill_zebra = PatternFill("solid", fgColor="F6F1E4")
    font_header = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
    font_title = Font(name="Calibri", size=14, bold=True, color="1D4A35")
    font_bold = Font(name="Calibri", size=10, bold=True, color="163628")
    font_base = Font(name="Calibri", size=10, color="163628")
    borde_fino = Border(
        left=Side(style="thin", color="D8CEB8"),
        right=Side(style="thin", color="D8CEB8"),
        top=Side(style="thin", color="D8CEB8"),
        bottom=Side(style="thin", color="D8CEB8"),
    )

    # --- HOJA 1: RESUMEN EJECUTIVO ---
    ws1 = wb.active
    ws1.title = "Resumen_Ejecutivo"
    ws1["A1"] = "HerbarioData · Síntesis de Indicadores y Calidad de Datos"
    ws1["A1"].font = font_title
    ws1["A2"] = f"Generado el {sintesis['fecha_generacion']} · Muestra: {sintesis['total_filtrados']} de {sintesis['total_base']} registros ({sintesis['porcentaje_muestra']}%)"
    ws1["A2"].font = font_base

    cal = sintesis["calidad"]
    kpis = [
        ("Total registros filtrados", sintesis["total_filtrados"]),
        ("Total registros en base SQLite", sintesis["total_base"]),
        ("Completitud promedio (%)", cal["completitud_promedio"]),
        ("Campos completos promedio (de 50)", cal["campos_completos_promedio"]),
        ("Campos pendientes promedio (de 50)", cal["campos_pendientes_promedio"]),
        ("Registros alta calidad (≥ 60%)", cal["registros_alta_calidad"]),
        ("Porcentaje alta calidad (%)", cal["pct_alta_calidad"]),
    ]
    ws1.append([])
    ws1.append(["Indicador General", "Valor"])
    for cell in ws1[4]:
        cell.fill = fill_header
        cell.font = font_header
    for k, v in kpis:
        ws1.append([k, v])
        ws1[ws1.max_row][0].font = font_bold
        ws1[ws1.max_row][1].font = font_base

    ws1.append([])
    fila_cob = ws1.max_row + 1
    ws1.append(["Campo Auditado", "Registros con Dato", "Cobertura (%)"])
    for cell in ws1[fila_cob]:
        cell.fill = fill_header
        cell.font = font_header
    for c in sintesis["cobertura_campos"]:
        ws1.append([c["etiqueta"], c["registros_con_dato"], c["cobertura_pct"]])

    # --- HOJA 2: ESPECIES LIMPIAS ---
    ws2 = wb.create_sheet("Especies_Limpias")
    filas = [_fila_limpia(sp, paises_es) for sp in registros_filtrados]
    headers = list(filas[0].keys()) if filas else list(_fila_limpia({}).keys())
    ws2.append(headers)
    for cell in ws2[1]:
        cell.fill = fill_header
        cell.font = font_header
        cell.alignment = Alignment(horizontal="center", vertical="center")

    for idx, f in enumerate(filas, start=2):
        ws2.append(list(f.values()))
        for cell in ws2[idx]:
            cell.font = font_base
            cell.border = borde_fino
            if idx % 2 == 1:
                cell.fill = fill_zebra

    ws2.freeze_panes = "A2"
    ws2.auto_filter.ref = f"A1:{get_column_letter(len(headers))}{max(2, len(filas) + 1)}"

    # --- HOJA 3: BRECHAS Y FAMILIAS ---
    ws3 = wb.create_sheet("Brechas_y_Familias")
    ws3.append(["Top Campos Faltantes", "Especies Afectadas", "", "Top Familias Botánicas", "Especies"])
    for col_idx in (1, 2, 4, 5):
        c = ws3.cell(row=1, column=col_idx)
        c.fill = fill_header
        c.font = font_header

    max_len = max(len(sintesis["top_faltantes"]), len(sintesis["top_familias"]), 1)
    for i in range(max_len):
        f_item = sintesis["top_faltantes"][i] if i < len(sintesis["top_faltantes"]) else {"campo_faltante": "", "especies_afectadas": ""}
        fam_item = sintesis["top_familias"][i] if i < len(sintesis["top_familias"]) else {"familia": "", "especies": ""}
        ws3.append([
            f_item["campo_faltante"],
            f_item["especies_afectadas"],
            "",
            fam_item["familia"],
            fam_item["especies"],
        ])

    for ws in (ws1, ws2, ws3):
        for col in ws.columns:
            ancho = max((len(str(celda.value or "")) for celda in col), default=10)
            ws.column_dimensions[get_column_letter(col[0].column)].width = min(max(ancho + 4, 14), 48)

    wb.save(ruta)
    return ruta


def exportar_paquete_completo(carpeta_destino, registros_filtrados, sintesis, paises_es=None):
    """Genera de una sola vez el lote completo: CSV limpio + JSON analítico + Reporte MD (+ XLSX si disponible)."""
    os.makedirs(carpeta_destino, exist_ok=True)
    stamp = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    archivos = []

    ruta_csv = os.path.join(carpeta_destino, f"herbario_limpio_{stamp}.csv")
    exportar_csv_limpio(ruta_csv, registros_filtrados, paises_es)
    archivos.append(ruta_csv)

    ruta_json = os.path.join(carpeta_destino, f"herbario_sintesis_{stamp}.json")
    exportar_json_analitico(ruta_json, registros_filtrados, sintesis)
    archivos.append(ruta_json)

    ruta_md = os.path.join(carpeta_destino, f"herbario_reporte_{stamp}.md")
    exportar_reporte_markdown(ruta_md, sintesis, registros_filtrados, paises_es)
    archivos.append(ruta_md)

    if OPENPYXL_OK:
        ruta_xlsx = os.path.join(carpeta_destino, f"herbario_analisis_{stamp}.xlsx")
        exportar_excel_reporte(ruta_xlsx, registros_filtrados, sintesis, paises_es)
        archivos.append(ruta_xlsx)

    return archivos
