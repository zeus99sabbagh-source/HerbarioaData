#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
HerbarioData · Explorador de Biodiversidad Vegetal y Calidad Taxonómica
Interfaz de escritorio en Python (tkinter + SQLite + Pillow opcional).

Ejecutar:   python herbario3_app.py
Requiere:   Python 3.9+ (incluye sqlite3 en la biblioteca estándar).
            Opcional: datos_especies.json para migración inicial a SQLite.
            Opcional: variable de entorno TREFLE_TOKEN o config_trefle.json para sincronizar con Trefle.
Recomendado: pip install pillow
             (activa fondo de acuarela, cristal esmerilado, barra neón y pantalla de carga
              completa; sin Pillow la app funciona igual con un diseño plano de la misma paleta)
Opcional:   una carpeta "fondos/" con tus propias imágenes de hojas (jpg/png sobre fondo blanco);
            se mezclan sobre el crema en lugar de las hojas generadas por código.

Organización del archivo
  1. Constantes y paleta           6. Widgets (botones, chips, KPIs) y contenedores de cristal
  2. Base de datos SQLite y API    7. Gráficos en Canvas (barras, rangos, dispersión, mapa...)
  3. Utilidades de animación       8. Barra de navegación "dark neon lens"
  4. Motor visual (acuarela, cristal, sombras, lente neón)
  5. Pantalla de carga             9. Páginas (pestañas) y ventana principal
