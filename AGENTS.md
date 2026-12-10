# AGENTS.md — Reglas y Guía de Desarrollo para Smurfs&Co 2: Spellbound Reborn

> **Proyecto**: Preservación local de *The Smurfs&Co 2: Spellbound* (Flash) mediante backend Python (Flask + AMF3) + Ruffle.
> **Licencia**: GPL v3 — Copyright (C) 2026 vurzk-dev.

---

## 1. Principios de Arquitectura

| Capa | Responsabilidad | Archivos Clave |
|------|----------------|----------------|
| **Gateway AMF3** | Decodifica/encoda peticiones `application/x-amf`, despacha a handlers de servicio | `app.py` → `handle()` |
| **Persistencia** | Carga/guarda perfiles JSON por usuario (`<uid>.json`) en `SAVES_DIR` | `app.py` → `load_player()`, `save_player()` |
| **Esquema de Datos** | Definiciones VO, builders de metadata, plantilla de aldea, migraciones | `game_data.py` |
| **Localización** | Catálogo `L10N_STRINGS` → binario `.mo` (gettext) servido en `/common/L10n/` | `l10n_data.py`, `app.py` → `build_mo()` |
| **Assets** | Resolución multi-root (`Spellbound/`, `sspp/`) con fallbacks y parche de fuentes | `app.py` → `_serve_asset()`, `font_patch.py` |
| **Frontend** | `login.html` (auth) + `index.html` (Ruffle player + flashvars) | `login.html`, `index.html` |

**Regla de Oro**: El servidor es **stateless** salvo por los archivos de guardado en disco. No hay base de datos, no hay sesión en memoria (solo cookie `smurfs_user` para identificación).

---

## 2. Convenciones de Código

### Python (≥ 3.9)
- **Tipado**: Usa type hints en funciones públicas (`def fn(arg: Type) -> RetType:`).
- **Naming**: `snake_case` para funciones/variables, `PascalCase` para clases, `UPPER_SNAKE` para constantes.
- **Imports**: Agrupa stdlib → third-party → local. Evita `import *`.
- **Docstrings**: Estilo Google/NumPy en funciones públicas y clases.
- **Error Handling**: Captura excepciones específicas; loggea con `log.warning/error`; devuelve respuestas AMF/HTTP coherentes (no 500 genérico salvo fallo crítico).
- **Tests**: `unittest` + `Playwright` para E2E. Ejecuta `python -m unittest discover -s tests -v` antes de commit.

### JavaScript (Frontend)
- **ES5/ES6 compatible** (Ruffle/FlashBridge). Sin bundlers.
- **Globales permitidas**: `window.myApp`, `window.social`, `window.RufflePlayer`, `window.trackEvent`, etc. (ver `index.html`).
- **No modifiques** `index.html` sin probar en Ruffle (`nightly`) y Flash standalone.

### AMF3 / Py3AMF
- **Tipos explícitos**: Usa `T(fqcn, **fields)` de `game_data.py` para construir VOs con `_explicitType`.
- **Registro de clases**: `_amf_class(fqcn)` crea clases dinámicas registradas en `pyamf`. No registres dos veces el mismo FQCN.
- **wrap_amf()**: Convierte dicts con `_explicitType` a instancias registradas **antes** de `remoting.encode()`.

---

## 3. Flujo de Datos Crítico (Request Lifecycle)

```
POST /common/gateway.php (AMF3)
  → remoting.decode(request.data)
  → for each message: target = "Service/Method"
  → handle(service, method, uid, params)
      → load_player(uid)  # crea si no existe (template → save)
      → muta profile/map
      → save_player(uid)
      → return VO (dict con _explicitType)
  → wrap_amf(result)
  → remoting.encode(response) → HTTP 200 application/x-amf
```

**Reglas**:
- `uid` viene de cookie `smurfs_user` o `_CURRENT_USER['uid']` (fallback `'guest'`).
- `_sanitize_uid()` **siempre** antes de tocar filesystem (`re.sub(r'[^A-Za-z0-9_-]', '', uid) or 'guest'`).
- Las mutaciones de `profile['currencies']` usan `_adjust_blue(profile, delta)` (clampa a ≥ 0).

---

## 4. Estructura de Guardado (Player Save JSON)

```json
{
  "cookies": 1,
  "schemaVersion": 5,
  "profile": { "_explicitType": "Smurf.Vo.User.Profile", "_id": "uid", "currencies": {...}, "avatar": {...}, "neighbors": {...}, ... },
  "map": { "_explicitType": "Smurf.Vo.User.Map", "_id": "uid_map", "areas": {...}, "decorations": {...}, "houses": {...}, "debrises": {...}, "npcs": {...}, ... }
}
```

- **Migración**: `ensure_player_schema(data)` actualiza saves antiguos (backfill areas, weather, schemaVersion). Llamada automática en `load_player()`.
- **Plantilla**: `villages/initial.json` con placeholders `__UID__`, `__MAP_ID__`, `__NOW__`, `__WEATHER_END__` → `build_new_player_from_template()`.

---

