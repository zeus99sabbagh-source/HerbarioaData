[herbariodata_readme.md](https://github.com/user-attachments/files/35586183/herbariodata_readme.md)
# HerbarioData · Explorador de Biodiversidad Vegetal y Calidad Taxonómica 🌿

¡Bienvenido a **HerbarioData**! Esta es una aplicación de escritorio hecha en Python (`tkinter`) pensada para explorar especies vegetales, revisar qué tan completas están sus fichas taxonómicas, ver su distribución en el mapa y proponer mejoras de forma colaborativa.

## ¿Qué puedes hacer aquí? ✨

* **Resumen (`Resumen`):** Échale un vistazo rápido al panorama general con tarjetas de indicadores, una tira mensual de floración y actividad, un gráfico de dispersión entre completitud y países, y los países con mayor riqueza.

* **Taxonomía (`Taxonomía`):** Explora la jerarquía de rangos taxonómicos y compara familias botánicas en un gráfico interactivo. Haz clic en una barra o rango para filtrar al instante.

* **Tabla Pivote (`Pivote`):** Arma tus propias tablas dinámicas combinando filas, columnas y métricas (`Conteo de especies`, `% completitud promedio`, `Países promedio por especie`) con un mapa de calor fácil de leer.

* **Mapa (`Mapa`):** Recorre la distribución geográfica por país con burbujas interactivas y revisa la lista de especies registradas en cada lugar.

* **Calidad (`Calidad`):** Audita qué fichas tienen sus 50 campos completos y cuáles tienen pendientes, junto con el avance promedio por módulo.

* **Catálogo (`Catálogo`):** Navega por toda la tabla, ordena por la columna que prefieras, abre la ficha de cualquier especie, envía propuestas para completar campos faltantes y gestiona la cola de revisión (`aprobar / revertir` o `vaciar`).

* **Búsqueda y filtros combinados:** Filtra por nombre científico o común, familia, rango, país, orden o usa los chips rápidos (`Con imagen`, `Comestibles`, `Hortalizas`, `Completitud >= 60%`).

## Lo que necesitas antes de empezar 🛠️

* **Python 3.9 o superior:** Ya viene con `tkinter` y `sqlite3` listos en la mayoría de instalaciones.

* **Tu archivo de especies:** Ten a mano `datos_especies.json` en la misma carpeta que `herbario_app.py`.

* **Toque visual opcional — Pillow (`pip install pillow`):** Activa el fondo tipo acuarela, los paneles de cristal esmerilado, las sombras suaves y la barra con efecto neón. Si no lo instalas, la app igual funciona perfectamente en modo plano.

* **Fondos a tu gusto (opcional):** Si creas una carpeta `fondos/` junto al script con imágenes (`.png`, `.jpg`, `.jpeg`, `.webp`), se mezclarán sobre el fondo crema en lugar de las hojas generadas por código.

## Cómo ponerlo en marcha 🚀

1. Ve a la carpeta de tu proyecto desde tu terminal o PowerShell:

   ```bash
   cd /ruta/a/tu/proyecto
   ```

2. Si quieres los efectos visuales completos, instala `Pillow`:

   ```bash
   pip install pillow
   ```

3. Arranca la aplicación:

   ```bash
   python herbario_app.py
   ```

## Datos, API de Trefle y SQLite 💾

* **Listo para usar out of the box:** Por defecto, `cargar_datos()` lee `datos_especies.json`, guarda tus filtros, pestaña y cola de correcciones en `estado_herbario.json`, y te deja exportar lo que filtraste a `.csv`.

* **Conectar con la API de Trefle:** Puedes apuntar a la API (por ejemplo `https://trefle.io/api/v1/species`) y configurar tu token en la variable de entorno `TREFLE_TOKEN` (o en un archivo local como `config_trefle.json`) para traer y normalizar especies, conservando `datos_especies.json` como respaldo.

* **Guardar en SQLite:** Si prefieres una base de datos local en un solo archivo (`herbario.sqlite`), puedes almacenar allí especies, correcciones y estado usando `sqlite3`.

## Atajos de teclado prácticos ⌨️

| Atajo | ¿Qué hace? |
| :--- | :--- |
| `Ctrl + F` | Lleva el cursor directo a la barra de búsqueda |
| `Esc` | Limpia y restablece los filtros activos |
| `Ctrl + 1` a `Ctrl + 6` | Salta rápido entre las 6 pestañas |