"""
import csv
import json
import math
import os
import random
import sqlite3
import time
import traceback
import urllib.error
import urllib.parse
import urllib.request
import zlib
import tkinter as tk
import tkinter.font as tkfont
from tkinter import ttk, filedialog, messagebox, simpledialog

from sintesis_exportacion import (
    calcular_sintesis,
    exportar_csv_limpio,
    exportar_excel_reporte,
    exportar_json_analitico,
    exportar_paquete_completo,
    exportar_reporte_markdown,
)

try:
    from ingesta import IngestaError, ingerir, intervalo_entre_peticiones
    INGESTA_OK = True
except Exception:
    INGESTA_OK = False

    class IngestaError(Exception):
        pass

    def intervalo_entre_peticiones(por_minuto=60, margen=1.1):
        return round(60 / por_minuto * margen, 2)

try:
    import pandas as pd
    import matplotlib.pyplot as plt
    PANDAS_MPL_OK = True
except Exception:
    pd = None
    plt = None
    PANDAS_MPL_OK = False

try:  # Pillow es opcional: sin él se usa el modo plano
    from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageOps, ImageTk
    PIL_OK = True
except Exception:  # ImportError u otro fallo gráfico
    PIL_OK = False

# ═══════════════════════════════════════════════════════════════════════
# 1. CONSTANTES Y PALETA
# ═══════════════════════════════════════════════════════════════════════
CREMA = "#EEE5D4"     # PRINCIPAL   (fondo, superficies)
BOSQUE = "#1D4A35"    # SECUNDARIO  (títulos, botones, selección, barra de navegación)
ICY = "#D1E8E2"       # Icy Green       (celdas, pistas de barras)
DUSTY = "#9FC8B8"     # Dusty Green     (bordes, elementos secundarios)
BOT = "#519D7A"       # Botanical Green (acento, barras)
PINE = "#2B7A5B"      # Deep Pine Green (hover, selección secundaria)
SEA = "#1A6654"       # Deep Sea Green  (énfasis en gráficos)
WHITE = "#FFFFFF"
PAPEL = "#FBF8F0"     # crema muy claro (campos de texto, celdas)
INK = "#163628"       # texto base (verde casi negro)
MUTED = "#617869"     # texto secundario
SOFT = "#E7DECA"      # pistas, filas alternas, hover
LINE = "#D8CEB8"      # líneas finas
NEON = "#4DFFB4"
NEON_RGB = (77, 255, 180)
ERROR = "#9A3B2E"

FUENTE = "Segoe UI"
TITULO = "Georgia"

SPLASH_MIN_MS = 2600

AQUI = os.path.dirname(os.path.abspath(__file__))
RUTA_DB = os.path.join(AQUI, "herbario.db")
RUTA_DATOS = os.path.join(AQUI, "datos_especies.json")
RUTA_ESTADO = os.path.join(AQUI, "estado_herbario.json")

TREFLE_URL = "https://trefle.io/api/v1/species"

TOTAL_CAMPOS = 50
TREFLE_TOTAL = 494655
TREFLE_PAGINAS = 24733

RANGOS = [("Species", "Especie"), ("Subspecies", "Subespecie"), ("Variety", "Variedad"),
          ("Form", "Forma"), ("Hybrid", "Híbrido"), ("Subvariety", "Subvariedad")]
DOMINIOS = [("taxonomy", "Taxonomía y nomenclatura"), ("morphology", "Morfología y follaje"),
            ("distribution", "Distribución y hábitat"), ("ecology", "Ecología y cultivo"),
            ("usesMedia", "Usos, imágenes y referencias")]
MESES = "EFMAMJJASOND"

PAISES_ES = {
    "United Kingdom": "Reino Unido", "France": "Francia", "Spain": "España", "Germany": "Alemania",
    "Italy": "Italia", "Poland": "Polonia", "Sweden": "Suecia", "Norway": "Noruega",
    "Finland": "Finlandia", "Russia": "Rusia", "Ukraine": "Ucrania", "Romania": "Rumanía",
    "Greece": "Grecia", "Austria": "Austria", "Switzerland": "Suiza", "Turkey": "Turquía",
    "Iran": "Irán", "India": "India", "China": "China", "Japan": "Japón", "Morocco": "Marruecos",
    "Algeria": "Argelia", "Egypt": "Egipto", "Canada": "Canadá",
    "United States of America": "Estados Unidos", "Mexico": "México", "Australia": "Australia",
    "New Zealand": "Nueva Zelanda"}

PAIS_XY = {
    "United Kingdom": (54, -2), "France": (46.5, 2.5), "Spain": (40, -3.5), "Germany": (51, 10),
    "Italy": (42.5, 12.5), "Poland": (52, 19), "Sweden": (62, 15), "Norway": (61, 9),
    "Finland": (64, 26), "Russia": (60, 90), "Ukraine": (49, 32), "Romania": (46, 25),
    "Greece": (39, 22), "Austria": (47.5, 14), "Switzerland": (46.8, 8.2), "Turkey": (39, 35),
    "Iran": (32, 53), "India": (22, 79), "China": (35, 103), "Japan": (36, 138),
    "Morocco": (32, -6), "Algeria": (28, 2), "Egypt": (26.5, 30), "Canada": (58, -100),
    "United States of America": (39, -98), "Mexico": (23, -102), "Australia": (-25, 134),
    "New Zealand": (-41, 174)}

CONTINENTES = [
    [(-168, 66), (-162, 70), (-140, 70), (-125, 70), (-95, 72), (-80, 68), (-62, 60), (-55, 52),
     (-66, 45), (-70, 42), (-76, 35), (-81, 30), (-80, 25), (-84, 30), (-90, 29), (-97, 26),
     (-97, 20), (-90, 21), (-87, 21), (-88, 16), (-83, 10), (-78, 8), (-80, 8.5), (-86, 12),
     (-92, 15), (-105, 20), (-110, 24), (-112, 29), (-115, 30), (-118, 34), (-124, 40),
     (-124, 48), (-130, 54), (-138, 59), (-150, 60), (-158, 57), (-165, 60)],
    [(-78, 8), (-72, 12), (-62, 10), (-52, 5), (-50, 0), (-35, -6), (-39, -15), (-41, -22),
     (-48, -26), (-58, -35), (-65, -42), (-68, -52), (-72, -54), (-74, -45), (-72, -30),
     (-70, -18), (-76, -14), (-81, -5), (-80, 0)],
    [(-17, 21), (-10, 30), (-6, 36), (10, 37), (20, 32), (32, 31), (35, 28), (43, 12), (51, 12),
     (41, -2), (40, -15), (35, -25), (27, -34), (18, -34), (12, -18), (13, -6), (9, 4), (-8, 4),
     (-17, 14)],
    [(-9, 37), (-9, 43), (-2, 43.5), (-1, 46), (-4, 48), (2, 51), (8, 54), (9, 57), (12, 56),
     (11, 59), (5, 59), (5, 62), (14, 68), (20, 70), (30, 70), (40, 67), (44, 68), (60, 69),
     (70, 73), (80, 73), (100, 77), (113, 74), (130, 71), (150, 71), (170, 69), (180, 66),
     (178, 62), (163, 60), (156, 57), (156, 51), (142, 52), (140, 48), (135, 43), (129, 41),
     (129, 35), (126, 35), (122, 40), (121, 31), (120, 24), (110, 21), (106, 19), (109, 12),
     (105, 9), (100, 13), (99, 7), (103, 1), (98, 8), (94, 17), (91, 22), (86, 20), (80, 15),
     (78, 8), (73, 17), (72, 21), (67, 24), (61, 25), (57, 26), (56, 27), (50, 30), (48, 29),
     (51, 25), (56, 25), (59, 22), (52, 16), (43, 13), (35, 28), (33, 30), (35, 34), (36, 36),
     (28, 36.5), (26, 40), (23, 40), (23, 37), (21, 38), (19, 42), (14, 45), (12, 44),
     (16, 40), (16, 38), (12, 41), (9, 44), (3, 43), (0, 39), (-2, 37)],
    [(114, -22), (122, -18), (130, -12), (137, -12), (142, -11), (146, -19), (153, -26),
     (150, -37), (141, -38), (135, -35), (130, -32), (115, -34)],
    [(172, -34), (178, -38), (175, -41), (172, -41)],
    [(172, -41), (174, -42), (170, -46), (167, -46)],
    [(-55, 60), (-42, 60), (-20, 70), (-20, 82), (-60, 82), (-70, 76)],
    [(-5, 50), (1, 51), (2, 53), (-2, 56), (-3, 58.5), (-6, 58), (-5, 54), (-3, 53)],
    [(130, 31), (135, 34), (140, 35), (142, 40), (141, 45), (139, 40), (136, 37), (131, 34)],
]

FILTROS_BASE = {"search": "", "family": "Todas", "rank": "Todos", "country": "Todos",
                "sort": "complete", "images": False, "edible": False, "veg": False, "high": False}
ORDENES = {"complete": "Más completas primero", "alpha": "Nombre científico A–Z",
           "countries": "Mayor cobertura por país", "recent": "Recién revisadas"}

ESPECIES_SEMILLA = [
    {
        "id": "seed_1",
        "scientific": "Quercus robur",
        "commonEn": "English oak",
        "commonEs": "Roble común",
        "family": "Fagaceae",
        "rank": "Species",
        "countries": ["United Kingdom", "France", "Spain", "Germany", "Poland", "Sweden"],
        "hasImage": True,
        "edible": True,
        "vegetable": False,
        "completeness": 64,
        "completeFields": 32,
        "pendingFields": 18,
        "missingList": ["pH mínimo del suelo", "Tolerancia a salinidad", "Fijación de nitrógeno"],
        "recentOrder": 1,
        "bioregion": "Paleártico",
        "bloomMonths": [4, 5],
        "prepMonths": [3, 9, 10],
        "domains": {"taxonomy": 9.0, "morphology": 7.5, "distribution": 8.0, "ecology": 6.0, "usesMedia": 6.5},
    },
    {
        "id": "seed_2",
        "scientific": "Taraxacum officinale",
        "commonEn": "Common dandelion",
        "commonEs": "Diente de león",
        "family": "Asteraceae",
        "rank": "Species",
        "countries": ["United Kingdom", "France", "Spain", "Germany", "Italy", "Canada", "United States of America"],
        "hasImage": True,
        "edible": True,
        "vegetable": True,
        "completeness": 62,
        "completeFields": 31,
        "pendingFields": 19,
        "missingList": ["Profundidad radicular", "Fotoperiodo crítico"],
        "recentOrder": 2,
        "bioregion": "Holártico",
        "bloomMonths": [4, 5, 6, 7, 8],
        "prepMonths": [3, 9, 10],
        "domains": {"taxonomy": 8.5, "morphology": 7.0, "distribution": 8.5, "ecology": 5.5, "usesMedia": 7.0},
    },
    {
        "id": "seed_3",
        "scientific": "Pinus sylvestris",
        "commonEn": "Scots pine",
        "commonEs": "Pino silvestre",
        "family": "Pinaceae",
        "rank": "Species",
        "countries": ["Spain", "France", "Germany", "Poland", "Sweden", "Norway", "Finland", "Russia"],
        "hasImage": True,
        "edible": False,
        "vegetable": False,
        "completeness": 60,
        "completeFields": 30,
        "pendingFields": 20,
        "missingList": ["Índice foliar específico", "Resistencia a heladas tardías"],
        "recentOrder": 3,
        "bioregion": "Paleártico",
        "bloomMonths": [5, 6],
        "prepMonths": [4, 9],
        "domains": {"taxonomy": 9.0, "morphology": 7.0, "distribution": 8.0, "ecology": 6.0, "usesMedia": 5.5},
    },
    {
        "id": "seed_4",
        "scientific": "Urtica dioica",
        "commonEn": "Stinging nettle",
        "commonEs": "Ortiga mayor",
        "family": "Urticaceae",
        "rank": "Species",
        "countries": ["United Kingdom", "France", "Germany", "Italy", "Russia", "China", "Japan", "Canada"],
        "hasImage": True,
        "edible": True,
        "vegetable": True,
        "completeness": 58,
        "completeFields": 29,
        "pendingFields": 21,
        "missingList": ["Densidad de tricomas", "Contenido mineral foliar"],
        "recentOrder": 4,
        "bioregion": "Holártico",
        "bloomMonths": [6, 7, 8, 9],
        "prepMonths": [4, 5, 10],
        "domains": {"taxonomy": 8.5, "morphology": 6.5, "distribution": 7.5, "ecology": 5.5, "usesMedia": 6.0},
    },
    {
        "id": "seed_5",
        "scientific": "Dypsis lutescens",
        "commonEn": "Areca palm",
        "commonEs": "Palmera areca",
        "family": "Arecaceae",
        "rank": "Species",
        "countries": ["India", "China", "Mexico", "Australia"],
        "hasImage": False,
        "edible": False,
        "vegetable": False,
        "completeness": 56,
        "completeFields": 28,
        "pendingFields": 22,
        "missingList": ["Fotografía de inflorescencia", "Precipitación mínima anual", "Tipo de fruto detallado"],
        "recentOrder": 5,
        "bioregion": "Paleotropical",
        "bloomMonths": [5, 6, 7],
        "prepMonths": [3, 4, 8],
        "domains": {"taxonomy": 8.0, "morphology": 6.0, "distribution": 6.0, "ecology": 5.0, "usesMedia": 4.0},
    },
]


# ═══════════════════════════════════════════════════════════════════════
# 2. BASE DE DATOS SQLITE Y CONEXIÓN A LA API TREFLE
# ═══════════════════════════════════════════════════════════════════════
class BaseDatosHerbario:
    """Capa de persistencia SQLite para especies, correcciones de curación y estado de UI."""

    def __init__(self, ruta_db=RUTA_DB):
        self.ruta_db = ruta_db
        self._inicializar_esquema()

    def _conectar(self):
        conn = sqlite3.connect(self.ruta_db)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        return conn

    def _inicializar_esquema(self):
        with self._conectar() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS especies (
                    id TEXT PRIMARY KEY,
                    scientific TEXT NOT NULL,
                    common_en TEXT NOT NULL,
                    common_es TEXT NOT NULL,
                    family TEXT NOT NULL,
                    rank TEXT NOT NULL,
                    countries_json TEXT NOT NULL,
                    has_image INTEGER NOT NULL DEFAULT 0,
                    edible INTEGER NOT NULL DEFAULT 0,
                    vegetable INTEGER NOT NULL DEFAULT 0,
                    completeness INTEGER NOT NULL DEFAULT 0,
                    complete_fields INTEGER NOT NULL DEFAULT 0,
                    pending_fields INTEGER NOT NULL DEFAULT 50,
                    missing_json TEXT NOT NULL,
                    recent_order INTEGER NOT NULL DEFAULT 0,
                    bioregion TEXT NOT NULL DEFAULT 'Global',
                    bloom_months_json TEXT NOT NULL,
                    prep_months_json TEXT NOT NULL,
                    domains_json TEXT NOT NULL,
                    fuente TEXT NOT NULL DEFAULT 'local',
                    actualizado_en TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                );

                CREATE TABLE IF NOT EXISTS correcciones (
                    id INTEGER PRIMARY KEY,
                    species_id TEXT NOT NULL,
                    field TEXT NOT NULL,
                    value TEXT NOT NULL,
                    author TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'pending',
                    creado_en TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (species_id) REFERENCES especies(id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS estado_app (
                    clave TEXT PRIMARY KEY,
                    valor_json TEXT NOT NULL
                );

                CREATE INDEX IF NOT EXISTS idx_especies_family ON especies(family);
                CREATE INDEX IF NOT EXISTS idx_especies_rank ON especies(rank);
                CREATE INDEX IF NOT EXISTS idx_correcciones_species ON correcciones(species_id);
                """
            )

    def contar_especies(self):
        with self._conectar() as conn:
            row = conn.execute("SELECT COUNT(*) AS total FROM especies").fetchone()
            return int(row["total"]) if row else 0

    def guardar_especies(self, lista, fuente="local"):
        if not lista:
            return
        filas = []
        for idx, sp in enumerate(lista):
            cf = int(sp.get("completeFields", 25))
            pf = int(sp.get("pendingFields", max(0, TOTAL_CAMPOS - cf)))
            comp = int(sp.get("completeness", round(cf / TOTAL_CAMPOS * 100)))
            filas.append((
                str(sp.get("id", f"sp_{idx}")),
                sp.get("scientific") or "Taxon sin nombre",
                sp.get("commonEn") or sp.get("scientific") or "Sin nombre común",
                sp.get("commonEs") or sp.get("commonEn") or sp.get("scientific") or "Sin nombre común",
                sp.get("family") or "Desconocida",
                sp.get("rank") if sp.get("rank") in dict(RANGOS) else "Species",
                json.dumps(sp.get("countries") or ["United States of America"], ensure_ascii=False),
                1 if sp.get("hasImage") else 0,
                1 if sp.get("edible") else 0,
                1 if sp.get("vegetable") else 0,
                comp,
                cf,
                pf,
                json.dumps(sp.get("missingList") or [], ensure_ascii=False),
                int(sp.get("recentOrder", idx)),
                sp.get("bioregion") or "Global",
                json.dumps(sp.get("bloomMonths") or [5, 6, 7], ensure_ascii=False),
                json.dumps(sp.get("prepMonths") or [4, 8], ensure_ascii=False),
                json.dumps(sp.get("domains") or {
                    "taxonomy": 8.0, "morphology": 5.0, "distribution": 5.0, "ecology": 5.0, "usesMedia": 4.0
                }, ensure_ascii=False),
                fuente,
            ))

        with self._conectar() as conn:
            conn.executemany(
                """
                INSERT INTO especies (
                    id, scientific, common_en, common_es, family, rank,
                    countries_json, has_image, edible, vegetable,
                    completeness, complete_fields, pending_fields, missing_json,
                    recent_order, bioregion, bloom_months_json, prep_months_json,
                    domains_json, fuente, actualizado_en
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
                ON CONFLICT(id) DO UPDATE SET
                    scientific = excluded.scientific,
                    common_en = excluded.common_en,
                    common_es = excluded.common_es,
                    family = excluded.family,
                    rank = excluded.rank,
                    countries_json = excluded.countries_json,
                    has_image = excluded.has_image,
                    edible = excluded.edible,
                    vegetable = excluded.vegetable,
                    completeness = excluded.completeness,
                    complete_fields = excluded.complete_fields,
                    pending_fields = excluded.pending_fields,
                    missing_json = excluded.missing_json,
                    recent_order = excluded.recent_order,
                    bioregion = excluded.bioregion,
                    bloom_months_json = excluded.bloom_months_json,
                    prep_months_json = excluded.prep_months_json,
                    domains_json = excluded.domains_json,
                    fuente = excluded.fuente,
                    actualizado_en = CURRENT_TIMESTAMP
                """,
                filas,
            )

    def obtener_especies(self):
        with self._conectar() as conn:
            rows = conn.execute("SELECT * FROM especies ORDER BY recent_order ASC, scientific ASC").fetchall()
        salida = []
        for r in rows:
            salida.append({
                "id": r["id"],
                "scientific": r["scientific"],
                "commonEn": r["common_en"],
                "commonEs": r["common_es"],
                "family": r["family"],
                "rank": r["rank"],
                "countries": json.loads(r["countries_json"]),
                "hasImage": bool(r["has_image"]),
                "edible": bool(r["edible"]),
                "vegetable": bool(r["vegetable"]),
                "completeness": int(r["completeness"]),
                "completeFields": int(r["complete_fields"]),
                "pendingFields": int(r["pending_fields"]),
                "missingList": json.loads(r["missing_json"]),
                "recentOrder": int(r["recent_order"]),
                "bioregion": r["bioregion"],
                "bloomMonths": json.loads(r["bloom_months_json"]),
                "prepMonths": json.loads(r["prep_months_json"]),
                "domains": json.loads(r["domains_json"]),
                "fuente": r["fuente"],
            })
        return salida

    def obtener_correcciones(self):
        with self._conectar() as conn:
            rows = conn.execute(
                "SELECT id, species_id, field, value, author, status FROM correcciones ORDER BY id ASC"
            ).fetchall()
        return [
            {
                "id": int(r["id"]),
                "speciesId": r["species_id"],
                "field": r["field"],
                "value": r["value"],
                "author": r["author"],
                "status": r["status"],
            }
            for r in rows
        ]

    def insertar_correccion(self, item):
        with self._conectar() as conn:
            conn.execute(
                """
                INSERT INTO correcciones (id, species_id, field, value, author, status)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    int(item["id"]),
                    str(item["speciesId"]),
                    str(item["field"]),
                    str(item["value"]),
                    str(item["author"]),
                    str(item.get("status", "pending")),
                ),
            )

    def actualizar_estado_correccion(self, corr_id, nuevo_estado):
        with self._conectar() as conn:
            conn.execute(
                "UPDATE correcciones SET status = ? WHERE id = ?",
                (nuevo_estado, int(corr_id)),
            )

    def vaciar_correcciones(self):
        with self._conectar() as conn:
            conn.execute("DELETE FROM correcciones")

    def leer_estado(self):
        with self._conectar() as conn:
            rows = conn.execute("SELECT clave, valor_json FROM estado_app").fetchall()
        estado = {}
        for r in rows:
            try:
                estado[r["clave"]] = json.loads(r["valor_json"])
            except ValueError:
                pass
        return estado

    def guardar_estado(self, filtros, pestana):
        pares = [
            ("filtros", json.dumps(filtros, ensure_ascii=False)),
            ("pestana", json.dumps(pestana, ensure_ascii=False)),
        ]
        with self._conectar() as conn:
            conn.executemany(
                """
                INSERT INTO estado_app (clave, valor_json)
                VALUES (?, ?)
                ON CONFLICT(clave) DO UPDATE SET valor_json = excluded.valor_json
                """,
                pares,
            )

    def migrar_json_si_vacia(self, ruta_json=RUTA_DATOS, ruta_estado_json=RUTA_ESTADO):
        if self.contar_especies() == 0:
            if os.path.exists(ruta_json):
                try:
                    with open(ruta_json, encoding="utf-8") as fh:
                        datos = json.load(fh)
                    if isinstance(datos, list) and datos:
                        self.guardar_especies(datos, fuente="json_migrado")
                except (OSError, ValueError) as exc:
                    print(f"[HerbarioData] No se pudo migrar {ruta_json}: {exc}")
            if self.contar_especies() == 0:
                self.guardar_especies(ESPECIES_SEMILLA, fuente="semilla")

        if os.path.exists(ruta_estado_json) and not self.leer_estado():
            try:
                with open(ruta_estado_json, encoding="utf-8") as fh:
                    est = json.load(fh)
                if isinstance(est, dict):
                    self.guardar_estado(est.get("filtros", FILTROS_BASE), est.get("pestana", "Resumen"))
                    ids_validos = {sp["id"] for sp in self.obtener_especies()}
                    for c in est.get("cola", []):
                        if str(c.get("speciesId")) in ids_validos:
                            try:
                                self.insertar_correccion(c)
                            except sqlite3.IntegrityError:
                                pass
            except (OSError, ValueError):
                pass


def _obtener_token():
    """Lee el token desde variable de entorno TREFLE_TOKEN o desde config_trefle.json."""
    env_token = os.environ.get("TREFLE_TOKEN", "").strip()
    if env_token:
        return env_token
    cfg = os.path.join(AQUI, "config_trefle.json")
    if os.path.exists(cfg):
        try:
            with open(cfg, encoding="utf-8") as fh:
                return str(json.load(fh).get("token") or "").strip()
        except (OSError, ValueError):
            return ""
    return ""


def _normalizar_trefle(item, idx):
    """Adapta un registro de Trefle a la estructura que consumen los filtros, SQLite y gráficos."""
    common = item.get("common_name") or item.get("scientific_name") or "Sin nombre común"
    family = item.get("family") or "Desconocida"
    rank = (item.get("rank") or "species").capitalize()
    img_url = item.get("image_url")
    has_img = bool(img_url)

    campos_detectados = [
        bool(item.get("scientific_name")),
        bool(item.get("common_name")),
        bool(item.get("family")),
        bool(item.get("genus")),
        bool(item.get("author")),
        bool(item.get("bibliography")),
        bool(item.get("year")),
        has_img,
    ]
    completos = min(TOTAL_CAMPOS, max(20, sum(campos_detectados) * 5 + 10))
    pendientes = TOTAL_CAMPOS - completos
    faltantes = [
        campo for ok, campo in zip(
            campos_detectados,
            ["Nombre científico", "Nombre común", "Familia", "Género",
             "Autor taxonómico", "Bibliografía", "Año de publicación", "Fotografía"]
        ) if not ok
    ]
    if not faltantes:
        faltantes = ["Hábitat detallado", "Fenología de floración", "Usos etnobotánicos"]

    return {
        "id": f"trefle_{item.get('id', idx)}",
        "scientific": item.get("scientific_name") or "Taxon sin nombre",
        "commonEn": common,
        "commonEs": common,
        "family": family,
        "rank": rank if rank in dict(RANGOS) else "Species",
        "countries": [],
        "hasImage": has_img,
        "edible": False,
        "vegetable": False,
        "completeness": round(completos / TOTAL_CAMPOS * 100),
        "completeFields": completos,
        "pendingFields": pendientes,
        "missingList": faltantes,
        "recentOrder": idx,
        "bioregion": "Global",
        "bloomMonths": [5, 6, 7],
        "prepMonths": [4, 8],
        "domains": {
            "taxonomy": 8.0,
            "morphology": 6.0 if has_img else 4.0,
            "distribution": 5.0,
            "ecology": 5.0,
            "usesMedia": 6.0 if has_img else 3.0,
        },
    }


def obtener_trefle(token, page=1, per_page=30):
    """Consulta una página del endpoint /api/v1/species de Trefle."""
    params = urllib.parse.urlencode({"token": token, "page": page, "per_page": per_page})
    url = f"{TREFLE_URL}?{params}"
    with urllib.request.urlopen(url, timeout=12) as resp:
        payload = json.loads(resp.read().decode("utf-8"))
    data = payload.get("data", [])
    return data if isinstance(data, list) else []


def cargar_datos(db=None, pages=1, per_page=30, forzar_api=False, delay_seg=None):
    """Sincroniza Trefle -> SQLite si hay token y devuelve los registros almacenados en SQLite."""
    if delay_seg is None:
        delay_seg = intervalo_entre_peticiones()
    db = db or BaseDatosHerbario()
    db.migrar_json_si_vacia()

    token = _obtener_token()
    if not token:
        if forzar_api:
            return db.obtener_especies(), "Sin token TREFLE_TOKEN/config_trefle.json · leyendo SQLite"
        return db.obtener_especies(), "SQLite local (sin token API)"

    pages = max(1, int(pages))
    especies = []
    paginas_ok = 0

    try:
        for page in range(1, pages + 1):
            lote = obtener_trefle(token, page=page, per_page=per_page)
            if not lote:
                break
            for idx, item in enumerate(lote, start=len(especies)):
                especies.append(_normalizar_trefle(item, idx))
            paginas_ok += 1
            if page < pages and delay_seg > 0:
                time.sleep(delay_seg)
    except (urllib.error.URLError, TimeoutError, ValueError, OSError) as exc:
        print(f"[HerbarioData] Error en sincronización Trefle ({exc}).")
        if especies:
            db.guardar_especies(especies, fuente="trefle_api")
            return (
                db.obtener_especies(),
                f"Parcial ({paginas_ok}/{pages} págs, {len(especies)} reg.) · error tras pausa/red → SQLite",
            )
        return db.obtener_especies(), "Modo offline · leyendo SQLite local"

    if especies:
        db.guardar_especies(especies, fuente="trefle_api")
        return (
            db.obtener_especies(),
            f"Sincronizado con Trefle ({paginas_ok} pág{'s' if paginas_ok != 1 else ''}, {len(especies)} reg.) → SQLite",
        )
    return db.obtener_especies(), "Trefle sin resultados · leyendo SQLite"


def aplicar_correcciones(sp, cola):
    """Devuelve una copia de la especie con las correcciones 'approved' ya contadas."""
    mias = [c for c in cola if c["speciesId"] == sp["id"]]
    hechos = {c["field"] for c in mias if c["status"] == "approved"}
    cf = min(TOTAL_CAMPOS, sp["completeFields"] + len(hechos))
    n = dict(sp)
    n.update(completeFields=cf, pendingFields=TOTAL_CAMPOS - cf,
             completeness=round(cf / TOTAL_CAMPOS * 100),
             missingList=[m for m in sp["missingList"] if m not in hechos],
             pendientes=sum(1 for c in mias if c["status"] == "pending"))
    return n


def filtrar(datos, f):
    """Consulta multicriterio: aplica TODOS los filtros activos a la vez y ordena."""
    q = f["search"].strip().lower()
    out = []
    for sp in datos:
        texto = " ".join([sp["scientific"], sp["commonEn"], sp["commonEs"], sp["family"]]).lower()
        if q and q not in texto:
            continue
        if f["family"] != "Todas" and sp["family"] != f["family"]:
            continue
        if f["rank"] != "Todos" and sp["rank"] != f["rank"]:
            continue
        if f["country"] != "Todos" and f["country"] not in sp["countries"]:
            continue
        if f["images"] and not sp["hasImage"]:
            continue
        if f["edible"] and not sp["edible"]:
            continue
        if f["veg"] and not sp["vegetable"]:
            continue
        if f["high"] and sp["completeness"] < 60:
            continue
        out.append(sp)
    claves = {"complete": lambda s: (-s["completeness"], s["scientific"]),
              "alpha": lambda s: s["scientific"],
              "countries": lambda s: (-len(s["countries"]), s["scientific"]),
              "recent": lambda s: s["recentOrder"]}
    out.sort(key=claves.get(f["sort"], claves["complete"]))
    return out


def restricciones_activas(f):
    return sum(1 for k, v in f.items() if k != "sort" and v != FILTROS_BASE[k])


ORDEN_ATRIBUTO = ["Hortaliza comestible", "Comestible (no hortaliza)", "Uso silvestre / forrajero"]


def dim_valor(sp, dim):
    """Valor de una especie en una dimensión del pivote."""
    if dim == "family":
        return sp["family"]
    if dim == "bioregion":
        return sp["bioregion"]
    if dim == "completenessBand":
        return f"{sp['completeness']}% ({sp['completeFields']}/{TOTAL_CAMPOS})"
    if dim == "imageStatus":
        return "Con imagen" if sp["hasImage"] else "Sin imagen"
    if dim == "attributeGroup":
        if sp["vegetable"]:
            return ORDEN_ATRIBUTO[0]
        return ORDEN_ATRIBUTO[1] if sp["edible"] else ORDEN_ATRIBUTO[2]
    return "Otro"


def _celda(items, metrica):
    if not items:
        return None
    if metrica == "count":
        return len(items)
    if metrica == "avgComplete":
        return round(sum(s["completeness"] for s in items) / len(items), 1)
    return round(sum(len(s["countries"]) for s in items) / len(items), 1)


def pivote(lista, fila, col, metrica):
    """Tabla pivote dinámica: devuelve (filas, columnas, matriz, tot_filas, tot_cols, total)."""
    def orden(vals, dim):
        if dim == "attributeGroup":
            return [v for v in ORDEN_ATRIBUTO if v in vals]
        return sorted(vals, reverse=(dim == "completenessBand"))
    filas = orden({dim_valor(s, fila) for s in lista}, fila)
    cols = orden({dim_valor(s, col) for s in lista}, col)
    sel = lambda r=None, c=None: [s for s in lista if (r is None or dim_valor(s, fila) == r)
                                  and (c is None or dim_valor(s, col) == c)]
    matriz = [[_celda(sel(r, c), metrica) for c in cols] for r in filas]
    return (filas, cols, matriz, [_celda(sel(r), metrica) for r in filas],
            [_celda(sel(c=c), metrica) for c in cols], _celda(sel(), metrica))


def exportar_csv(ruta, lista):
    with open(ruta, "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.writer(fh)
        w.writerow(["Nombre científico", "Nombre común (ES)", "Common name (EN)", "Familia", "Rango",
                    "Completitud %", "Campos completos", "Campos pendientes", "Nº países",
                    "Comestible", "Hortaliza", "Con imagen", "Biogeografía", "Países"])
        for s in lista:
            w.writerow([s["scientific"], s["commonEs"], s["commonEn"], s["family"], s["rank"],
                        s["completeness"], s["completeFields"], s["pendingFields"], len(s["countries"]),
                        "Sí" if s["edible"] else "No", "Sí" if s["vegetable"] else "No",
                        "Sí" if s["hasImage"] else "No", s["bioregion"], "; ".join(s["countries"])])


def graficar_familias(df, top_n=15):
    if df is None or getattr(df, "empty", len(df) == 0):
        fig, ax = plt.subplots(figsize=(9, 5), facecolor=CREMA)
        ax.set_facecolor(PAPEL)
        ax.text(0.5, 0.5, "Sin especies cargadas para graficar", ha="center", va="center",
                fontsize=12, color=MUTED)
        ax.set_axis_off()
        plt.tight_layout()
        return fig

    serie_fam = df["family"] if "family" in df.columns else pd.Series(["Sin familia"] * len(df))
    conteo = serie_fam.fillna("Sin familia").astype(str).str.strip().replace("", "Sin familia").value_counts()

    if len(conteo) > top_n:
        principales = conteo.iloc[:top_n]
        otros = pd.Series({"Otras familias": conteo.iloc[top_n:].sum()})
        datos_plot = pd.concat([principales, otros])
    else:
        datos_plot = conteo

    fig, ax = plt.subplots(figsize=(9, 5), facecolor=PAPEL)
    ax.set_facecolor(PAPEL)
    datos_plot.sort_values().plot(kind="barh", ax=ax, color="#2e7d32", edgecolor=BOSQUE, linewidth=0.5)
    ax.set_title(f"Distribución por familia ({len(df)} especies cargadas)", fontsize=12, fontweight="bold", color=BOSQUE)
    ax.set_xlabel("Cantidad de especies", fontsize=10, color=INK)
    ax.set_ylabel("Familia botánica", fontsize=10, color=INK)
    ax.tick_params(colors=INK)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_color(DUSTY)
    ax.spines["bottom"].set_color(DUSTY)
    plt.tight_layout()
    return fig


def especies_a_dataframe(lista_especies):
    """Convierte la lista de especies filtradas o cargadas en un DataFrame de pandas."""
    if not lista_especies:
        return pd.DataFrame(columns=["id", "scientific", "family", "rank", "completeness", "countries_count"])
    df = pd.DataFrame(lista_especies)
    if "family" not in df.columns:
        df["family"] = "Sin familia"
    else:
        df["family"] = df["family"].fillna("Sin familia").replace("", "Sin familia")
    return df


def conteo_por_pais(lista):
    d = {}
    for s in lista:
        for p in s["countries"]:
            d.setdefault(p, []).append(s)
    return d


# ═══════════════════════════════════════════════════════════════════════
# 3. UTILIDADES DE ANIMACIÓN
# ═══════════════════════════════════════════════════════════════════════
def _rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def lerp(a, b, t):
    """Mezcla dos colores hex (t=0 → a, t=1 → b)."""
    return "#%02x%02x%02x" % tuple(int(x + (y - x) * t) for x, y in zip(_rgb(a), _rgb(b)))


def ease(t):
    return 1 - (1 - t) ** 3


def tween(w, ms, fn, end=None, key=None):
    """Anima de 0→1 durante `ms` llamando fn(progreso_suavizado). `key` cancela la anterior."""
    store = w.__dict__.setdefault("_tweens", {})
    token = object()
    if key:
        store[key] = token
    t0 = time.time()

    def paso():
        try:
            if not w.winfo_exists() or (key and store.get(key) is not token):
                return
            t = min(1.0, (time.time() - t0) * 1000 / ms)
            fn(ease(t))
            if t < 1:
                w.after(16, paso)
            elif end:
                end()
        except tk.TclError:
            pass
    paso()


# ═══════════════════════════════════════════════════════════════════════
# 4. MOTOR VISUAL (Pillow): acuarela, cristal esmerilado, sombras y lente neón
# ═══════════════════════════════════════════════════════════════════════
def elegir_fuentes():
    """Usa Segoe UI / Georgia si existen; si no, la mejor alternativa instalada."""
    global FUENTE, TITULO
    disponibles = set(tkfont.families())
    for f in ("Segoe UI", "SF Pro Text", "Helvetica Neue", "Inter", "Ubuntu", "DejaVu Sans"):
        if f in disponibles:
            FUENTE = f
            break
    for f in ("Georgia", "Palatino Linotype", "Palatino", "Times New Roman", "DejaVu Serif"):
        if f in disponibles:
            TITULO = f
            break


def _hexc(c):
    return "#%02x%02x%02x" % tuple(c[:3])


def _mezcla(a, b, t):
    return tuple(int(x + (y - x) * t) for x, y in zip(a, b))


if PIL_OK:
    _RS = getattr(Image, "Resampling", Image)
    _TR = getattr(Image, "Transpose", Image)

PAL_EUCALIPTO = [((29, 74, 53), 2), ((43, 122, 91), 3), ((26, 102, 84), 2), ((81, 157, 122), 3),
                 ((46, 150, 140), 3), ((95, 178, 160), 3), ((130, 195, 170), 2),
                 ((172, 210, 190), 2), ((126, 168, 70), 1)]
PAL_GOTA = [((70, 160, 175), 3), ((96, 190, 190), 3), ((60, 160, 112), 3), ((124, 196, 150), 2),
            ((140, 200, 170), 2), ((46, 130, 120), 1)]


def _elegir(rng, tabla):
    total = sum(p for _, p in tabla)
    r = rng.uniform(0, total)
    for c, p in tabla:
        r -= p
        if r <= 0:
            return c
    return tabla[-1][0]


def _mascara_hoja(largo, ancho, forma, rng):
    ss, m = 3, 3
    w, h = int(largo) + 2 * m, int(ancho) + 2 * m
    asim = rng.uniform(-0.12, 0.12)
    sup, inf, n = [], [], 28
    for i in range(n + 1):
        t = i / n
        if forma == "redonda":
            f = math.sqrt(max(0.0, 1 - (2 * t - 1) ** 2)) ** 0.92
        elif forma == "gota":
            f = math.sin(math.pi * t ** 0.62) ** 0.9
        else:
            f = math.sin(math.pi * t ** 0.85) ** 1.15
        hw = ancho / 2 * f
        x, cy = (m + t * largo) * ss, h / 2
        sup.append((x, (cy - hw * (1 + asim)) * ss))
        inf.append((x, (cy + hw * (1 - asim)) * ss))
    mk = Image.new("L", (w * ss, h * ss), 0)
    ImageDraw.Draw(mk).polygon(sup + inf[::-1], fill=255)
    return mk.resize((w, h), _RS.LANCZOS)


def _hoja(largo, ancho, forma, color, rng):
    mk = _mascara_hoja(max(8, largo), max(6, ancho), forma, rng)
    w, h = mk.size
    ruido = Image.effect_noise((w, h), 70).filter(ImageFilter.GaussianBlur(max(2.0, min(w, h) / 5)))
    ruido = ImageOps.autocontrast(ruido).point(lambda v: int(v * 0.85))
    claro = _mezcla(color, (255, 255, 255), rng.uniform(0.38, 0.62))
    base = Image.composite(Image.new("RGB", (w, h), claro), Image.new("RGB", (w, h), color), ruido)
    borde = ImageChops.subtract(mk, mk.filter(ImageFilter.MinFilter(5)).filter(ImageFilter.GaussianBlur(1.0)))
    oscuro = _mezcla(color, (8, 44, 34), 0.50)
    base = Image.composite(Image.new("RGB", (w, h), oscuro), base, borde.point(lambda v: int(v * 0.95)))
    if forma != "redonda":
        ImageDraw.Draw(base).line([(3, h / 2), (w * 0.88, h / 2)], fill=_mezcla(color, (255, 255, 255), 0.55), width=1)
    k = rng.uniform(0.74, 0.94)
    return base, mk.point(lambda v: int(v * k))


def _pegar(fondo, hoja, cx, cy, grados):
    rgb_, alfa = hoja
    r = rgb_.rotate(grados, expand=True, resample=_RS.BICUBIC)
    a = alfa.rotate(grados, expand=True, resample=_RS.BICUBIC)
    fondo.paste(r, (int(cx - r.width / 2), int(cy - r.height / 2)), a)


def _bezier(p0, p1, p2, t):
    u = 1 - t
    return (u * u * p0[0] + 2 * u * t * p1[0] + t * t * p2[0],
            u * u * p0[1] + 2 * u * t * p1[1] + t * t * p2[1])


def _tangente(p0, p1, p2, t):
    return (2 * (1 - t) * (p1[0] - p0[0]) + 2 * t * (p2[0] - p1[0]),
            2 * (1 - t) * (p1[1] - p0[1]) + 2 * t * (p2[1] - p1[1]))


def _rama(fondo, rng, p0, p1, p2, n, forma, largo, ancho_rel, paleta, par=False, tallo=True):
    if tallo:
        pts = [_bezier(p0, p1, p2, i / 40) for i in range(41)]
        ImageDraw.Draw(fondo).line(pts, fill=(36, 70, 58), width=max(2, int(largo / 38)), joint="curve")
    for i in range(n + 1):
        t = 0.06 + 0.94 * i / max(1, n)
        x, y = _bezier(p0, p1, p2, t)
        tx, ty = _tangente(p0, p1, p2, t)
        ang0 = math.atan2(ty, tx)
        lados = (0,) if i == n else ((1, -1) if par else (1 if i % 2 == 0 else -1,))
        for sgn in lados:
            ang = ang0 + sgn * math.radians(rng.uniform(38, 78))
            L = largo * (1.0 - 0.42 * t) * rng.uniform(0.85, 1.12)
            hoja = _hoja(L, L * ancho_rel * rng.uniform(0.9, 1.1), forma, _elegir(rng, paleta), rng)
            _pegar(fondo, hoja, x + math.cos(ang) * L / 2, y + math.sin(ang) * L / 2, -math.degrees(ang))


def _fondos_usuario(bw, bh):
    try:
        archivos = sorted(f for f in os.listdir(os.path.join(AQUI, "fondos"))
                          if f.lower().endswith((".png", ".jpg", ".jpeg", ".webp")))
    except OSError:
        return None
    fondo, usadas = Image.new("RGB", (bw, bh), _rgb(CREMA)), 0
    for nombre in archivos[:4]:
        try:
            im = Image.open(os.path.join(AQUI, "fondos", nombre)).convert("RGB")
        except Exception:
            continue
        im = ImageOps.fit(im, (bw, bh), method=_RS.BICUBIC).point(lambda v: 255 if v >= 242 else int(v * 255 / 242))
        fondo = ImageChops.multiply(fondo, im)
        usadas += 1
    return fondo if usadas else None


def fondo_acuarela(bw, bh, semilla=7):
    rng = random.Random(semilla)
    fondo = _fondos_usuario(bw, bh)
    if fondo is None:
        fondo = Image.new("RGB", (bw, bh), _rgb(CREMA))
        P = lambda fx, fy: (fx * bw, fy * bh)
        u = bw / 1920.0
        euc, gota = PAL_EUCALIPTO, PAL_GOTA
        ramas = [
            (P(.40, -.03), P(.62, .13), P(.90, .07), 10, "redonda", 142 * u, .92, euc, True),
            (P(.80, .05), P(.95, .24), P(.995, .50), 9, "redonda", 128 * u, .92, euc, True),
            (P(.60, .15), P(.71, .29), P(.80, .45), 6, "lanza", 170 * u, .28, euc, False),
            (P(.70, .02), P(.78, .12), P(.86, .22), 4, "lanza", 130 * u, .30, euc, False),
            (P(-.02, 1.03), P(.03, .76), P(.11, .44), 10, "lanza", 190 * u, .26, euc, True),
            (P(-.01, .99), P(.14, .88), P(.36, 1.05), 8, "redonda", 126 * u, .92, euc, True),
            (P(.00, .80), P(.07, .70), P(.16, .66), 4, "redonda", 100 * u, .92, euc, True),
            (P(-.01, .03), P(.14, -.03), P(.36, .04), 9, "gota", 150 * u, .60, gota, True),
            (P(.00, .00), P(.045, .22), P(.02, .52), 8, "gota", 146 * u, .60, gota, True),
            (P(1.01, .97), P(.90, .84), P(.80, 1.04), 8, "gota", 146 * u, .60, gota, True),
            (P(1.02, 1.00), P(.965, .76), P(1.00, .50), 8, "gota", 140 * u, .60, gota, True),
        ]
        for r in ramas:
            _rama(fondo, rng, *r)
        for _ in range(12):
            borde = rng.choice([(rng.uniform(.0, .22), rng.uniform(.0, 1.0)), (rng.uniform(.78, 1.0), rng.uniform(.0, 1.0))])
            pal = rng.choice([euc, gota])
            h = _hoja(rng.uniform(70, 120) * u, rng.uniform(40, 70) * u, rng.choice(["redonda", "gota", "lanza"]),
                      _elegir(rng, pal), rng)
            h = (h[0], h[1].point(lambda v: int(v * 0.55)))
            _pegar(fondo, h, borde[0] * bw, borde[1] * bh, rng.uniform(0, 360))
    fondo = fondo.filter(ImageFilter.GaussianBlur(0.7))
    centro = ImageOps.invert(Image.radial_gradient("L").resize((bw, bh), _RS.BILINEAR)).point(lambda v: int(v * 0.30))
    fondo.paste((248, 242, 230), (0, 0, bw, bh), centro)
    grano = Image.effect_noise((bw, bh), 34).convert("RGB")
    return Image.blend(fondo, ImageChops.soft_light(fondo, grano), 0.45)


def recorte(img, x, y, w, h, relleno=(238, 229, 212)):
    out = Image.new("RGB", (max(1, w), max(1, h)), relleno)
    x0, y0, x1, y1 = max(0, x), max(0, y), min(img.width, x + w), min(img.height, y + h)
    if x1 > x0 and y1 > y0:
        out.paste(img.crop((x0, y0, x1, y1)), (x0 - x, y0 - y))
    return out


_ESQ, _MASC = {}, {}


def _esquina(r):
    if r not in _ESQ:
        ss = 4
        q = Image.new("L", (r * ss, r * ss), 0)
        ImageDraw.Draw(q).pieslice((0, 0, 2 * r * ss - 1, 2 * r * ss - 1), 180, 270, fill=255)
        _ESQ[r] = q.resize((r, r), _RS.LANCZOS)
    return _ESQ[r]


def mascara_redonda(w, h, r):
    r = max(1, min(int(r), w // 2, h // 2))
    k = (w, h, r)
    if k not in _MASC:
        if len(_MASC) > 80:
            _MASC.clear()
        mk, e = Image.new("L", (w, h), 255), _esquina(r)
        mk.paste(e, (0, 0))
        mk.paste(e.transpose(_TR.FLIP_LEFT_RIGHT), (w - r, 0))
        mk.paste(e.transpose(_TR.FLIP_TOP_BOTTOM), (0, h - r))
        mk.paste(e.transpose(_TR.ROTATE_180), (w - r, h - r))
        _MASC[k] = mk
    return _MASC[k]


def _brillo(w, h, a):
    g = Image.linear_gradient("L").resize((w, h), _RS.BILINEAR)
    return g.point(lambda v: max(0, int(a * (1 - v / 150.0))))


def _grad_v(w, h, a, b):
    g = Image.linear_gradient("L").resize((w, h), _RS.BILINEAR)
    return g.point(lambda v: int(a + (b - a) * v / 255.0))


def pintar_sombra(img, x, y, w, h, radio, dy=7, alfa=38):
    k, blur = 4, 15
    pad = blur * 2
    sw, sh = (w + 2 * pad) // k + 1, (h + 2 * pad) // k + 1
    capa = Image.new("L", (sw, sh), 0)
    a0 = pad // k
    ImageDraw.Draw(capa).rounded_rectangle((a0, a0, a0 + w // k, a0 + h // k), radius=max(1, radio // k), fill=alfa)
    capa = capa.filter(ImageFilter.GaussianBlur(blur / k)).resize((sw * k, sh * k), _RS.BICUBIC)
    img.paste((22, 52, 38), (x - pad, y - pad + dy, x - pad + sw * k, y - pad + dy + sh * k), capa)


def fabricar_cristal(w, h, ox, oy, radio, oscuro, padre, neon=False):
    m = MOTOR
    cristal = recorte(m.oscuro if oscuro else m.claro, ox, oy, w, h, (236, 230, 216))
    if not oscuro:
        cristal.paste((255, 255, 255), (0, 0, w, h), _brillo(w, h, 62))
    mask = mascara_redonda(w, h, radio)
    e1 = mask.filter(ImageFilter.MinFilter(3))
    e2 = e1.filter(ImageFilter.MinFilter(3))
    exterior = ImageChops.subtract(mask, e1)
    interior = ImageChops.subtract(e1, e2)
    if oscuro:
        c_ext, a_ext = (NEON_RGB if neon else (150, 220, 190)), (0.50 if neon else 0.30)
        cristal.paste(c_ext, (0, 0, w, h), exterior.point(lambda v: int(v * a_ext)))
        cristal.paste((255, 255, 255), (0, 0, w, h),
                      ImageChops.multiply(interior, _grad_v(w, h, 255, 90)).point(lambda v: int(v * 0.05)))
    else:
        cristal.paste((96, 128, 108), (0, 0, w, h),
                      ImageChops.multiply(exterior, _grad_v(w, h, 90, 255)).point(lambda v: int(v * 0.30)))
        cristal.paste((255, 255, 255), (0, 0, w, h),
                      ImageChops.multiply(interior, _grad_v(w, h, 255, 130)).point(lambda v: int(v * 0.95)))
    pimg, px, py = padre
    out = recorte(pimg, px, py, w, h)
    out.paste(cristal, (0, 0), mask)
    return out


def pastilla_img(w, h, radio, relleno, borde, fondo):
    mask = mascara_redonda(w, h, radio)
    out = fondo.copy()
    out.paste(_rgb(borde), (0, 0, w, h), mask)
    interior = Image.new("L", (w, h), 0)
    interior.paste(mascara_redonda(w - 2, h - 2, max(1, radio - 1)), (1, 1))
    out.paste(_rgb(relleno), (0, 0, w, h), interior)
    return out


_LENTES = {}


def fabricar_lente(w, h, m=16):
    k = (w, h, m)
    if k in _LENTES:
        return _LENTES[k]
    ss = 3
    W, H = w + 2 * m, h + 2 * m
    gl = Image.new("L", (W, H), 0)
    ImageDraw.Draw(gl).rounded_rectangle((m, m, m + w, m + h), radius=h // 2, fill=200)
    out = Image.new("RGBA", (W, H), NEON_RGB + (0,))
    out.putalpha(gl.filter(ImageFilter.GaussianBlur(7)).point(lambda v: int(v * 0.62)))
    mk = Image.new("L", (w * ss, h * ss), 0)
    ImageDraw.Draw(mk).rounded_rectangle((0, 0, w * ss - 1, h * ss - 1), radius=h * ss // 2, fill=255)
    mk = mk.resize((w, h), _RS.LANCZOS)
    inner = Image.new("L", (w * ss, h * ss), 0)
    ImageDraw.Draw(inner).rounded_rectangle((2 * ss, 2 * ss, w * ss - 1 - 2 * ss, h * ss - 1 - 2 * ss),
                                            radius=h * ss // 2 - 2 * ss, fill=255)
    inner = inner.resize((w, h), _RS.LANCZOS)
    grad = Image.linear_gradient("L").resize((w, h), _RS.BILINEAR)
    body = Image.composite(Image.new("RGB", (w, h), (7, 38, 28)), Image.new("RGB", (w, h), (24, 92, 68)), grad)
    tile = body.convert("RGBA")
    tile.putalpha(mk.point(lambda v: int(v * 0.94)))
    tile.paste(NEON_RGB + (255,), (0, 0, w, h), ImageChops.subtract(mk, inner))
    esp = Image.new("L", (w * ss, h * ss), 0)
    ImageDraw.Draw(esp).ellipse((w * ss * 0.07, -h * ss * 0.62, w * ss * 0.93, h * ss * 0.50), fill=255)
    esp = ImageChops.multiply(esp.resize((w, h), _RS.LANCZOS).filter(ImageFilter.GaussianBlur(1.2)), inner)
    tile.paste((255, 255, 255, 255), (0, 0, w, h), esp.point(lambda v: int(v * 0.08)))
    out.alpha_composite(tile, (m, m))
    _LENTES[k] = out
    return out


def logo_pil(t, brillo=True):
    ss = 4
    pad = int(t * 0.22) if brillo else 0
    S, T = t * ss, t + 2 * pad
    disco = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(disco)
    d.ellipse((S * .03, S * .03, S * .97, S * .97), fill=_rgb(BOSQUE) + (255,))
    d.ellipse((S * .03, S * .03, S * .97, S * .97), outline=NEON_RGB + (255,), width=max(2, int(S * .035)))
    rng = random.Random(3)
    mk = _mascara_hoja(S * .50, S * .24, "lanza", rng).rotate(38, expand=True, resample=_RS.BICUBIC)
    hoja = Image.new("RGBA", mk.size, _rgb(CREMA) + (255,))
    hoja.putalpha(mk)
    disco.alpha_composite(hoja, (int(S * .5 - mk.width / 2), int(S * .5 - mk.height / 2)))
    d.line((S * .36, S * .66, S * .62, S * .36), fill=_rgb(BOSQUE) + (255,), width=max(2, int(S * .018)))
    disco = disco.resize((t, t), _RS.LANCZOS)
    out = Image.new("RGBA", (T, T), (0, 0, 0, 0))
    if brillo:
        gl = Image.new("L", (T, T), 0)
        ImageDraw.Draw(gl).ellipse((pad, pad, pad + t, pad + t), fill=170)
        halo = Image.new("RGBA", (T, T), NEON_RGB + (0,))
        halo.putalpha(gl.filter(ImageFilter.GaussianBlur(pad * 0.45)).point(lambda v: int(v * 0.55)))
        out.alpha_composite(halo)
    out.alpha_composite(disco, (pad, pad))
    return out


class Motor:
    def __init__(s):
        s.ok = PIL_OK
        s.rx = s.ry = 0
        s.tam = (0, 0)
        s.maestro = s.base = s.claro = s.oscuro = None

    def iniciar(s, root, w, h):
        if not s.ok:
            return
        try:
            bw = min(max(root.winfo_screenwidth(), 1600), 2560)
            bh = min(max(root.winfo_screenheight(), 1000), 1600)
            s.maestro = fondo_acuarela(bw, bh)
            s.preparar(w, h)
        except Exception:
            traceback.print_exc()
            print("[HerbarioData] Efectos visuales desactivados; se usa el modo plano.")
            s.ok = False

    def preparar(s, w, h):
        w, h = max(int(w), 300), max(int(h), 300)
        base = ImageOps.fit(s.maestro, (w, h), method=_RS.BICUBIC, centering=(0.5, 0.5))
        peq = base.resize((max(1, w // 2), max(1, h // 2)), _RS.BILINEAR).filter(ImageFilter.GaussianBlur(15))
        borroso = peq.resize((w, h), _RS.BICUBIC)
        grano = Image.effect_noise((w, h), 26).convert("RGB")
        claro = Image.blend(borroso, Image.new("RGB", (w, h), (252, 249, 241)), 0.56)
        s.claro = Image.blend(claro, grano, 0.03)
        s.oscuro = Image.blend(borroso, Image.new("RGB", (w, h), (7, 32, 22)), 0.88)
        s.base, s.tam = base, (w, h)


MOTOR = Motor()


# ═══════════════════════════════════════════════════════════════════════
# 5. PANTALLA DE CARGA
# ═══════════════════════════════════════════════════════════════════════
class Pantalla(tk.Canvas):
    CW, CH = 540, 330

    def __init__(s, root):
        super().__init__(root, bg=CREMA, highlightthickness=0, bd=0)
        s.root = root
        s.place(x=0, y=0, relwidth=1, relheight=1)
        s.update_idletasks()
        s.W, s.H = max(root.winfo_width(), 900), max(root.winfo_height(), 600)
        s.prog, s.meta, s.msg = 0.0, 0.0, "Iniciando…"
        s.hojas, s._fotos = [], []
        s.t0 = time.time()
        s.x0, s.y0 = (s.W - s.CW) // 2, (s.H - s.CH) // 2 - 12
        s._montar()
        s._bucle()

    def _montar(s):
        W, cx, x0, y0, cw, ch = s.W, s.W // 2, s.x0, s.y0, s.CW, s.CH
        if MOTOR.ok:
            try:
                if MOTOR.tam != (W, s.H):
                    MOTOR.preparar(W, s.H)
                fondo = MOTOR.base.copy()
                pintar_sombra(fondo, x0, y0, cw, ch, 28, dy=14, alfa=48)
                tarjeta = fabricar_cristal(cw, ch, x0, y0, 28, False, (fondo, x0, y0))
                s._f_fondo = ImageTk.PhotoImage(fondo)
                s.create_image(0, 0, image=s._f_fondo, anchor="nw")
                s._hojas_flotantes()
                s._f_card = ImageTk.PhotoImage(tarjeta)
                s.create_image(x0, y0, image=s._f_card, anchor="nw")
                s._f_logo = ImageTk.PhotoImage(logo_pil(84))
                s.create_image(cx, y0 + 72, image=s._f_logo)
            except Exception:
                traceback.print_exc()
        s.create_text(cx, y0 + 152, text="HerbarioData", font=(TITULO, 30, "bold"), fill=BOSQUE)
        s.create_text(cx, y0 + 188, text="EXPLORADOR DE BIODIVERSIDAD VEGETAL", font=(FUENTE, 9, "bold"), fill=MUTED)
        s.t_msg = s.create_text(x0 + 56, y0 + ch - 50, anchor="w", text="", font=(FUENTE, 10), fill=MUTED)
        s.t_pct = s.create_text(x0 + cw - 56, y0 + ch - 50, anchor="e", text="0%", font=(FUENTE, 10, "bold"), fill=BOSQUE)

    def _hojas_flotantes(s):
        rng = random.Random(11)
        paleta = PAL_EUCALIPTO + PAL_GOTA
        for _ in range(9):
            forma = rng.choice(["redonda", "gota", "lanza"])
            largo = rng.uniform(46, 86)
            rgb_, alfa = _hoja(largo, largo * (0.30 if forma == "lanza" else 0.62), forma, _elegir(rng, paleta), rng)
            variantes = []
            for k in range(24):
                rgba = rgb_.rotate(k * 15, expand=True, resample=_RS.BICUBIC).convert("RGBA")
                rgba.putalpha(alfa.rotate(k * 15, expand=True, resample=_RS.BICUBIC))
                variantes.append(ImageTk.PhotoImage(rgba))
            s._fotos.append(variantes)
            s.hojas.append({"item": s.create_image(-200, -200, image=variantes[0]), "v": variantes,
                            "x": rng.uniform(0, s.W), "y": rng.uniform(-s.H * 0.2, s.H), "vy": rng.uniform(0.5, 1.3),
                            "amp": rng.uniform(18, 46), "fase": rng.uniform(0, 6.28), "rot": rng.uniform(0.6, 1.6),
                            "k0": rng.randrange(24)})

    def fijar(s, meta, msg=None):
        s.meta = max(s.meta, min(1.0, meta))
        if msg is not None:
            s.msg = msg

    def _bucle(s):
        if not s.winfo_exists():
            return
        try:
            t = time.time() - s.t0
            s.prog += (s.meta - s.prog) * 0.10
            if abs(s.meta - s.prog) < 0.0008:
                s.prog = s.meta
            for h in s.hojas:
                h["y"] += h["vy"]
                if h["y"] > s.H + 70:
                    h["y"], h["x"] = -70, random.uniform(0, s.W)
                s.coords(h["item"], h["x"] + math.sin(t * 0.9 + h["fase"]) * h["amp"], h["y"])
                s.itemconfig(h["item"], image=h["v"][int(t * 20 * h["rot"] + h["k0"]) % 24])
            s._dinamico(t)
            s.root.after(33, s._bucle)
        except tk.TclError:
            pass

    def _dinamico(s, t):
        cx, x0, y0, cw, ch = s.W // 2, s.x0, s.y0, s.CW, s.CH
        s.delete("din")
        if MOTOR.ok:
            f = (math.sin(t * 2.2) + 1) / 2
            r = 50 + 12 * f
            s.create_oval(cx - r, y0 + 72 - r, cx + r, y0 + 72 + r, outline=lerp("#2EE6A8", "#F4EFE3", f),
                          width=2, tags="din")
        bx0, bx1, by = x0 + 56, x0 + cw - 56, y0 + ch - 88
        s.create_line(bx0, by, bx1, by, width=8, capstyle="round", fill="#D6CCB5", tags="din")
        L = (bx1 - bx0) * s.prog
        if L > 3:
            n = 34
            for i in range(n):
                s.create_line(bx0 + L * i / n, by, bx0 + L * (i + 1) / n + 1, by, width=8,
                              fill=lerp(PINE, NEON, i / (n - 1)), tags="din")
            for r, k in ((13, .20), (9, .45), (5, .95)):
                s.create_oval(bx0 + L - r, by - r, bx0 + L + r, by + r, outline="", fill=lerp("#F4EFE3", NEON, k), tags="din")
        s.itemconfig(s.t_msg, text=s.msg)
        s.itemconfig(s.t_pct, text="%d%%" % round(s.prog * 100))

    def salir(s, fin):
        def f(p):
            s.place(x=0, y=-int(s.H * (p ** 1.7)), relwidth=1, relheight=1)

        def listo():
            s.destroy()
            fin()
        tween(s, 800, f, end=listo, key="salir")


# ═══════════════════════════════════════════════════════════════════════
# 6. CONTENEDORES DE CRISTAL Y WIDGETS ANIMADOS
# ═══════════════════════════════════════════════════════════════════════
def _padre_sup(w):
    p = w.master
    while p is not None:
        if getattr(p, "_rgb", None) is not None:
            return p
        p = p.master
    return None


def _plano_de(w):
    while w is not None:
        if isinstance(w, Fondo):
            return w.plano
        w = w.master
    return CREMA


class Fondo(tk.Frame):
    plano = CREMA
    sombra = False

    def __init__(s, parent, **kw):
        kw.setdefault("bg", s.plano)
        super().__init__(parent, **kw)
        s._rgb = s._foto = None
        s._lbl = tk.Label(s, bd=0, highlightthickness=0, bg=kw["bg"])
        s._lbl.place(x=0, y=0, relwidth=1, relheight=1, bordermode="outside")

    def _sombras(s, img):
        ox, oy = s.winfo_rootx(), s.winfo_rooty()
        for c in s.winfo_children():
            if getattr(c, "sombra", False) and c.winfo_ismapped():
                pintar_sombra(img, c.winfo_rootx() - ox, c.winfo_rooty() - oy,
                              c.winfo_width(), c.winfo_height(), getattr(c, "radio", 20))

    def _poner(s, img):
        s._rgb = img
        s._foto = ImageTk.PhotoImage(img)
        s._lbl.config(image=s._foto)

    def construir(s):
        if not MOTOR.ok:
            return
        w, h, p = s.winfo_width(), s.winfo_height(), _padre_sup(s)
        if w < 4 or h < 4 or p is None:
            return
        img = recorte(p._rgb, s.winfo_rootx() - p.winfo_rootx(), s.winfo_rooty() - p.winfo_rooty(), w, h)
        s._sombras(img)
        s._poner(img)


class Escenario(Fondo):
    def construir(s):
        if not MOTOR.ok or MOTOR.base is None:
            return
        img = MOTOR.base.copy()
        s._sombras(img)
        s._poner(img)


class Pagina(Fondo):
    def __init__(s, parent, app):
        super().__init__(parent, padx=16, pady=16)
        s.app = app
        s._sucia = False


class Vidrio(Fondo):
    plano = "#F6F1E4"
    sombra = True

    def __init__(s, parent, radio=20, oscuro=False, **kw):
        s.radio, s.oscuro = radio, oscuro
        super().__init__(parent, **kw)

    def construir(s):
        if not MOTOR.ok or MOTOR.claro is None:
            return
        w, h, p = s.winfo_width(), s.winfo_height(), _padre_sup(s)
        if w < 24 or h < 24 or p is None:
            return
        s._poner(fabricar_cristal(w, h, s.winfo_rootx() - MOTOR.rx, s.winfo_rooty() - MOTOR.ry, s.radio, s.oscuro,
                                  (p._rgb, s.winfo_rootx() - p.winfo_rootx(), s.winfo_rooty() - p.winfo_rooty())))


class Etq(tk.Label):
    def __init__(s, parent, **kw):
        s._modo_img = kw.pop("imagen", True) and "image" not in kw
        s._foto, s._pend = None, False
        kw.setdefault("bg", _plano_de(parent))
        kw.setdefault("bd", 0)
        kw.setdefault("padx", 0)
        kw.setdefault("pady", 0)
        super().__init__(parent, **kw)
        s.winfo_toplevel().after(90, s.construir)

    def configure(s, cnf=None, **kw):
        cambia = "text" in kw and str(kw["text"]) != str(s.cget("text")) and s._foto is not None
        r = tk.Label.configure(s, cnf, **kw)
        if cambia and not s._pend:
            s._pend = True
            s.winfo_toplevel().after(15, s._rehacer)
        return r

    config = configure

    def _rehacer(s):
        s._pend = False
        s.construir()

    def construir(s):
        try:
            if not (MOTOR.ok and s.winfo_exists()):
                return
            p = _padre_sup(s)
            if p is None:
                return
            x, y = s.winfo_rootx() - p.winfo_rootx(), s.winfo_rooty() - p.winfo_rooty()
            if s._modo_img:
                tk.Label.configure(s, image="")
                w, h = s.winfo_reqwidth(), s.winfo_reqheight()
                if w > 1 and h > 1:
                    s._foto = ImageTk.PhotoImage(recorte(p._rgb, x, y, w, h))
                    tk.Label.configure(s, image=s._foto, compound="center")
            cx, cy = x + s.winfo_width() // 2, y + s.winfo_height() // 2
            if 0 <= cx < p._rgb.width and 0 <= cy < p._rgb.height:
                tk.Label.configure(s, bg=_hexc(p._rgb.getpixel((cx, cy))))
        except tk.TclError:
            pass


def _rrect(x0, y0, x1, y1, r):
    return [x0 + r, y0, x0 + r, y0, x1 - r, y0, x1 - r, y0, x1, y0, x1, y0 + r, x1, y0 + r, x1, y1 - r, x1, y1 - r,
            x1, y1, x1 - r, y1, x1 - r, y1, x0 + r, y1, x0 + r, y1, x0, y1, x0, y1 - r, x0, y1 - r,
            x0, y0 + r, x0, y0 + r, x0, y0]


class Caja(Fondo):
    plano = PAPEL

    def __init__(s, parent, padx=12, pady=5, radio=14):
        s.radio, s.borde, s.entry = radio, DUSTY, None
        super().__init__(parent, padx=padx, pady=pady)
        if not MOTOR.ok:
            s.config(bg=PAPEL, highlightthickness=1, highlightbackground=DUSTY, highlightcolor=BOSQUE)

    def vigilar(s, w):
        def foco(on):
            s.borde = BOSQUE if on else DUSTY
            s.construir()
            if not MOTOR.ok:
                s.config(highlightbackground=s.borde)
        w.bind("<FocusIn>", lambda e: foco(True), add="+")
        w.bind("<FocusOut>", lambda e: foco(False), add="+")

    def focus_set(s):
        if s.entry is not None:
            s.entry.focus_set()
        else:
            tk.Frame.focus_set(s)

    def construir(s):
        if not MOTOR.ok:
            return
        w, h, p = s.winfo_width(), s.winfo_height(), _padre_sup(s)
        if w < 16 or h < 10 or p is None:
            return
        fondo = recorte(p._rgb, s.winfo_rootx() - p.winfo_rootx(), s.winfo_rooty() - p.winfo_rooty(), w, h)
        s._poner(pastilla_img(w, h, s.radio, PAPEL, s.borde, fondo))


class Combo(ttk.Combobox):
    def __init__(s, parent, **kw):
        s._caja = Caja(parent, padx=6, pady=3)
        kw.setdefault("style", "Suave.TCombobox")
        super().__init__(s._caja, **kw)
        ttk.Combobox.pack(s, fill="x")
        s._caja.vigilar(s)

    def pack(s, **kw):
        s._caja.pack(**kw)

    def grid(s, **kw):
        s._caja.grid(**kw)

    def pack_forget(s):
        s._caja.pack_forget()


def campo(parent, **kw):
    c = Caja(parent, padx=14, pady=6)
    c.entry = tk.Entry(c, relief="flat", bd=0, bg=PAPEL, fg=INK, insertbackground=BOSQUE, font=(FUENTE, 10),
                       highlightthickness=0, **kw)
    c.entry.pack(fill="x", ipady=3)
    c.vigilar(c.entry)
    return c


class Pastilla(tk.Canvas):
    def __init__(s, parent, texto, fuente, padx, alto, fill, fg, borde):
        s.texto, s.fuente, s.fill, s.fg, s.borde, s._padx, s._alto = texto, fuente, fill, fg, borde, padx, alto
        s._crop = s._foto = None
        super().__init__(parent, width=s._medir(), height=alto, bg=_plano_de(parent), highlightthickness=0, bd=0,
                         cursor="hand2")
        s.bind("<Configure>", lambda e: s.construir())
        s.pintar()

    def _medir(s):
        return tkfont.Font(font=s.fuente).measure(s.texto) + 2 * s._padx

    def set_texto(s, texto):
        s.texto = texto
        s.config(width=s._medir())
        s.pintar()

    def construir(s):
        p, w, h = _padre_sup(s), s.winfo_width(), s.winfo_height()
        if MOTOR.ok and p is not None and w > 4 and h > 4:
            s._crop = recorte(p._rgb, s.winfo_rootx() - p.winfo_rootx(), s.winfo_rooty() - p.winfo_rooty(), w, h)
        s.pintar()

    def pintar(s):
        w, h = s.winfo_width(), s.winfo_height()
        if w < 4:
            w, h = s._medir(), s._alto
        s.delete("all")
        if MOTOR.ok and s._crop is not None and s._crop.size == (w, h):
            s._foto = ImageTk.PhotoImage(pastilla_img(w, h, h // 2, s.fill, s.borde, s._crop))
            s.create_image(0, 0, image=s._foto, anchor="nw")
        else:
            s.create_polygon(_rrect(1, 1, w - 1, h - 1, h // 2), smooth=True, fill=s.fill, outline=s.borde)
        s.create_text(w / 2, h / 2, text=s.texto, font=s.fuente, fill=s.fg)


class Boton(Pastilla):
    def __init__(s, parent, texto, cmd, primario=False):
        s.base = BOSQUE if primario else PAPEL
        s.hov = PINE if primario else SOFT
        s.pres = SEA if primario else DUSTY
        super().__init__(parent, texto, (FUENTE, 10, "bold"), 20, 38, s.base, CREMA if primario else BOSQUE,
                         BOSQUE if primario else DUSTY)
        s.cmd = cmd
        s.bind("<Enter>", lambda e: s._a(s.hov))
        s.bind("<Leave>", lambda e: s._a(s.base))
        s.bind("<ButtonPress-1>", lambda e: s._a(s.pres, 90))
        s.bind("<ButtonRelease-1>", s._soltar)

    def _a(s, destino, ms=160):
        c0 = s.fill

        def f(t):
            s.fill = lerp(c0, destino, t)
            s.pintar()
        tween(s, ms, f, key="bg")

    def _soltar(s, e):
        s._a(s.hov)
        if 0 <= e.x <= s.winfo_width() and 0 <= e.y <= s.winfo_height():
            s.cmd()


class Chip(Pastilla):
    def __init__(s, parent, texto, var):
        super().__init__(parent, texto, (FUENTE, 9), 14, 30, PAPEL, BOSQUE, DUSTY)
        s.var = var
        s.bind("<Button-1>", lambda e: var.set(not var.get()))
        var.trace_add("write", lambda *a: s.sync())

    def sync(s):
        on = s.var.get()
        c0, destino = s.fill, (BOSQUE if on else PAPEL)
        s.fg, s.borde = (CREMA, BOSQUE) if on else (BOSQUE, DUSTY)

        def f(t):
            s.fill = lerp(c0, destino, t)
            s.pintar()
        tween(s, 200, f, key="bg")


class Kpi(Vidrio):
    def __init__(s, parent, titulo):
        super().__init__(parent, radio=18, padx=18, pady=14)
        tk.Frame(s, bg=BOT, width=34, height=4).pack(anchor="w", pady=(0, 8))
        Etq(s, text=titulo.upper(), font=(FUENTE, 8, "bold"), fg=MUTED).pack(anchor="w")
        s.v = Etq(s, text="0", font=(TITULO, 22, "bold"), fg=BOSQUE, imagen=False)
        s.v.pack(anchor="w")
        s.sub = Etq(s, text="", font=(FUENTE, 9), fg=MUTED, wraplength=230, justify="left")
        s.sub.pack(anchor="w")
        s.cur = 0.0

    def set(s, valor, fmt, sub):
        a = s.cur
        tween(s, 700, lambda t: s.v.config(text=fmt(a + (valor - a) * t)), key="n")
        s.cur = valor
        s.sub.config(text=sub)


def titulo_seccion(parent, texto, sub=None):
    f = Fondo(parent)
    Etq(f, text=texto, font=(TITULO, 13, "bold"), fg=BOSQUE).pack(anchor="w")
    if sub:
        Etq(f, text=sub, font=(FUENTE, 9), fg=MUTED, wraplength=560, justify="left").pack(anchor="w")
    return f


# ═══════════════════════════════════════════════════════════════════════
# 7. GRÁFICOS EN CANVAS
# ═══════════════════════════════════════════════════════════════════════
class LienzoAnimado(tk.Canvas):
    def __init__(s, parent, **kw):
        super().__init__(parent, bg=_plano_de(parent), highlightthickness=0, bd=0, **kw)
        s.p = 1.0
        s._foto = None
        s.bind("<Configure>", lambda e: s.construir())

    def construir(s):
        if MOTOR.ok:
            p, w, h = _padre_sup(s), s.winfo_width(), s.winfo_height()
            if p is not None and w > 4 and h > 4:
                s._foto = ImageTk.PhotoImage(recorte(
                    p._rgb, s.winfo_rootx() - p.winfo_rootx(), s.winfo_rooty() - p.winfo_rooty(), w, h))
        s.draw(s.p)

    def limpiar(s):
        s.delete("all")
        if s._foto is not None:
            s.create_image(0, 0, image=s._foto, anchor="nw")

    def play(s, ms=650):
        def f(t):
            s.p = t
            s.draw(t)
        tween(s, ms, f, key="play")

    def draw(s, p):
        pass

    def tip(s, x, y, texto):
        W = s.winfo_width()
        t = s.create_text(0, 0, text=texto, font=(FUENTE, 9), fill=CREMA, anchor="nw", justify="left")
        x0, y0, x1, y1 = s.bbox(t)
        w, h = x1 - x0 + 16, y1 - y0 + 10
        x = min(x + 12, W - w - 4)
        y = max(4, y - h - 8)
        r = s.create_rectangle(x, y, x + w, y + h, fill=BOSQUE, outline=NEON, width=1)
        s.tag_lower(r, t)
        s.coords(t, x + 8, y + 5)


class GraficoBarras(LienzoAnimado):
    FILA, IZQ, DER = 30, 170, 56

    def __init__(s, parent, on_click=None):
        super().__init__(parent)
        s.items, s.sel, s.hover, s.on_click = [], None, None, on_click
        s.bind("<Motion>", s._mov)
        s.bind("<Leave>", lambda e: s._h(None))
        s.bind("<Button-1>", s._clic)

    def set_items(s, items, sel=None):
        s.items, s.sel = items, sel
        s.config(height=len(items) * s.FILA + 12)
        s.play()

    def _fila(s, y):
        i = int((y - 6) // s.FILA)
        return i if 0 <= i < len(s.items) else None

    def _h(s, i):
        if i != s.hover:
            s.hover = i
            s.draw(s.p)
            s.config(cursor="hand2" if i is not None and s.on_click else "")

    def _mov(s, e):
        s._h(s._fila(e.y))

    def _clic(s, e):
        i = s._fila(e.y)
        if i is not None and s.on_click:
            s.on_click(s.items[i][0])

    def draw(s, p):
        s.limpiar()
        W = max(s.winfo_width(), 300)
        mx = max([v for _, v, _ in s.items] or [1]) or 1
        for i, (lab, v, tono) in enumerate(s.items):
            y = 6 + i * s.FILA
            q = max(0.0, min(1.0, (p - i * 0.03) / 0.7))
            ancho = (W - s.IZQ - s.DER) * v / mx * q
            if lab == s.sel:
                col = SEA
            elif i == s.hover:
                col = PINE
            else:
                col = lerp(DUSTY, BOT, tono)
            if i == s.hover or lab == s.sel:
                s.create_rectangle(0, y - 2, W, y + s.FILA - 4, fill=SOFT, outline="")
            s.create_text(s.IZQ - 10, y + 12, text=lab, anchor="e", font=(FUENTE, 10, "bold" if lab == s.sel else "normal"), fill=INK)
            s.create_rectangle(s.IZQ, y + 4, W - s.DER, y + 20, fill=SOFT, outline="")
            s.create_rectangle(s.IZQ, y + 4, s.IZQ + max(ancho, 0), y + 20, fill=col, outline="")
            s.create_text(s.IZQ + ancho + 8, y + 12, text=str(int(round(v * q))), anchor="w", font=(FUENTE, 10, "bold"), fill=SEA)


class DiagramaRangos(LienzoAnimado):
    def __init__(s, parent, on_click):
        super().__init__(parent, height=150)
        s.conteos, s.sel, s.hover, s.on_click, s.cajas = {}, "Todos", None, on_click, []
        s.bind("<Motion>", s._mov)
        s.bind("<Leave>", lambda e: s._h(None))
        s.bind("<Button-1>", s._clic)

    def set(s, conteos, sel):
        s.conteos, s.sel = conteos, sel
        s.play(800)

    def _en(s, x, y):
        for i, (x0, y0, x1, y1) in enumerate(s.cajas):
            if x0 <= x <= x1 and y0 <= y <= y1:
                return i
        return None

    def _h(s, i):
        if i != s.hover:
            s.hover = i
            s.draw(s.p)
            s.config(cursor="hand2" if i is not None else "")

    def _mov(s, e):
        s._h(s._en(e.x, e.y))

    def _clic(s, e):
        i = s._en(e.x, e.y)
        if i is not None:
            s.on_click(RANGOS[i][0])

    def draw(s, p):
        s.limpiar()
        W = max(s.winfo_width(), 400)
        n, gap = len(RANGOS), 26
        bw = (W - 20 - gap * (n - 1)) / n
        s.cajas = []
        for i, (en, es) in enumerate(RANGOS):
            q = max(0.0, min(1.0, (p - i * 0.1) / 0.5))
            x0 = 10 + i * (bw + gap)
            y0, y1 = 40 + (1 - q) * 14, 104 + (1 - q) * 14
            s.cajas.append((x0, 40, x0 + bw, 104))
            on = s.sel == en
            n_sp = s.conteos.get(en, 0)
            fondo = PINE if on else (lerp(PAPEL, ICY, q) if n_sp else lerp(PAPEL, SOFT, q))
            borde = SEA if (on or i == s.hover) else DUSTY
            s.create_rectangle(x0, y0, x0 + bw, y1, fill=fondo, outline=borde, width=2 if i == s.hover else 1,
                               dash=() if n_sp or on else (3, 3))
            fg = WHITE if on else INK
            s.create_text(x0 + bw / 2, y0 + 18, text=es, font=(FUENTE, 10, "bold"), fill=fg)
            s.create_text(x0 + bw / 2, y0 + 38, text=str(int(n_sp * q)), font=(TITULO, 16, "bold"), fill=WHITE if on else SEA)
            s.create_text(x0 + bw / 2, y0 + 54, text="especies", font=(FUENTE, 8), fill=WHITE if on else MUTED)
            if i < n - 1 and q > 0.9:
                s.create_line(x0 + bw + 3, 72, x0 + bw + gap - 3, 72, fill=BOT, width=2, arrow="last")
        s.create_text(10, 14, text="Mayor jerarquía  →  menor jerarquía", anchor="w", font=(FUENTE, 9, "italic"), fill=MUTED)
        s.create_text(10, 128, text="Clic en un rango para filtrar · clic otra vez para quitar el filtro", anchor="w", font=(FUENTE, 9), fill=MUTED)


class Dispersion(LienzoAnimado):
    L, R, T, B = 56, 24, 24, 46

    def __init__(s, parent, on_click):
        super().__init__(parent, height=300)
        s.pts, s.hover, s.on_click, s.sel = [], None, on_click, None
        s.bind("<Motion>", s._mov)
        s.bind("<Leave>", lambda e: s._h(None))
        s.bind("<Button-1>", s._clic)

    def set(s, lista, sel):
        s.pts, s.sel = lista, sel
        s.play(800)

    def _xy(s, sp):
        W, H = max(s.winfo_width(), 300), max(s.winfo_height(), 200)
        jit = ((zlib.crc32(sp["id"].encode()) % 100) / 100 - 0.5) * 0.8
        x = s.L + (sp["completeness"] + jit - 56) / 8 * (W - s.L - s.R)
        ymax = max([len(q["countries"]) for q in s.pts] + [10]) + 2
        y = H - s.B - len(sp["countries"]) / ymax * (H - s.T - s.B)
        return x, y

    def _cerca(s, x, y):
        mejor, d0 = None, 14
        for sp in s.pts:
            px, py = s._xy(sp)
            d = math.hypot(px - x, py - y)
            if d < d0:
                mejor, d0 = sp, d
        return mejor

    def _h(s, sp):
        k = sp["id"] if sp else None
        if k != s.hover:
            s.hover = k
            s.draw(s.p)
            s.config(cursor="hand2" if sp else "")

    def _mov(s, e):
        s._h(s._cerca(e.x, e.y))

    def _clic(s, e):
        sp = s._cerca(e.x, e.y)
        if sp:
            s.on_click(sp["id"])

    def draw(s, p):
        s.limpiar()
        W, H = max(s.winfo_width(), 300), max(s.winfo_height(), 200)
        ymax = max([len(q["countries"]) for q in s.pts] + [10]) + 2
        for v in range(56, 65, 2):
            x = s.L + (v - 56) / 8 * (W - s.L - s.R)
            s.create_line(x, s.T, x, H - s.B, fill=LINE)
            s.create_text(x, H - s.B + 14, text=f"{v}%", font=(FUENTE, 9), fill=MUTED)
        for v in range(0, ymax + 1, 4):
            y = H - s.B - v / ymax * (H - s.T - s.B)
            s.create_line(s.L, y, W - s.R, y, fill=LINE)
            s.create_text(s.L - 8, y, text=str(v), anchor="e", font=(FUENTE, 9), fill=MUTED)
        s.create_text((W + s.L) / 2, H - 10, text="Completitud de la ficha (%)", font=(FUENTE, 9, "bold"), fill=SEA)
        s.create_text(14, H / 2, text="Países documentados", angle=90, font=(FUENTE, 9, "bold"), fill=SEA)
        tip = None
        for sp in s.pts:
            x, y = s._xy(sp)
            r = (9 if sp["id"] in (s.hover, s.sel) else 6.5) * p
            col = SEA if sp["id"] == s.sel else (PINE if sp["edible"] else BOT)
            if not sp["edible"]:
                col = lerp(DUSTY, BOT, 0.5)
            s.create_oval(x - r, y - r, x + r, y + r, fill=col, outline=PAPEL, width=2)
            if sp["id"] == s.hover:
                tip = (x, y, f"{sp['scientific']}\n{sp['commonEs']} · {sp['family']}\n{sp['completeness']}% · {len(sp['countries'])} países")
        s.create_oval(W - 190, 8, W - 182, 16, fill=PINE, outline="")
        s.create_text(W - 178, 12, text="Comestible", anchor="w", font=(FUENTE, 9), fill=INK)
        s.create_oval(W - 96, 8, W - 88, 16, fill=lerp(DUSTY, BOT, .5), outline="")
        s.create_text(W - 84, 12, text="Silvestre", anchor="w", font=(FUENTE, 9), fill=INK)
        if tip:
            s.tip(*tip)


class TiraFenologica(LienzoAnimado):
    def __init__(s, parent):
        super().__init__(parent, height=74)
        s.floracion, s.prep, s.hover = [0] * 12, [0] * 12, None
        s.bind("<Motion>", s._mov)
        s.bind("<Leave>", lambda e: s._h(None))

    def set(s, lista):
        s.floracion = [sum(1 for sp in lista if m + 1 in sp["bloomMonths"]) for m in range(12)]
        s.prep = [sum(1 for sp in lista if m + 1 in sp["prepMonths"]) for m in range(12)]
        s.play(700)

    def _idx(s, x):
        W = max(s.winfo_width(), 300)
        i = int((x - 4) // ((W - 8) / 12))
        return i if 0 <= i < 12 else None

    def _h(s, i):
        if i != s.hover:
            s.hover = i
            s.draw(s.p)

    def _mov(s, e):
        s._h(s._idx(e.x))

    def draw(s, p):
        s.limpiar()
        W = max(s.winfo_width(), 300)
        cw = (W - 8) / 12
        mx = max(1, max(s.floracion))
        nombres = ["Ene", "Feb", "Mar", "Abr", "May", "Jun", "Jul", "Ago", "Sep", "Oct", "Nov", "Dic"]
        for m in range(12):
            b, pr = s.floracion[m], s.prep[m]
            meta = lerp(DUSTY, SEA, b / mx) if b else (ICY if pr else SOFT)
            col = lerp(PAPEL, meta, p)
            x = 4 + m * cw
            s.create_rectangle(x + 2, 6, x + cw - 2, 46, fill=col, outline=PINE if m == s.hover else "")
            s.create_text(x + cw / 2, 20, text=MESES[m], font=(FUENTE, 11, "bold"), fill=WHITE if b > mx * .5 else INK)
            s.create_text(x + cw / 2, 36, text=str(b) if b else "·", font=(FUENTE, 8), fill=WHITE if b > mx * .5 else MUTED)
        if s.hover is not None:
            m = s.hover
            s.create_text(W / 2, 62, text=f"{nombres[m]}: {s.floracion[m]} especies en pico de floración · {s.prep[m]} en actividad moderada",
                          font=(FUENTE, 9), fill=SEA)
        else:
            s.create_text(W / 2, 62, text="■ pico de floración (más oscuro = más especies)   ■ actividad moderada   ■ latencia",
                          font=(FUENTE, 9), fill=MUTED)


class MapaCanvas(LienzoAnimado):
    def __init__(s, parent, on_select):
        super().__init__(parent)
        s.conteos, s.sel, s.hover, s.on_select, s.hits, s.fase = {}, None, None, on_select, [], 0
        s.bind("<Motion>", s._mov)
        s.bind("<Leave>", lambda e: s._h(None))
        s.bind("<Button-1>", s._clic)
        s.after(60, s._pulso)

    def set(s, conteos, sel):
        s.conteos, s.sel = conteos, sel
        s.play(900)

    def proj(s, lat, lon):
        W, H = max(s.winfo_width(), 100), max(s.winfo_height(), 60)
        k = min(W / 350, H / 138)
        return (W - 350 * k) / 2 + (lon + 170) * k, (H - 138 * k) / 2 + (82 - lat) * k

    def _pulso(s):
        try:
            if s.sel and s.winfo_exists():
                s.fase = (s.fase + 1) % 30
                s.draw(s.p)
            s.after(50, s._pulso)
        except tk.TclError:
            pass

    def _cerca(s, x, y):
        for pais, px, py, r in s.hits:
            if math.hypot(px - x, py - y) <= r + 3:
                return pais
        return None

    def _h(s, pais):
        if pais != s.hover:
            s.hover = pais
            s.draw(s.p)
            s.config(cursor="hand2" if pais else "")

    def _mov(s, e):
        s._h(s._cerca(e.x, e.y))

    def _clic(s, e):
        pais = s._cerca(e.x, e.y)
        if pais is None and s.sel is None:
            return
        s.on_select(None if pais == s.sel else pais)

    def draw(s, p):
        s.limpiar()
        for lon in range(-150, 181, 30):
            a, b = s.proj(82, lon), s.proj(-56, lon)
            s.create_line(a[0], a[1], b[0], b[1], fill=LINE)
        for lat in range(-40, 81, 20):
            a, b = s.proj(lat, -170), s.proj(lat, 180)
            s.create_line(a[0], a[1], b[0], b[1], fill=LINE)
        for poly in CONTINENTES:
            pts = [c for lon, lat in poly for c in s.proj(lat, lon)]
            s.create_polygon(pts, fill=ICY, outline=DUSTY, width=1)
        mx = max(s.conteos.values(), key=len, default=[]) if s.conteos else []
        mx = max(len(mx), 1)
        s.hits, tip = [], None
        for pais, lista in sorted(s.conteos.items(), key=lambda kv: -len(kv[1])):
            if pais not in PAIS_XY:
                continue
            n = len(lista)
            x, y = s.proj(*PAIS_XY[pais])
            r = (7 + 15 * math.sqrt(n / mx)) * p
            if pais in (s.hover, s.sel):
                r *= 1.2
            if pais == s.sel:
                f = s.fase / 30
                s.create_oval(x - r - 4 - 12 * f, y - r - 4 - 12 * f, x + r + 4 + 12 * f, y + r + 4 + 12 * f,
                              outline=lerp(PINE, PAPEL, f), width=2)
            s.create_oval(x - r, y - r, x + r, y + r, fill=SEA if pais == s.sel else lerp(DUSTY, SEA, n / mx),
                          outline=PAPEL, width=2)
            if r > 11:
                s.create_text(x, y, text=str(n), font=(FUENTE, 9, "bold"), fill=WHITE)
            s.hits.append((pais, x, y, r))
            if pais == s.hover:
                tip = (x, y - r, f"{PAISES_ES.get(pais, pais)}\n{n} especie{'s' if n != 1 else ''}")
        if tip:
            s.tip(*tip)
        if not s.conteos:
            s.create_text(s.winfo_width() / 2, s.winfo_height() / 2, text="Sin especies para la consulta actual",
                          font=(FUENTE, 12), fill=MUTED)


class BarrasApiladas(LienzoAnimado):
    FILA, IZQ, DER = 22, 190, 56

    def __init__(s, parent, on_click):
        super().__init__(parent)
        s.lista, s.sel, s.hover, s.on_click = [], None, None, on_click
        s.bind("<Motion>", s._mov)
        s.bind("<Leave>", lambda e: s._h(None))
        s.bind("<Button-1>", s._clic)

    def set(s, lista, sel):
        s.lista, s.sel = lista, sel
        s.config(height=len(lista) * s.FILA + 30)
        s.play()

    def _fila(s, y):
        i = int((y - 22) // s.FILA)
        return i if 0 <= i < len(s.lista) else None

    def _h(s, i):
        if i != s.hover:
            s.hover = i
            s.draw(s.p)
            s.config(cursor="hand2" if i is not None else "")

    def _mov(s, e):
        s._h(s._fila(e.y))

    def _clic(s, e):
        i = s._fila(e.y)
        if i is not None:
            s.on_click(s.lista[i]["id"])

    def draw(s, p):
        s.limpiar()
        W = max(s.winfo_width(), 300)
        ancho = W - s.IZQ - s.DER
        s.create_rectangle(s.IZQ, 4, s.IZQ + 10, 14, fill=BOT, outline="")
        s.create_text(s.IZQ + 16, 9, text="Completos", anchor="w", font=(FUENTE, 9), fill=INK)
        s.create_rectangle(s.IZQ + 90, 4, s.IZQ + 100, 14, fill=ICY, outline=DUSTY)
        s.create_text(s.IZQ + 106, 9, text="Pendientes", anchor="w", font=(FUENTE, 9), fill=INK)
        for i, sp in enumerate(s.lista):
            y = 22 + i * s.FILA
            q = max(0.0, min(1.0, (p - i * 0.025) / 0.7))
            if i == s.hover or sp["id"] == s.sel:
                s.create_rectangle(0, y - 1, W, y + s.FILA - 2, fill=SOFT, outline="")
            s.create_text(s.IZQ - 8, y + 9, text=sp["scientific"], anchor="e", fill=INK,
                          font=(FUENTE, 9, "bold" if sp["id"] == s.sel else "normal"))
            wc = ancho * sp["completeFields"] / TOTAL_CAMPOS * q
            s.create_rectangle(s.IZQ, y + 3, s.IZQ + ancho, y + 16, fill=ICY, outline=DUSTY)
            s.create_rectangle(s.IZQ, y + 3, s.IZQ + wc, y + 16, fill=SEA if sp["id"] == s.sel else BOT, outline="")
            s.create_text(s.IZQ + ancho + 8, y + 9, text=f"{sp['completeFields']}/{TOTAL_CAMPOS}", anchor="w",
                          font=(FUENTE, 9, "bold"), fill=SEA)


class BarrasDominio(LienzoAnimado):
    def __init__(s, parent):
        super().__init__(parent, height=200)
        s.vals = []

    def set(s, lista):
        n = len(lista) or 1
        s.vals = [(t, sum(sp["domains"][k] for sp in lista) / n) for k, t in DOMINIOS]
        s.play(800)

    def draw(s, p):
        s.limpiar()
        W = max(s.winfo_width(), 200)
        for i, (t, v) in enumerate(s.vals):
            y = 8 + i * 38
            q = max(0.0, min(1.0, (p - i * 0.08) / 0.6))
            s.create_text(2, y, text=t, anchor="nw", font=(FUENTE, 10), fill=INK)
            s.create_text(W - 2, y, text=f"{v / 10 * 100 * q:.0f}%", anchor="ne", font=(FUENTE, 10, "bold"), fill=SEA)
            s.create_rectangle(2, y + 18, W - 2, y + 26, fill=ICY, outline="")
            s.create_rectangle(2, y + 18, 2 + (W - 4) * v / 10 * q, y + 26, fill=BOT, outline="")


class BarraProgreso(LienzoAnimado):
    def __init__(s, parent):
        super().__init__(parent, height=12)
        s.v = 0.0

    def set(s, v):
        a = s.v

        def f(t):
            s.v = a + (v - a) * t
            s.draw(1)
        tween(s, 600, f, key="prog")

    def draw(s, p):
        s.limpiar()
        W = max(s.winfo_width(), 50)
        s.create_rectangle(0, 2, W, 10, fill=ICY, outline="")
        s.create_rectangle(0, 2, W * s.v, 10, fill=PINE, outline="")


# ═══════════════════════════════════════════════════════════════════════
# 8. BARRA DE NAVEGACIÓN "DARK NEON LENS"
# ═══════════════════════════════════════════════════════════════════════
def _pastilla(x0, y0, x1, y1):
    r = (y1 - y0) / 2
    return [x0 + r, y0, x1 - r, y0, x1, y0, x1, y0 + r, x1, y1 - r, x1, y1, x1 - r, y1,
            x0 + r, y1, x0, y1, x0, y1 - r, x0, y0 + r, x0, y0]


class BarraNav(tk.Canvas):
    CELDA, ALTO, PAD, LENTE_H = 126, 58, 9, 38
    sombra = True
    radio = 29

    def __init__(s, parent, nombres, cb):
        s.nombres, s.cb, s.sel, s.hover = nombres, cb, 0, None
        s.ancho = len(nombres) * s.CELDA + 2 * s.PAD
        super().__init__(parent, width=s.ancho, height=s.ALTO, bg=_plano_de(parent), highlightthickness=0, bd=0)
        s.x = float(s.PAD)
        s._fondo = s._lente = None
        s.fnt = (FUENTE, 10, "bold")
        s.bind("<Button-1>", s._clic)
        s.bind("<Motion>", s._mov)
        s.bind("<Leave>", lambda e: s._h(None))
        s.draw()

    def construir(s):
        p, w, h = _padre_sup(s), s.winfo_width(), s.winfo_height()
        if MOTOR.ok and p is not None and w > 10:
            img = fabricar_cristal(w, h, s.winfo_rootx() - MOTOR.rx, s.winfo_rooty() - MOTOR.ry, s.radio, True,
                                   (p._rgb, s.winfo_rootx() - p.winfo_rootx(), s.winfo_rooty() - p.winfo_rooty()),
                                   neon=True)
            s._fondo = ImageTk.PhotoImage(img)
            s._lente = ImageTk.PhotoImage(fabricar_lente(s.CELDA - 14, s.LENTE_H))
        s.draw()

    def _en(s, x):
        i = int((x - s.PAD) // s.CELDA)
        return i if 0 <= i < len(s.nombres) else None

    def _h(s, i):
        if i != s.hover:
            s.hover = i
            s.draw()
            s.config(cursor="hand2" if i is not None else "")

    def _mov(s, e):
        s._h(s._en(e.x))

    def _clic(s, e):
        i = s._en(e.x)
        if i is not None and i != s.sel:
            s.select(i)
            s.cb(s.nombres[i])

    def select(s, i, animar=True):
        a, b = s.x, float(s.PAD + i * s.CELDA)
        s.sel = i
        if animar:
            def f(t):
                s.x = a + (b - a) * t
                s.draw()
            tween(s, 420, f, key="lente")
        else:
            s.x = b
            s.draw()

    def draw(s):
        s.delete("all")
        W, H = s.ancho, s.ALTO
        if s._fondo is not None:
            s.create_image(0, 0, image=s._fondo, anchor="nw")
        else:
            s.create_polygon(_pastilla(1, 1, W - 1, H - 1), smooth=True, fill="#10261C", outline="#245C45")
        if s.hover is not None and s.hover != s.sel:
            x = s.PAD + s.hover * s.CELDA
            s.create_polygon(_pastilla(x + 7, (H - s.LENTE_H) / 2, x + s.CELDA - 7, (H + s.LENTE_H) / 2),
                             smooth=True, fill="", outline="#2F6A52")
        lx, ly = s.x + 7, (H - s.LENTE_H) / 2
        if s._lente is not None:
            s.create_image(lx - 16, ly - 16, image=s._lente, anchor="nw")
        else:
            s.create_polygon(_pastilla(lx, ly, lx + s.CELDA - 14, ly + s.LENTE_H), smooth=True,
                             fill="#1B5A41", outline=NEON, width=2)
        centro = s.x + s.CELDA / 2
        for i, n in enumerate(s.nombres):
            cx = s.PAD + i * s.CELDA + s.CELDA / 2
            k = max(0.0, 1 - abs(centro - cx) / (s.CELDA * 0.75))
            if i == s.hover:
                k = max(k, 0.5)
            s.create_text(cx, H / 2 + 0.5, text=n, font=s.fnt, fill=lerp("#9DB9AA", "#F2FFF9", k))


# ═══════════════════════════════════════════════════════════════════════
# 9. PÁGINAS (una por pestaña)
# ═══════════════════════════════════════════════════════════════════════
def tarjeta(parent, **kw):
    kw.setdefault("padx", 16)
    kw.setdefault("pady", 14)
    return Vidrio(parent, radio=20, **kw)


class PaginaResumen(Pagina):
    def __init__(s, parent, app):
        super().__init__(parent, app)
        s.columnconfigure((0, 1, 2, 3), weight=1, uniform="k")
        s.columnconfigure(0, weight=1)
        s.kpis = [Kpi(s, t) for t in ("Registros Trefle indexados", "Completitud promedio",
                                       "Países documentados", "Especies comestibles")]
        for i, k in enumerate(s.kpis):
            k.grid(row=0, column=i, sticky="nsew", padx=(0 if i == 0 else 8, 0))
        c1 = tarjeta(s)
        c1.grid(row=1, column=0, columnspan=4, sticky="ew", pady=(14, 0))
        titulo_seccion(c1, "Ventana fenológica de colecta", "Meses de floración de las especies que cumplen la consulta actual").pack(anchor="w")
        s.fen = TiraFenologica(c1)
        s.fen.pack(fill="x", pady=(6, 0))
        c2 = tarjeta(s)
        c2.grid(row=2, column=0, columnspan=2, sticky="nsew", pady=(14, 0), padx=(0, 7))
        titulo_seccion(c2, "Completitud vs. cobertura geográfica", "Cada punto es una especie · clic para abrir su ficha").pack(anchor="w")
        s.disp = Dispersion(c2, lambda sid: app.select_species(sid, ir=True))
        s.disp.pack(fill="both", expand=True, pady=(6, 0))
        c3 = tarjeta(s)
        c3.grid(row=2, column=2, columnspan=2, sticky="nsew", pady=(14, 0), padx=(7, 0))
        titulo_seccion(c3, "Países con mayor riqueza", "Clic en un país para filtrar la consulta").pack(anchor="w")
        s.paises = GraficoBarras(c3, on_click=lambda es: app.set_pais(es))
        s.paises.pack(fill="both", expand=True, pady=(6, 0))
        s.rowconfigure(2, weight=1)

    def refresh(s):
        a, L = s.app, s.app.filtered
        n = len(L)
        s.kpis[0].set(TREFLE_TOTAL, lambda v: f"{int(v):,}", f"{TREFLE_PAGINAS:,} págs · {n}/{len(a.data)} especies en SQLite")
        prom = sum(x["completeness"] for x in L) / n if n else 0
        pend = TOTAL_CAMPOS * (1 - prom / 100)
        s.kpis[1].set(prom, lambda v: f"{v:.1f}%", f"{TOTAL_CAMPOS * prom / 100:.1f} / {TOTAL_CAMPOS} campos · {pend:.1f} pendientes")
        cnt = conteo_por_pais(L)
        s.kpis[2].set(len(cnt), lambda v: f"{int(round(v))} países", "Distribución nativa documentada")
        ed = sum(1 for x in L if x["edible"])
        s.kpis[3].set(ed, lambda v: f"{int(round(v))}",
                      f"{sum(1 for x in L if x['vegetable'])} hortalizas · {sum(1 for x in L if x['hasImage'])} con imagen")
        s.fen.set(L)
        s.disp.set(L, a.sel_id)
        top = sorted(cnt.items(), key=lambda kv: -len(kv[1]))[:8]
        mx = max([len(v) for _, v in top] or [1])
        s.paises.set_items([(PAISES_ES.get(p, p), len(v), len(v) / mx) for p, v in top],
                           PAISES_ES.get(a.f["country"].get()))

    def on_show(s):
        s.refresh()


class PaginaTaxonomia(Pagina):
    def __init__(s, parent, app):
        super().__init__(parent, app)
        s.columnconfigure(0, weight=1)
        c1 = tarjeta(s)
        c1.grid(row=0, column=0, sticky="ew")
        titulo_seccion(c1, "Rangos taxonómicos de Trefle", "Jerarquía de 6 rangos taxonómicos registrados en la base de datos").pack(anchor="w")
        s.rangos = DiagramaRangos(c1, app.set_rango)
        s.rangos.pack(fill="x")
        c2 = tarjeta(s)
        c2.grid(row=1, column=0, sticky="nsew", pady=(14, 0))
        s.rowconfigure(1, weight=1)
        titulo_seccion(c2, "Distribución por familia botánica", "Clic en una barra para filtrar por esa familia · el tono indica la completitud media").pack(anchor="w")
        s.fam = GraficoBarras(c2, on_click=app.set_familia)
        s.fam.pack(fill="both", expand=True, pady=(6, 0))
        pie_c2 = Fondo(c2)
        pie_c2.pack(fill="x", pady=(4, 0))
        s.btn_grafico_pd = Boton(pie_c2, "📊 Gráfico pandas (Top-15 familias)", s.abrir_grafico_pandas)
        s.btn_grafico_pd.pack(side="left")
        s.badge = Etq(pie_c2, text="", font=(FUENTE, 9), fg=MUTED)
        s.badge.pack(side="right")

    def refresh(s):
        a, L = s.app, s.app.filtered
        cont = {}
        for sp in L:
            cont.setdefault(sp["family"], []).append(sp)
        orden = sorted(cont.items(), key=lambda kv: (-len(kv[1]), kv[0]))
        mn = min([sum(x["completeness"] for x in v) / len(v) for _, v in orden] or [0])
        mx = max([sum(x["completeness"] for x in v) / len(v) for _, v in orden] or [1])
        items = [(f, len(v), ((sum(x["completeness"] for x in v) / len(v)) - mn) / ((mx - mn) or 1)) for f, v in orden]
        s.fam.set_items(items, a.f["family"].get() if a.f["family"].get() != "Todas" else None)
        s.badge.config(text=f"{len(orden)} familias activas")
        conteos = {}
        for sp in L:
            conteos[sp["rank"]] = conteos.get(sp["rank"], 0) + 1
        s.rangos.set(conteos, a.f["rank"].get())

    def abrir_grafico_pandas(s):
        if not PANDAS_MPL_OK:
            messagebox.showwarning("HerbarioData", "Instala pandas y matplotlib para generar este gráfico:\npip install pandas matplotlib")
            return
        df = especies_a_dataframe(s.app.filtered)
        fig = graficar_familias(df, top_n=15)
        try:
            from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg, NavigationToolbar2Tk
            win = tk.Toplevel(s.app)
            win.title("Distribución por familia · pandas + matplotlib")
            win.configure(bg=CREMA)
            win.geometry("820x520")
            canvas_mpl = FigureCanvasTkAgg(fig, master=win)
            canvas_mpl.draw()
            toolbar = NavigationToolbar2Tk(canvas_mpl, win)
            toolbar.update()
            toolbar.pack(side="top", fill="x")
            canvas_mpl.get_tk_widget().pack(fill="both", expand=True, padx=10, pady=10)
            win.protocol("WM_DELETE_WINDOW", lambda: (plt.close(fig), win.destroy()))
        except Exception:
            plt.show()

    def on_show(s):
        s.refresh()


class PaginaPivote(Pagina):
    FILAS = [("family", "Familia botánica"), ("completenessBand", "Banda de completitud"), ("bioregion", "Biogeografía principal")]
    COLS = [("attributeGroup", "Atributo utilitario"), ("completenessBand", "Nivel de completitud"), ("imageStatus", "Disponibilidad de imagen")]
    METR = [("count", "Conteo de especies"), ("avgComplete", "% completitud promedio"), ("avgCountries", "Países promedio por especie")]

    def __init__(s, parent, app):
        super().__init__(parent, app)
        s.columnconfigure(0, weight=1)
        s.rowconfigure(1, weight=1)
        top = tarjeta(s)
        top.grid(row=0, column=0, sticky="ew")
        titulo_seccion(top, "Tabla pivote dinámica por agrupaciones",
                       "Cambia filas, columnas y métrica: la tabla se recalcula con las especies de la consulta actual").pack(anchor="w")
        ctl = Fondo(top)
        ctl.pack(fill="x", pady=(8, 0))
        s.vars = []
        for i, (lab, opc) in enumerate([("Filas", s.FILAS), ("Columnas", s.COLS), ("Métrica", s.METR)]):
            fr = Fondo(ctl)
            fr.pack(side="left", padx=(0, 18))
            Etq(fr, text=lab, font=(FUENTE, 9, "bold"), fg=MUTED).pack(anchor="w")
            v = tk.StringVar(value=opc[0][1])
            Combo(fr, textvariable=v, values=[o[1] for o in opc], state="readonly", width=30).pack()
            v.trace_add("write", lambda *a: s.refresh())
            s.vars.append((v, opc))
        s.badge = Etq(ctl, text="", font=(FUENTE, 9), fg=MUTED)
        s.badge.pack(side="right")
        cuerpo = tarjeta(s)
        cuerpo.grid(row=1, column=0, sticky="nsew", pady=(14, 0))
        s.grid_f = tk.Frame(cuerpo, bg=PAPEL)
        s.grid_f.pack(anchor="nw")

    def _clave(s, i):
        v, opc = s.vars[i]
        return next(k for k, t in opc if t == v.get())

    def refresh(s):
        L = s.app.filtered
        for w in s.grid_f.winfo_children():
            w.destroy()
        filas, cols, mat, tf, tc, tot = pivote(L, s._clave(0), s._clave(1), s._clave(2))
        met = s._clave(2)
        fmt = lambda v: "—" if v is None else (str(v) if met == "count" else f"{v:.1f}")
        celdas = []
        mk = lambda r, c, txt, bg=PAPEL, fg=INK, bold=False, anchor="center": tk.Label(
            s.grid_f, text=txt, bg=bg, fg=fg, font=(FUENTE, 10, "bold" if bold else "normal"), padx=12, pady=7,
            anchor=anchor, wraplength=190, highlightthickness=1, highlightbackground=LINE)
        mk(0, 0, "", ICY).grid(row=0, column=0, sticky="nsew")
        for j, c in enumerate(cols):
            mk(0, j + 1, c, ICY, BOSQUE, True).grid(row=0, column=j + 1, sticky="nsew")
        mk(0, len(cols) + 1, "Total", DUSTY, INK, True).grid(row=0, column=len(cols) + 1, sticky="nsew")
        vals = [v for fila in mat for v in fila if v is not None]
        mx, mn = (max(vals), min(vals)) if vals else (1, 0)
        for i, r in enumerate(filas):
            mk(i + 1, 0, r, SOFT, BOSQUE, True, "w").grid(row=i + 1, column=0, sticky="nsew")
            for j in range(len(cols)):
                v = mat[i][j]
                t = 0 if v is None else (0.15 + 0.85 * (v - mn) / ((mx - mn) or 1) if met != "count" else v / (mx or 1))
                dest = lerp(PAPEL, BOT, t * 0.9) if v is not None else PAPEL
                lbl = mk(i + 1, j + 1, fmt(v), PAPEL, WHITE if t > .55 else INK, True)
                lbl.grid(row=i + 1, column=j + 1, sticky="nsew")
                celdas.append((lbl, dest))
            mk(i + 1, len(cols) + 1, fmt(tf[i]), ICY, INK, True).grid(row=i + 1, column=len(cols) + 1, sticky="nsew")
        k = len(filas) + 1
        mk(k, 0, "Total", DUSTY, INK, True, "w").grid(row=k, column=0, sticky="nsew")
        for j in range(len(cols)):
            mk(k, j + 1, fmt(tc[j]), ICY, INK, True).grid(row=k, column=j + 1, sticky="nsew")
        mk(k, len(cols) + 1, fmt(tot), DUSTY, INK, True).grid(row=k, column=len(cols) + 1, sticky="nsew")
        tween(s.grid_f, 600, lambda t: [l.config(bg=lerp(PAPEL, d, t)) for l, d in celdas], key="heat")
        s.badge.config(text=f"{len(L)} registros agregados")

    def on_show(s):
        s.refresh()


class PaginaMapa(Pagina):
    def __init__(s, parent, app):
        super().__init__(parent, app)
        s.columnconfigure(0, weight=3)
        s.columnconfigure(1, weight=1, minsize=300)
        s.rowconfigure(0, weight=1)
        izq = tarjeta(s)
        izq.grid(row=0, column=0, sticky="nsew", padx=(0, 7))
        titulo_seccion(izq, "Distribución geográfica de especies por país",
                       "Burbujas más grandes y oscuras = más especies · clic en un país para ver su lista").pack(anchor="w")
        s.mapa = MapaCanvas(izq, app.set_pais_mapa)
        s.mapa.pack(fill="both", expand=True, pady=(6, 0))
        der = tarjeta(s)
        der.grid(row=0, column=1, sticky="nsew", padx=(7, 0))
        s.tit = Etq(der, text="Países con mayor riqueza", font=(TITULO, 13, "bold"), fg=BOSQUE)
        s.tit.pack(anchor="w")
        s.sub = Etq(der, text="", font=(FUENTE, 9), fg=MUTED, wraplength=270, justify="left")
        s.sub.pack(anchor="w", pady=(0, 6))
        s.tree = ttk.Treeview(der, columns=("a", "b"), show="headings", height=16, selectmode="browse")
        s.tree.heading("a", text="Nombre")
        s.tree.heading("b", text="Valor")
        s.tree.column("a", width=190)
        s.tree.column("b", width=70, anchor="e")
        s.tree.pack(fill="both", expand=True)
        s.tree.tag_configure("odd", background=SOFT)
        s.tree.bind("<Double-1>", s._doble)
        s.tree.bind("<<TreeviewSelect>>", s._una)
        s.volver = Boton(der, "Ver ranking", lambda: app.set_pais_mapa(None))

    def _una(s, e):
        sel = s.tree.selection()
        if sel and not s.app.sel_pais:
            s.app.set_pais_mapa(sel[0])

    def _doble(s, e):
        sel = s.tree.selection()
        if sel and s.app.sel_pais:
            s.app.select_species(sel[0], ir=True)

    def refresh(s):
        a = s.app
        cnt = conteo_por_pais(a.filtered)
        if a.sel_pais not in cnt:
            a.sel_pais = None
        s.mapa.set(cnt, a.sel_pais)
        s.tree.delete(*s.tree.get_children())
        if a.sel_pais:
            lista = sorted(cnt[a.sel_pais], key=lambda x: -x["completeness"])
            s.tit.config(text=PAISES_ES.get(a.sel_pais, a.sel_pais))
            s.sub.config(text=f"{len(lista)} especies registradas · doble clic para abrir la ficha")
            s.tree.heading("a", text="Especie")
            s.tree.heading("b", text="Compl.")
            for i, sp in enumerate(lista):
                s.tree.insert("", "end", iid=sp["id"], values=(sp["scientific"], f"{sp['completeness']}%"), tags=("odd",) if i % 2 else ())
            s.volver.pack(anchor="e", pady=(8, 0))
        else:
            s.tit.config(text="Países con mayor riqueza")
            s.sub.config(text="Selecciona un país en el mapa o en la lista")
            s.tree.heading("a", text="País")
            s.tree.heading("b", text="Especies")
            for i, (p, v) in enumerate(sorted(cnt.items(), key=lambda kv: (-len(kv[1]), kv[0]))):
                s.tree.insert("", "end", iid=p, values=(PAISES_ES.get(p, p), len(v)), tags=("odd",) if i % 2 else ())
            s.volver.pack_forget()

    def on_show(s):
        s.refresh()


class PaginaCalidad(Pagina):
    def __init__(s, parent, app):
        super().__init__(parent, app)
        s.columnconfigure(0, weight=3)
        s.columnconfigure(1, weight=2)
        s.rowconfigure(0, weight=1)
        izq = tarjeta(s)
        izq.grid(row=0, column=0, sticky="nsew", padx=(0, 7))
        titulo_seccion(izq, "Campos completos vs. pendientes por especie", "Clic en una barra para abrir la ficha y sus campos por completar").pack(anchor="w")
        s.apil = BarrasApiladas(izq, lambda sid: app.select_species(sid, ir=True))
        s.apil.pack(fill="both", expand=True, pady=(6, 0))
        der = tarjeta(s)
        der.grid(row=0, column=1, sticky="nsew", padx=(7, 0))
        titulo_seccion(der, "Cobertura por módulo de ficha", "Promedio de los 50 campos estructurados en la selección activa").pack(anchor="w")
        s.dom = BarrasDominio(der)
        s.dom.pack(fill="x", pady=(10, 0))
        tk.Frame(der, bg=LINE, height=1).pack(fill="x", pady=12)
        Etq(der, text="SÍNTESIS RÁPIDA DE LA SELECCIÓN ACTIVA", font=(FUENTE, 8, "bold"), fg=BOT).pack(anchor="w")
        s.lbl_sintesis = Etq(der, text="", font=(FUENTE, 9), fg=INK, wraplength=340, justify="left")
        s.lbl_sintesis.pack(anchor="w", pady=(4, 8))

        fila_exp = Fondo(der)
        fila_exp.pack(anchor="w", pady=(2, 8))
        Boton(fila_exp, "Excel (.xlsx)", lambda: app.exportar_formato("xlsx"), primario=True).pack(side="left", padx=(0, 6))
        Boton(fila_exp, "Reporte (.md)", lambda: app.exportar_formato("md")).pack(side="left", padx=(0, 6))
        Boton(fila_exp, "Paquete completo", app.exportar_lote).pack(side="left")

        tk.Frame(der, bg=LINE, height=1).pack(fill="x", pady=8)
        Etq(der, text="PROTOCOLO DE CURACIÓN COLABORATIVA (SQLITE)", font=(FUENTE, 8, "bold"), fg=MUTED).pack(anchor="w")
        Etq(der, text="Cada ficha lista los campos aún desconocidos. Cualquier investigador puede aportar un dato; "
                           "se almacena directamente en SQLite y un revisor puede aprobarlo o revertirlo en la pestaña Catálogo.",
            font=(FUENTE, 9), fg=INK, wraplength=330, justify="left").pack(anchor="w", pady=(4, 0))

    def refresh(s):
        s.apil.set(s.app.filtered, s.app.sel_id)
        s.dom.set(s.app.filtered)
        sin = calcular_sintesis(s.app.filtered, len(s.app.data), s.app.valores(), s.app.cola)
        cal = sin["calidad"]
        cob_min = min(sin["cobertura_campos"], key=lambda x: x["cobertura_pct"]) if sin["cobertura_campos"] else None
        brecha = f"{cob_min['etiqueta']} ({cob_min['cobertura_pct']}%)" if cob_min else "—"
        s.lbl_sintesis.config(
            text=(
                f"• Registros activos: {sin['total_filtrados']} de {sin['total_base']} ({sin['porcentaje_muestra']}%)\n"
                f"• Completitud media: {cal['completitud_promedio']}% ({cal['campos_completos_promedio']}/{TOTAL_CAMPOS} campos)\n"
                f"• Alta calidad (≥60%): {cal['registros_alta_calidad']} especies ({cal['pct_alta_calidad']}%)\n"
                f"• Menor cobertura actual: {brecha}"
            )
        )

    def on_show(s):
        s.refresh()


class PaginaCatalogo(Pagina):
    COLS = [("scientific", "Especie", 190), ("family", "Familia", 110), ("attr", "Atributos", 150),
            ("completeness", "Compl.", 60), ("countries", "Países", 55)]

    def __init__(s, parent, app):
        super().__init__(parent, app)
        s.app, s.orden, s.desc, s.cur = app, "completeness", True, None
        s.columnconfigure(0, weight=3)
        s.columnconfigure(1, weight=2, minsize=380)
        s.rowconfigure(0, weight=1)
        izq = tarjeta(s)
        izq.grid(row=0, column=0, sticky="nsew", padx=(0, 7))
        cab = Fondo(izq)
        cab.pack(fill="x")
        titulo_seccion(cab, "Catálogo de especies", "Clic en una columna para ordenar · selecciona una fila para ver la ficha").pack(side="left")
        s.cuenta = Etq(cab, text="", font=(FUENTE, 9), fg=MUTED)
        s.cuenta.pack(side="right")
        s.tree = ttk.Treeview(izq, columns=[c[0] for c in s.COLS], show="headings", selectmode="browse")
        for k, t, w in s.COLS:
            s.tree.heading(k, text=t, command=lambda k=k: s.ordenar(k))
            s.tree.column(k, width=w, anchor="e" if k in ("completeness", "countries") else "w")
        sb = ttk.Scrollbar(izq, orient="vertical", command=s.tree.yview)
        s.tree.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y", pady=(8, 0))
        s.tree.pack(fill="both", expand=True, pady=(8, 0))
        s.tree.tag_configure("odd", background=SOFT)
        s.tree.bind("<<TreeviewSelect>>", s._sel)
        s._construir_inspector()

    def _construir_inspector(s):
        c = tarjeta(s)
        c.grid(row=0, column=1, sticky="nsew", padx=(7, 0))
        s.rango = Etq(c, text="", font=(FUENTE, 8, "bold"), fg=MUTED)
        s.rango.pack(anchor="w")
        s.nombre = Etq(c, text="Selecciona una especie", font=(TITULO, 16, "bold", "italic"), fg=BOSQUE)
        s.nombre.pack(anchor="w")
        s.comun = Etq(c, text="", font=(FUENTE, 10), fg=MUTED)
        s.comun.pack(anchor="w")
        s.badges = Fondo(c)
        s.badges.pack(anchor="w", pady=6)
        fila = Fondo(c)
        fila.pack(fill="x")
        Etq(fila, text="Completitud de la ficha", font=(FUENTE, 9, "bold"), fg=INK).pack(side="left")
        s.ratio = Etq(fila, text="", font=(FUENTE, 9), fg=MUTED)
        s.ratio.pack(side="right")
        s.prog = BarraProgreso(c)
        s.prog.pack(fill="x", pady=(2, 8))
        Etq(c, text="Campos pendientes de curación", font=(FUENTE, 9, "bold"), fg=INK).pack(anchor="w")
        s.faltan = Etq(c, text="", font=(FUENTE, 9), fg=MUTED, justify="left", wraplength=360, anchor="w")
        s.faltan.pack(anchor="w", fill="x")
        s.paises = Etq(c, text="", font=(FUENTE, 9), fg=MUTED, justify="left", wraplength=360)
        s.paises.pack(anchor="w", pady=(6, 0))
        tk.Frame(c, bg=LINE, height=1).pack(fill="x", pady=8)
        Etq(c, text="Proponer una corrección", font=(TITULO, 11, "bold"), fg=BOSQUE).pack(anchor="w")
        s.v_campo, s.v_valor, s.v_autor = tk.StringVar(), tk.StringVar(), tk.StringVar()
        s.cb_campo = Combo(c, textvariable=s.v_campo, state="readonly")
        s.cb_campo.pack(fill="x", pady=(4, 4))
        campo(c, textvariable=s.v_valor).pack(fill="x", pady=2)
        campo(c, textvariable=s.v_autor).pack(fill="x", pady=2)
        Etq(c, text="Campo · Valor propuesto (arriba) · Autor (abajo)", font=(FUENTE, 8), fg=MUTED).pack(anchor="w")
        s.aviso = Etq(c, text="", font=(FUENTE, 9, "bold"), fg=PINE, anchor="w")
        s.aviso.pack(fill="x")
        Boton(c, "Enviar corrección", s.enviar, primario=True).pack(anchor="w", pady=(4, 6))
        Etq(c, text="Cola de revisión (SQLite)", font=(FUENTE, 9, "bold"), fg=INK).pack(anchor="w")
        s.cola = ttk.Treeview(c, columns=("e", "c", "s"), show="headings", height=4, selectmode="browse")
        for k, t, w in (("e", "Especie", 120), ("c", "Campo", 130), ("s", "Estado", 80)):
            s.cola.heading(k, text=t)
            s.cola.column(k, width=w)
        s.cola.pack(fill="x", pady=(2, 4))
        bt = Fondo(c)
        bt.pack(anchor="w")
        Boton(bt, "Aprobar / revertir", s.alternar).pack(side="left", padx=(0, 6))
        Boton(bt, "Vaciar cola", s.vaciar).pack(side="left")

    def mostrar(s, sp):
        s.cur = sp
        if not sp:
            s.nombre.config(text="Sin resultados")
            return
        s.rango.config(text=f"{sp['rank'].upper()} · SQLITE / TREFLE")
        s.nombre.config(text=sp["scientific"])
        s.comun.config(text=f"{sp['commonEs']} ({sp['commonEn']}) · {sp['family']}")
        for w in s.badges.winfo_children():
            w.destroy()
        for txt, on in (("Comestible", sp["edible"]), ("Hortaliza", sp["vegetable"]), ("Con imagen", sp["hasImage"])):
            tk.Label(s.badges, text=txt, font=(FUENTE, 8, "bold"), padx=8, pady=2,
                     bg=ICY if on else SOFT, fg=BOSQUE if on else DUSTY).pack(side="left", padx=(0, 4))
        s.ratio.config(text=f"{sp['completeFields']} completos · {sp['pendingFields']} pendientes ({sp['completeness']}%)")
        s.prog.set(sp["completeFields"] / TOTAL_CAMPOS)
        s.faltan.config(text="\n".join("• " + m for m in sp["missingList"]) or "Sin campos pendientes en la muestra 🎉")
        s.paises.config(text="Países: " + ", ".join(PAISES_ES.get(p, p) for p in sp["countries"]))
        s.cb_campo.config(values=sp["missingList"])
        s.v_campo.set(sp["missingList"][0] if sp["missingList"] else "")

    def enviar(s):
        sp = s.cur
        campo_, valor, autor = s.v_campo.get(), s.v_valor.get().strip(), s.v_autor.get().strip()
        if not sp or not campo_ or not valor or not autor:
            s.aviso.config(text="Completa campo, valor y autor.", fg=ERROR)
            return
        if any(c["speciesId"] == sp["id"] and c["field"] == campo_ for c in s.app.cola):
            s.aviso.config(text="Ese campo ya está en la cola.", fg=ERROR)
            return
        nuevo = {
            "id": int(time.time() * 1000),
            "speciesId": sp["id"],
            "field": campo_,
            "value": valor,
            "author": autor,
            "status": "pending",
        }
        s.app.db.insertar_correccion(nuevo)
        s.app.cola.append(nuevo)
        s.v_valor.set("")
        s.aviso.config(text="Guardada en SQLite · pendiente de revisión.", fg=PINE)
        s.app.recomputar()

    def alternar(s):
        sel = s.cola.selection()
        if not sel:
            s.aviso.config(text="Selecciona un envío de la cola.", fg=ERROR)
            return
        for c in s.app.cola:
            if str(c["id"]) == sel[0]:
                c["status"] = "pending" if c["status"] == "approved" else "approved"
                s.app.db.actualizar_estado_correccion(c["id"], c["status"])
        s.app.recomputar()

    def vaciar(s):
        s.app.db.vaciar_correcciones()
        s.app.cola.clear()
        s.aviso.config(text="Cola vaciada en SQLite.", fg=PINE)
        s.app.recomputar()

    def ordenar(s, k):
        s.desc = not s.desc if s.orden == k else (k in ("completeness", "countries"))
        s.orden = k
        s.refresh()

    def _sel(s, e):
        sel = s.tree.selection()
        if sel and sel[0] != s.app.sel_id:
            s.app.select_species(sel[0])

    def refresh(s):
        L = list(s.app.filtered)
        clave = {"scientific": lambda x: x["scientific"], "family": lambda x: x["family"],
                 "attr": lambda x: (x["vegetable"], x["edible"], x["hasImage"]),
                 "completeness": lambda x: x["completeness"], "countries": lambda x: len(x["countries"])}[s.orden]
        L.sort(key=clave, reverse=s.desc)
        for k, t, w in s.COLS:
            s.tree.heading(k, text=t + ((" ▼" if s.desc else " ▲") if k == s.orden else ""))
        s.tree.delete(*s.tree.get_children())
        for i, sp in enumerate(L):
            attr = " · ".join(t for t, on in (("Comestible", sp["edible"]), ("Hortaliza", sp["vegetable"]), ("Imagen", sp["hasImage"])) if on) or "—"
            s.tree.insert("", "end", iid=sp["id"], values=(sp["scientific"], sp["family"], attr, f"{sp['completeness']}%", len(sp["countries"])),
                          tags=("odd",) if i % 2 else ())
        s.cuenta.config(text=f"Mostrando {len(L)} de {len(s.app.data)} especies")
        ids = [x["id"] for x in L]
        if s.app.sel_id not in ids and ids:
            s.app.sel_id = ids[0]
        if s.app.sel_id in ids:
            s.tree.selection_set(s.app.sel_id)
            s.tree.see(s.app.sel_id)
        s.mostrar(next((x for x in s.app.data if x["id"] == s.app.sel_id), None) if ids else None)
        s.cola.delete(*s.cola.get_children())
        nombres = {x["id"]: x["scientific"] for x in s.app.data}
        for c in s.app.cola:
            s.cola.insert("", "end", iid=str(c["id"]), values=(nombres.get(c["speciesId"], "?"), c["field"],
                                                                "✔ aprobada" if c["status"] == "approved" else "⏳ pendiente"))

    def on_show(s):
        s.refresh()


# ═══════════════════════════════════════════════════════════════════════
# 10. VENTANA PRINCIPAL
# ═══════════════════════════════════════════════════════════════════════
class App(tk.Tk):
    NOMBRES = ["Resumen", "Taxonomía", "Pivote", "Mapa", "Calidad", "Catálogo"]

    def __init__(s):
        super().__init__()
        s.withdraw()
        s.title("HerbarioData · Explorador de Biodiversidad Vegetal")
        w = min(1440, s.winfo_screenwidth() - 60)
        h = min(900, s.winfo_screenheight() - 100)
        s.geometry(f"{w}x{h}+{max(0, (s.winfo_screenwidth() - w) // 2)}+{max(0, (s.winfo_screenheight() - h) // 3)}")
        s.minsize(min(1180, w), min(740, h))
        s.configure(bg=CREMA)
        elegir_fuentes()
        s._estilos()
        MOTOR.iniciar(s, w, h)
        s.deiconify()
        s.update()
        s.escenario = Escenario(s)
        s.escenario.place(x=0, y=0, relwidth=1, relheight=1)
        s.splash = Pantalla(s)
        s.db = BaseDatosHerbario(RUTA_DB)
        s.origen_datos = "SQLite local"
        s.paginas_api = 1
        s.cola, s.sel_id, s.sel_pais, s._job, s._reconf, s._errores = [], None, None, None, None, 0
        s.paginas, s.actual, s._guardado = {}, "Resumen", {}
        s._t0, s._i = time.time(), 0
        s._pasos = [
            ("Conectando SQLite y API Trefle…", s._p_datos),
            ("Preparando la cabecera…", s._p_cabecera),
            ("Armando los filtros…", s._p_filtros),
            ("Montando la navegación…", s._p_nav),
            ("Construyendo los paneles…", s._p_paginas),
            ("Calculando indicadores…", s.refrescar),
            ("Pintando el cristal…", s._p_cristal),
            ("¡Todo listo!", lambda: None),
        ]
        s.after(120, s._siguiente)

    def _siguiente(s):
        if s._i >= len(s._pasos):
            return s._terminar()
        msg, fn = s._pasos[s._i]
        s.splash.fijar(s._i / len(s._pasos), msg)
        s.update_idletasks()
        try:
            fn()
        except Exception as e:
            traceback.print_exc()
            messagebox.showerror("HerbarioData", f"No se pudo iniciar la aplicación:\n\n{e}")
            s.destroy()
            return
        s._i += 1
        s.splash.fijar(s._i / len(s._pasos))
        s.after(45, s._siguiente)

    def _terminar(s):
        resto = int(SPLASH_MIN_MS - (time.time() - s._t0) * 1000)
        if resto > 0:
            s.after(min(resto, 120), s._terminar)
            return
        s.splash.fijar(1.0, "¡Todo listo!")
        s.after(450, lambda: s.splash.salir(s._arranque))

    def _arranque(s):
        s.toast_lbl = tk.Label(s, text="", bg=BOSQUE, fg=CREMA, font=(FUENTE, 10, "bold"), padx=18, pady=9)
        s.bind("<Control-f>", lambda e: s.e_buscar.focus_set())
        s.bind("<Escape>", lambda e: s.limpiar())
        for i, n in enumerate(s.NOMBRES):
            s.bind(f"<Control-Key-{i + 1}>", lambda e, n=n: s.goto(n))
        s.bind("<Configure>", s._on_conf)
        s.protocol("WM_DELETE_WINDOW", s._cerrar)
        s.paginas[s.actual].on_show()
        if not MOTOR.ok:
            s.toast("Tip: instala Pillow (pip install pillow) para el fondo de acuarela y el cristal")

    def _estilos(s):
        st = ttk.Style(s)
        st.theme_use("clam")
        st.configure("Treeview", background=PAPEL, fieldbackground=PAPEL, foreground=INK, rowheight=28,
                     borderwidth=0, font=(FUENTE, 10))
        st.configure("Treeview.Heading", background="#E4DAC4", foreground=BOSQUE, font=(FUENTE, 10, "bold"),
                     relief="flat", padding=6)
        st.map("Treeview", background=[("selected", BOSQUE)], foreground=[("selected", CREMA)])
        st.map("Treeview.Heading", background=[("active", DUSTY)])
        st.configure("TCombobox", fieldbackground=PAPEL, background=SOFT, foreground=INK, arrowcolor=BOSQUE,
                     bordercolor=DUSTY, lightcolor=PAPEL, darkcolor=PAPEL, padding=4)
        st.map("TCombobox", fieldbackground=[("readonly", PAPEL)], selectbackground=[("readonly", PAPEL)],
               selectforeground=[("readonly", INK)])
        st.configure("Suave.TCombobox", fieldbackground=PAPEL, background=PAPEL, foreground=INK, arrowcolor=BOSQUE,
                     bordercolor=PAPEL, lightcolor=PAPEL, darkcolor=PAPEL, borderwidth=0, padding=4, arrowsize=14)
        st.map("Suave.TCombobox", fieldbackground=[("readonly", PAPEL)], background=[("active", PAPEL), ("readonly", PAPEL)],
               bordercolor=[("focus", PAPEL)], lightcolor=[("focus", PAPEL)], darkcolor=[("focus", PAPEL)],
               selectbackground=[("readonly", PAPEL)], selectforeground=[("readonly", INK)])
        st.configure("Vertical.TScrollbar", background=DUSTY, troughcolor=SOFT, bordercolor=PAPEL, arrowcolor=BOSQUE)
        s.option_add("*TCombobox*Listbox.background", PAPEL)
        s.option_add("*TCombobox*Listbox.foreground", INK)
        s.option_add("*TCombobox*Listbox.selectBackground", BOSQUE)
        s.option_add("*TCombobox*Listbox.selectForeground", CREMA)
        s.option_add("*TCombobox*Listbox.font", (FUENTE, 10))

    def _p_datos(s):
        s.base, s.origen_datos = cargar_datos(s.db)
        s._guardado = s.db.leer_estado()
        s.cola = s.db.obtener_correcciones()
        s.data = [aplicar_correcciones(x, s.cola) for x in s.base]
        s.filtered = list(s.data)
        s.sel_id = s.data[0]["id"] if s.data else None

    def _p_cabecera(s):
        s.cab = Vidrio(s.escenario, radio=24, padx=24, pady=14)
        s.cab.pack(fill="x", padx=26, pady=(22, 6))
        izq = Fondo(s.cab)
        izq.pack(side="left")
        if MOTOR.ok:
            s._logo = ImageTk.PhotoImage(logo_pil(54))
            Etq(izq, image=s._logo).pack(side="left", padx=(0, 10))
        txt = Fondo(izq)
        txt.pack(side="left")
        Etq(txt, text="HERBARIODATA · ÍNDICE BOTÁNICO TREFLE + SQLITE", font=(FUENTE, 8, "bold"), fg=BOT).pack(anchor="w")
        s.h1 = Etq(txt, text="Explorador de Biodiversidad Vegetal y Calidad Taxonómica", font=(TITULO, 21, "bold"),
                   fg=BOSQUE)
        s.h1.pack(anchor="w")
        Etq(txt, text="Panel analítico para segmentar registros botánicos, auditar campos pendientes y cartografiar especies.",
            font=(FUENTE, 10), fg=MUTED).pack(anchor="w")
        der = Fondo(s.cab)
        der.pack(side="right")
        fila = Fondo(der)
        fila.pack(anchor="e")
        Boton(fila, "⭱  Ingestar archivo", s.importar_archivo).pack(side="left", padx=(0, 8))
        Boton(fila, "⟳  Sincronizar API", s.sincronizar_api).pack(side="left", padx=(0, 8))
        Boton(fila, "↺  Restablecer filtros", s.limpiar).pack(side="left", padx=(0, 8))
        Boton(fila, "⭳  Exportar CSV filtrado", s.exportar, primario=True).pack(side="left")
        s.lbl_estado_fuente = Etq(
            der,
            text=f"{s.origen_datos}  (Ctrl+F busca · Esc limpia)",
            font=(FUENTE, 8),
            fg=MUTED,
        )
        s.lbl_estado_fuente.pack(anchor="e", pady=(8, 0))

    def _p_filtros(s):
        s.cuerpo = Fondo(s.escenario)
        s.cuerpo.pack(fill="both", expand=True, padx=10, pady=(0, 6))
        s.cuerpo.columnconfigure(1, weight=1)
        s.cuerpo.rowconfigure(0, weight=1)
        s._panel_filtros(s.cuerpo, s._guardado.get("filtros", {}))
        s.der = Fondo(s.cuerpo)
        s.der.grid(row=0, column=1, sticky="nsew")
        s.der.columnconfigure(0, weight=1)
        s.der.rowconfigure(1, weight=1)

    def _p_nav(s):
        s.tabs = BarraNav(s.der, s.NOMBRES, s.goto)
        s.tabs.grid(row=0, column=0, sticky="w", padx=(16, 0), pady=(16, 0))
        Etq(s.der, text="Ctrl+1…6 cambia de pestaña", font=(FUENTE, 8), fg=MUTED).grid(
            row=0, column=0, sticky="e", padx=(0, 18), pady=(16, 0))
        s.cont = Fondo(s.der)
        s.cont.grid(row=1, column=0, sticky="nsew")
        s.cont.columnconfigure(0, weight=1)
        s.cont.rowconfigure(0, weight=1)

    def _p_paginas(s):
        clases = [PaginaResumen, PaginaTaxonomia, PaginaPivote, PaginaMapa, PaginaCalidad, PaginaCatalogo]
        s.paginas = {n: c(s.cont, s) for n, c in zip(s.NOMBRES, clases)}
        for p in s.paginas.values():
            p.grid(row=0, column=0, sticky="nsew")
        guardada = s._guardado.get("pestana")
        s.actual = guardada if guardada in s.NOMBRES else "Resumen"
        s.tabs.select(s.NOMBRES.index(s.actual), animar=False)
        s.paginas[s.actual].tkraise()

    def _p_cristal(s):
        s.vidriar()
        real = s.actual
        try:
            for n, p in s.paginas.items():
                if n != real:
                    s.actual, p._sucia = n, False
                    s.vidriar(p)
        finally:
            s.actual = real

    def vidriar(s, raiz=None):
        if not MOTOR.ok:
            return
        s.update_idletasks()
        W, H = s.winfo_width(), s.winfo_height()
        MOTOR.rx, MOTOR.ry = s.winfo_rootx(), s.winfo_rooty()
        if (W, H) != MOTOR.tam and W > 300 and H > 300:
            MOTOR.preparar(W, H)
        s._recorrer(raiz or s.escenario)

    def _recorrer(s, w):
        if isinstance(w, Pagina) and w is not s.paginas.get(s.actual):
            w._sucia = True
            return
        f = getattr(w, "construir", None)
        if f is not None:
            try:
                f()
            except Exception:
                s._errores += 1
                if s._errores <= 3:
                    traceback.print_exc()
        for c in w.winfo_children():
            s._recorrer(c)

    def _on_conf(s, e):
        if e.widget is not s:
            return
        if s._reconf:
            s.after_cancel(s._reconf)
        s._reconf = s.after(160, s._reconstruir)

    def _reconstruir(s):
        s._reconf = None
        s.vidriar()

    def _panel_filtros(s, parent, ini):
        p = Vidrio(parent, radio=22, padx=16, pady=14, width=290)
        p.grid(row=0, column=0, sticky="ns", padx=(16, 0), pady=16)
        p.grid_propagate(False)
        p.pack_propagate(False)
        titulo_seccion(p, "Consulta multicriterio", "Todos los filtros se combinan entre sí").pack(anchor="w")
        s.n_activos = Etq(p, text="Sin restricciones activas", font=(FUENTE, 9, "bold"), fg=BOT)
        s.n_activos.pack(anchor="w", pady=(2, 8))
        base = dict(FILTROS_BASE)
        base.update({k: v for k, v in ini.items() if k in base})
        s.f = {"search": tk.StringVar(value=base["search"]), "family": tk.StringVar(value=base["family"]),
               "rank": tk.StringVar(value=base["rank"]), "country": tk.StringVar(value=base["country"]),
               "sort": tk.StringVar(value=base["sort"]), "images": tk.BooleanVar(value=base["images"]),
               "edible": tk.BooleanVar(value=base["edible"]), "veg": tk.BooleanVar(value=base["veg"]),
               "high": tk.BooleanVar(value=base["high"])}
        lab = lambda t: Etq(p, text=t, font=(FUENTE, 9, "bold"), fg=INK).pack(anchor="w", pady=(8, 2))
        lab("Nombre científico o común")
        s.e_buscar = campo(p, textvariable=s.f["search"])
        s.e_buscar.pack(fill="x")
        fams = ["Todas"] + sorted({x["family"] for x in s.base})
        lab("Familia botánica")
        s.cb_familia = Combo(p, textvariable=s.f["family"], values=fams, state="readonly")
        s.cb_familia.pack(fill="x")
        lab("Rango taxonómico")
        Combo(p, textvariable=s.f["rank"], values=["Todos"] + [r[0] for r in RANGOS], state="readonly").pack(fill="x")
        lab("País de distribución")
        s.cb_pais = Combo(p, state="readonly")
        paises = sorted({c for x in s.base for c in x["countries"]}, key=lambda c: PAISES_ES.get(c, c))
        s.cb_pais.config(values=["Todos"] + [PAISES_ES.get(c, c) for c in paises])
        s._es2en = {PAISES_ES.get(c, c): c for c in paises}
        s.cb_pais.set(PAISES_ES.get(base["country"], base["country"]))
        s.cb_pais.pack(fill="x")
        s.cb_pais.bind("<<ComboboxSelected>>", lambda e: s.f["country"].set(s._es2en.get(s.cb_pais.get(), "Todos")))
        lab("Ordenamiento")
        s.cb_orden = Combo(p, values=list(ORDENES.values()), state="readonly")
        s.cb_orden.set(ORDENES[base["sort"]])
        s.cb_orden.pack(fill="x")
        s.cb_orden.bind("<<ComboboxSelected>>",
                        lambda e: s.f["sort"].set(next(k for k, v in ORDENES.items() if v == s.cb_orden.get())))
        lab("Solo mostrar")
        s.chips = {}
        for k, t in (("images", "Con imagen"), ("edible", "Comestibles"), ("veg", "Hortalizas"),
                     ("high", "Completitud ≥ 60%")):
            ch = Chip(p, t, s.f[k])
            ch.pack(anchor="w", pady=2)
            s.chips[k] = (ch, t)
            ch.sync()
        Boton(p, "Limpiar consulta", s.limpiar).pack(anchor="w", pady=(14, 0))
        s.resultado = Etq(p, text="", font=(TITULO, 12, "bold"), fg=BOSQUE, justify="left")
        s.resultado.pack(anchor="w", pady=(14, 0))
        for v in s.f.values():
            v.trace_add("write", lambda *a: s._pedir())

    def _actualizar_opciones_filtros(s):
        fams = ["Todas"] + sorted({x["family"] for x in s.base})
        s.cb_familia.config(values=fams)
        if s.f["family"].get() not in fams:
            s.f["family"].set("Todas")
        paises = sorted({c for x in s.base for c in x["countries"]}, key=lambda c: PAISES_ES.get(c, c))
        s.cb_pais.config(values=["Todos"] + [PAISES_ES.get(c, c) for c in paises])
        s._es2en = {PAISES_ES.get(c, c): c for c in paises}

    def importar_archivo(s):
        if not INGESTA_OK:
            messagebox.showerror(
                "Error de ingesta",
                "No se encontró el módulo ingesta.py junto a la aplicación.",
                parent=s,
            )
            return
        ruta = filedialog.askopenfilename(
            title="Seleccionar banco de especies",
            filetypes=[
                ("Bancos soportados", "*.json *.jsonl *.csv"),
                ("JSON", "*.json"),
                ("JSONL", "*.jsonl"),
                ("CSV", "*.csv"),
            ],
        )
        if not ruta:
            return
        try:
            validos, rep = ingerir(ruta)
        except IngestaError as exc:
            messagebox.showerror("Error de ingesta", str(exc), parent=s)
            return

        if validos:
            s.db.guardar_especies(validos, fuente="ingesta_archivo")
        s.base = s.db.obtener_especies()
        s.origen_datos = f"Ingesta archivo ({rep.aceptados} válidos / {rep.rechazados} rechazados)"
        s._actualizar_opciones_filtros()
        s.lbl_estado_fuente.config(text=f"{s.origen_datos}  (Ctrl+F busca · Esc limpia)")
        s.recomputar()
        s.toast(s.origen_datos)
        messagebox.showinfo("Reporte de ingesta", rep.resumen(), parent=s)

    def sincronizar_api(s):
        pages = simpledialog.askinteger(
            "Sincronizar con Trefle",
            "¿Cuántas páginas de Trefle deseas sincronizar? (ej. 1, 3, 5 · máx. 50):",
            initialvalue=s.paginas_api,
            minvalue=1,
            maxvalue=50,
            parent=s,
        )
        if pages is None:
            return
        s.paginas_api = pages
        s.base, s.origen_datos = cargar_datos(s.db, pages=pages, forzar_api=True)
        s._actualizar_opciones_filtros()
        s.lbl_estado_fuente.config(text=f"{s.origen_datos}  (Ctrl+F busca · Esc limpia)")
        s.recomputar()
        s.toast(s.origen_datos)

    def valores(s):
        return {k: v.get() for k, v in s.f.items()}

    def _pedir(s):
        if s._job:
            s.after_cancel(s._job)
        s._job = s.after(120, s.refrescar)

    def refrescar(s):
        s._job = None
        s.filtered = filtrar(s.data, s.valores())
        n = restricciones_activas(s.valores())
        s.n_activos.config(text="Sin restricciones activas" if not n else f"{n} restricción(es) activa(s)")
        s.resultado.config(text=f"{len(s.filtered)} de {len(s.data)}\nespecies coinciden")
        cuentas = {"images": sum(1 for x in s.data if x["hasImage"]), "edible": sum(1 for x in s.data if x["edible"]),
                   "veg": sum(1 for x in s.data if x["vegetable"]), "high": sum(1 for x in s.data if x["completeness"] >= 60)}
        for k, (ch, t) in s.chips.items():
            ch.set_texto(f"{t}  ({cuentas[k]})")
        if s.sel_id not in [x["id"] for x in s.filtered] and s.filtered:
            s.sel_id = s.filtered[0]["id"]
        s.paginas[s.actual].on_show()

    def recomputar(s):
        s.data = [aplicar_correcciones(x, s.cola) for x in s.base]
        s.refrescar()

    def goto(s, nombre):
        if nombre == s.actual:
            return
        p = s.paginas[nombre]
        s.actual = nombre
        s.tabs.select(s.NOMBRES.index(nombre))
        if p._sucia:
            p._sucia = False
            s.vidriar(p)
        p.on_show()
        s.update_idletasks()
        p.tkraise()

    def select_species(s, sid, ir=False):
        s.sel_id = sid
        if ir:
            s.goto("Catálogo")
            s.paginas["Catálogo"].refresh()
        else:
            s.paginas["Catálogo"].mostrar(next((x for x in s.data if x["id"] == sid), None))

    def set_familia(s, fam):
        s.f["family"].set("Todas" if s.f["family"].get() == fam else fam)

    def set_rango(s, r):
        s.f["rank"].set("Todos" if s.f["rank"].get() == r else r)

    def set_pais(s, nombre_es):
        en = s._es2en.get(nombre_es, "Todos")
        nuevo = "Todos" if s.f["country"].get() == en else en
        s.cb_pais.set(PAISES_ES.get(nuevo, nuevo))
        s.f["country"].set(nuevo)

    def set_pais_mapa(s, pais):
        s.sel_pais = pais
        s.paginas["Mapa"].refresh()

    def limpiar(s):
        for k, v in FILTROS_BASE.items():
            s.f[k].set(v)
        s.cb_pais.set("Todos")
        s.cb_orden.set(ORDENES["complete"])
        s.sel_pais = None
        s.toast("Consulta restablecida")

    def exportar(s):
        s.exportar_formato("csv")

    def exportar_formato(s, formato="csv"):
        sintesis = calcular_sintesis(s.filtered, len(s.data), s.valores(), s.cola)
        opciones = {
            "csv": (".csv", "especies_limpias.csv", [("CSV limpio (UTF-8)", "*.csv")]),
            "xlsx": (".xlsx", "reporte_herbario.xlsx", [("Libro Excel", "*.xlsx")]),
            "json": (".json", "sintesis_herbario.json", [("JSON analítico", "*.json")]),
            "md": (".md", "reporte_herbario.md", [("Reporte Markdown", "*.md")]),
        }
        ext, nombre_ini, tipos = opciones[formato]
        ruta = filedialog.asksaveasfilename(defaultextension=ext, initialfile=nombre_ini, filetypes=tipos)
        if not ruta:
            return
        try:
            if formato == "csv":
                exportar_csv_limpio(ruta, s.filtered, PAISES_ES)
            elif formato == "xlsx":
                exportar_excel_reporte(ruta, s.filtered, sintesis, PAISES_ES)
            elif formato == "json":
                exportar_json_analitico(ruta, s.filtered, sintesis)
            elif formato == "md":
                exportar_reporte_markdown(ruta, sintesis, s.filtered, PAISES_ES)
            s.toast(f"Exportado ({formato.upper()}): {sintesis['total_filtrados']} registros")
        except Exception as exc:
            messagebox.showwarning("Exportación HerbarioData", str(exc), parent=s)

    def exportar_lote(s):
        carpeta = filedialog.askdirectory(title="Seleccionar carpeta para paquete de análisis y reporte")
        if not carpeta:
            return
        sintesis = calcular_sintesis(s.filtered, len(s.data), s.valores(), s.cola)
        archivos = exportar_paquete_completo(carpeta, s.filtered, sintesis, PAISES_ES)
        nombres = "\n".join(f"• {os.path.basename(a)}" for a in archivos)
        s.toast(f"Paquete exportado ({len(archivos)} archivos)")
        messagebox.showinfo(
            "Síntesis y exportación completada",
            f"Se generaron {len(archivos)} archivos limpios para {sintesis['total_filtrados']} especies:\n\n{nombres}",
            parent=s,
        )

    def toast(s, msg):
        s.toast_lbl.config(text=msg)
        s.toast_lbl.place(relx=0.5, rely=1.05, anchor="s")
        s.toast_lbl.lift()
        tween(s.toast_lbl, 350, lambda t: s.toast_lbl.place(relx=0.5, rely=1.05 - 0.09 * t, anchor="s"), key="in")
        s.after(2200, lambda: tween(s.toast_lbl, 300, lambda t: s.toast_lbl.place(relx=0.5, rely=0.96 + 0.09 * t, anchor="s"),
                                    end=s.toast_lbl.place_forget, key="in"))

    def _cerrar(s):
        try:
            s.db.guardar_estado(s.valores(), s.actual)
        except sqlite3.Error:
            pass
        s.destroy()


if __name__ == "__main__":
    App().mainloop()