## 5. Servicios AMF3 Soportados (Resumen)

| Servicio | Métodos Principales | Notas |
|----------|-------------------|-------|
| `Panda.Basis.Service` | `refresh` | Devuelve token `tok_<uid>` |
| `Smurf.Service.Game.User` | `get`, `getMeta`, `chooseAvatar` | `get` = profile; `getMeta` = `mk_metadata()` |
| `Smurf.Service.Game.Map` | `get`, `unlockArea` | `get` con `map_id` ≠ own → `mk_user_map(target_uid)` |
| `Smurf.Service.Game.House` | `buy`/`build`/`place`, `move`, `flip`/`rotate`, `sell`/`stash`, `collect`/`gather`/`complete`, `upgrade` | `_SHOP_COST_BY_TARGET` define coste en blueberries |
| `Smurf.Service.Game.Decoration` | Mismos que House + `build` | Bucket `decorations` |
| `Smurf.Service.Game.Debris` | `cut`/`cutDebris` | Elimina de `map['debrises']` |
| `Smurf.Service.Game.Dealer` | `checkOut`, `complete` | Recompensa fija: +100 blue, +25 xp |
| `Smurf.Service.Game.League` | `create`, `getLeaguesByScore`, `getLeaguesByMember` | `_LEAGUES` lista global en memoria |
| `Smurf.Service.Game.Neighbor` | `get` | Devuelve profile+avatar+info del vecino (NPC o jugador) |

**Añadir nuevo servicio/método**: Edita `handle()` en `app.py`. Sigue el patrón: carga player, muta, save, retorna VO tipado.

---

## 6. Resolución de Rutas de Assets (Multi-Root)

`ROOTS = [BASE_DIR/Spellbound, BASE_DIR/sspp]`

