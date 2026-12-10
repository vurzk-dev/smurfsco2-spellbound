# Auditoría y Guía de Assets (`Spellbound/` vs `sspp/`)

Este documento detalla el contenido real de las carpetas **`Spellbound/`** y **`sspp/`**, su relación dentro del servidor ([app.py](app.py)), por qué las rutas directas con `sspp/...` fallaban anteriormente y qué archivos exclusivos aporta cada una.

---

## 📊 Resumen Comparativo

| Métrica | `Spellbound/` | `sspp/` |
| :--- | :---: | :---: |
| **Total de archivos** | `10,123` | `11,116` |
| **Tamaño en disco** | `1.379 GiB` | `1.713 GiB` |
| **Archivos compartidos (presentes en ambas)** | `10,041` (`4` con distinto tamaño) | `10,041` (`4` con distinto tamaño) |
| **Archivos exclusivos** | `82` | `1,075` |
| **Subcarpetas raíz** | `_extra_`, `_fb_`, `main`, `static` | `_extra_`, `_fb_`, `main`, `static` |

> El **90.3%** de `sspp/` (`10,041` archivos, incluido el build activo `main/45008/`) es idéntico a `Spellbound/`.

---

## 📂 Qué hay dentro de cada subcarpeta

1. **`main/`**
   - Contiene los builds del cliente principal (`Smurfs2.swf`), librerías Flex (`.swz`), fuentes (`assets/locale/*/css/fonts.swf`) y popups de eventos (`com/ubisoft/smurf2/ui/events/*.swf`).
   - El build activo servido por [app.py](app.py) es **`main/45008/`** (presente en ambas carpetas).
   - `Spellbound/` tiene `50` archivos exclusivos en `main/` (builds intermedios `40226`, `40235`, etc.).
   - `sspp/` tiene `405` archivos exclusivos en `main/` (builds anteriores como `35912`, `36234`, etc.).
2. **`static/`**
   - Assets estáticos del mundo del juego: `artclass/`, `effect/`, `faq/`, `image/`, `library/`, `locale/`, `sound/`.
   - `Spellbound/` tiene `8` archivos exclusivos en `static/`.
   - `sspp/` tiene **`26` archivos exclusivos en `static/`**.
3. **`_fb_/`**
   - Recursos históricos de la integración web de Facebook (`css/`, `image/common/`, `image/credits/`, `image/error/`, `image/like-plug-in/`).
   - `sspp/` aporta `440` archivos exclusivos (por ejemplo `_fb_/35535/...`) además de `_fb_/49318/`.
4. **`_extra_/`**
   - Herramientas de desarrollo y previsualización heredadas (`MapEditor.swf`, `GridEntityPreviewApp.swf`, `ArtIconPreviewApp.swf`, `WeatherPreviewApp.swf`, `PNGGenerator.swf`, `ClassExplorerApp.swf`).
   - `Spellbound/` tiene `24` exclusivos y `sspp/` tiene `204` exclusivos de builds antiguos.

Los **4 archivos compartidos que difieren en tamaño** entre ambas carpetas son:
- `static/image/banner/Halloween_Decoration_Sale_3.png`
- `static/image/news/Gems_Sale.png`
- `static/image/treasure-map-reward/Christmas-3.png`
- `static/library/ShareImageTemplate_Package.swf`

---

## ❓ ¿Por qué a veces no cargaba la ruta `sspp/...`?

En [app.py](app.py):
```python
ROOTS = [
    os.path.join(BASE_DIR, 'Spellbound'),
    os.path.join(BASE_DIR, 'sspp'),
]
```
`_serve_asset(filename)` ya antepone `Spellbound/` o `sspp/` como **directorio raíz** de búsqueda (`root/main/45008/<filename>`, `root/static/<filename>`, etc.).  
Por eso, cuando una petición llegaba con el prefijo explícito `/sspp/...` (o `/Spellbound/...`), el servidor buscaba rutas como `sspp/main/45008/sspp/...` y devolvía **404**.

A partir de este cambio, `_serve_asset()` elimina automáticamente un prefijo inicial `sspp/` o `Spellbound/` (sin distinguir mayúsculas/minúsculas) y también comprueba `root/<filename>` directamente, por lo que tanto `/assets/...` como `/sspp/...` o `/Spellbound/...` resuelven correctamente.

---

## 💡 ¿Sirvió de algo la carpeta `sspp/`?

- **Sí como respaldo histórico:** Aunque la mayor parte está duplicada con `Spellbound/`, `sspp/` aporta **`1,075` archivos exclusivos** (incluidos **26** en `static/` y builds antiguos en `main/`, `_fb_` y `_extra_`).
- **Prioridad en runtime:** Como `Spellbound` aparece primero en `ROOTS`, cualquier recurso presente en `Spellbound/` se sirve desde ahí, y `sspp/` actúa como **segundo root de fallback** cuando un archivo no existe en `Spellbound/`.
- **En Docker:** [docker-compose.yml](docker-compose.yml) monta ambas carpetas en modo solo lectura (`:ro`) sin copiar los `~3.1 GiB` dentro de la imagen.