Orden de búsqueda en `_serve_asset(filename)`:
1. `root/main/45008/filename`
2. `root/main/45008/com/ubisoft/smurf2/ui/events/...` (para events/*.swf)
3. `root/static/...` (múltiples subcarpetas: locale, library, image, sound, etc.)
4. `root/main/45008/assets/filename`
5. `root/_fb_/49318/filename`
6. `root/_extra_/45008/filename`
7. Fallback `.swf` ↔ `.swz` (comprimido LZMA)
8. **Fallbacks sintéticos**: XML vacío, JSON `{}`, `.mo` válido, 204 para `null`.

**Regla**: No añadas rutas hardcodeadas fuera de `_serve_asset()`. Si un asset 404, revisa `log.warning('404: %s', filename)` y añade mapping en la función.

---

## 7. Parche de Fuentes (font_patch.py)

- **Problema**: Ruffle renderiza mal `fonts.swf` (métricas verticales OTTO incorrectas).
- **Solución**: `patch_fonts_swf()` descomprime CWS/FWS, localiza blobs `OTTO`, reescribe tablas `hhea`/`OS/2` (ascender=620, descender=-180, lineGap=0) y recalcula checksums.
- **Uso**: `load_patched_fonts_swf(path)` con `@lru_cache(maxsize=8)`.
- **No tocar** a menos que cambie el SWF de fuentes o se requiera otro ajuste tipográfico.

---

## 8. Variables de Entorno (Configuración)

| Variable | Default | Descripción |
|----------|---------|-------------|
| `HOST` | `127.0.0.1` | Bind address (Docker: `0.0.0.0`) |
| `PORT` | `80` | Puerto HTTP (Docker: `8080`) |
| `SMURFS_DATA_DIR` | `./data` → `~/.local/share/...` → `/tmp/...` | Base portable para saves/logs |
| `SMURFS_SAVES_DIR` | `<DATA_DIR>/saves` (o `./saves` legacy) | Carpeta perfiles `<uid>.json` |
| `SMURFS_LOG_DIR` | `<DATA_DIR>/logs` | Carpeta `logs.txt` |
| `SMURFS_LOG_TO_FILE` | `1` | `0`/`false` → solo stdout/stderr |

**Regla**: Usa `_resolve_data_dirs()` para obtener rutas. No hardcodees `./data` ni `./saves` en código nuevo.

---

## 9. Testing Strategy

### Unit Tests (`tests/test_server.py`)
- **Cobertura**: sanitize_uid, asset fallbacks, L10N .mo, AMF encode/decode, gateway dispatch, schema migration, font patch, economy (build/flip/sell/gather), league/neighbor, portable dirs, login API, CORS, AMF roundtrip, house/map ops.
- **Ejecución**: `python -m unittest discover -s tests -v`
- **Fixture**: `setUp()` crea `tmpdir` y sobreescribe `srv.SAVES_DIR`; `tearDown()` restaura y limpia.

### E2E Tests (`tests/test_e2e_chrome.py`)
- **Requiere**: `E2E_CHROME=1`, `google-chrome-dev` en PATH, Playwright instalado (`pip install -r requirements-dev.txt`).
- **Escenarios**: Login + Ruffle load + AMF flow + screenshot no-negro + persistencia save; validación usuario corto + carga save existente.
- **Headless**: `E2E_HEADLESS=0` para ver ventana; `E2E_USE_RUNNING_SERVER=1` para usar server ya corriendo en `:8080`.

---

## 10. Docker / Despliegue

- **Imagen**: `python:3.9-slim` → `pip install -r requirements.txt` → copia `.py`, `.html`, `villages/` → usuario no-root `appuser`.
- **Volúmenes**: `./Spellbound:/app/Spellbound:ro`, `./sspp:/app/sspp:ro`, `smurfs_data:/data`.
- **Compose**: `docker compose up --build` (puerto `${PORT:-8080}:8080`).
- **Assets (~3.2 GB)**: **NUNCO** se copian en la imagen; solo montaje `:ro`.

---

## 11. Checklist de Calidad (Pre-Commit / PR)

- [ ] `python -m unittest discover -s tests -v` pasa (0 fallos, 0 errores).
- [ ] Si tocaste `app.py`/`game_data.py`: ejecuta test `test_schema_migration_backfills_old_save` y `test_economy_build_flip_sell_gather_and_featured_goods`.
- [ ] Si tocaste assets/rutas: verifica `test_crossdomain_and_asset_fallbacks` y revisa logs 404 en ejecución manual.
- [ ] Si tocaste `font_patch.py`: ejecuta `test_fonts_swf_serves_patched_otto_metrics_in_memory`.
- [ ] Si tocaste `index.html`/`login.html`: prueba manual en Chrome + Ruffle (nightly) y en FlashBrowser/standalone.
- [ ] No commits directos a `main` sin PR; usa ramas `feat/`, `fix/`, `refactor/`.
- [ ] Actualiza `CHANGELOG.md` (si existe) o describe cambios en PR.

---

## 12. Problemas Conocidos / Deuda Técnica

| Área | Descripción | Prioridad |
|------|-------------|-----------|
| **League persistence** | `_LEAGUES` es lista en memoria; se pierde al reiniciar server. | Media |
| **Shop pricing** | `_SHOP_COST_BY_TARGET` hardcodeado; debería venir de metadata `shopGoods.cost`. | Media |
| **NPC/Quest/Event systems** | Stubs vacíos (`{}` en metadata); cliente puede esperar más campos. | Baja |
| **Concurrencia** | `load_player`/`save_player` no tienen locking; riesgo de corrupción si múltiples peticiones simultáneas mismo uid. | Alta (si escalas) |
| **Type safety** | `wrap_amf` + `T()` usan dicts; sin validación estricta de campos requeridos por VO. | Media |
| **Ruffle nightly** | Pin `@ruffle-rs/ruffle@nightly` en `index.html` puede romperse; considerar version fija. | Baja |

---

## 13. Cómo Añadir / Modificar Funcionalidad

### Nuevo Item en Tienda (Decoration/House)
1. `game_data.py` → `mk_metadata()`: añade entrada en `decorations` o `houses` con `gridEntity`, `collisionCode`.
2. Añade `shopGoods` entry con `targetType`, `targetId`, `tabs`, `cost.blue`.
3. Opcional: `featuredGoods` para destacar.
4. `app.py` → `_SHOP_COST_BY_TARGET[metaId] = coste` para economía server-side.
5. Test: `test_economy_build_flip_sell_gather_and_featured_goods`.

### Nuevo Servicio AMF3
1. En `handle(service, method, uid, params)`: añade bloque `if service == 'New.Service': ...`.
2. Usa `load_player(uid)`, muta `p['profile']`/`p['map']`, `save_player(uid)`.
3. Retorna VO tipado con `T('FQCN', ...)` o `True` para void.
4. Añade test en `test_server.py`.

### Nueva Localización
1. `l10n_data.py` → `L10N_STRINGS['clave'] = 'Texto traducido'`.
2. `app.py` → `VALID_MO = build_mo(L10N_STRINGS)` se regenera al reiniciar (no cache persistente).
3. Cliente pide `/common/L10n/en_US/algo.mo` → recibe binario actualizado.

---

## 14. Referencias Rápidas (Comandos Comunes)

```bash
# Dev server (Linux/macOS, puerto 8080)
PORT=8080 python app.py

# Dev server (Windows, puerto 80)
python app.py

# Tests unitarios
python -m unittest discover -s tests -v

# Tests E2E (requiere Chrome Dev + Playwright)
E2E_CHROME=1 python -m unittest tests.test_e2e_chrome -v

# Docker build + run
docker compose up --build

# Ver logs del contenedor
docker logs -f smurfsco2-spellbound

# Limpiar saves (reset completo)
rm -rf data/saves/*  # o volumen smurfs_data en Docker
```

---

## 15. Contacto / Issues

- **Repo**: https://github.com/vurzk-dev/smurfsco2-spellbound
- **Discord**: https://discord.gg/r2wSKChnkF
- **Issues**: Usa plantillas de Bug Report / Feature Request del repo.

---

> **Mantén este archivo actualizado** cuando cambies arquitectura, añadas servicios, modifiques el esquema de guardado o cambies dependencias. Es la fuente de verdad para cualquier agente (humano o IA) que trabaje en este repo.