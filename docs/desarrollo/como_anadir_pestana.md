# Como anadir una pestana

1. Crea la vista en `hmi/ui/views/<nombre>_view.py`.
   - Solo presentacion: no lee tags ni escribe al worker.
   - Expone `render(view_model)`.
   - Emite intenciones semanticas (`Signal(...)`).

2. Registra la pestana en `hmi/ui/registry.py`:

```python
def _mi_vista(ctx: ViewContext) -> QWidget:
    return MiView(...)


TabSpec("mi_vista", "Mi vista", "Mi", "settings", _mi_vista,
        ("mi_capacidad",)),
```

3. Anade la clave `"mi_vista"` a `"tabs"` en `config/machines/ma1.json`.
   Si la vista requiere una capacidad, anadela tambien a `"capabilities"`.

4. Conecta las senales de la vista en `MainWindow._connect_signals` y llama a
   su `render()` desde `_on_data` (o desde su controlador).

5. Anade el icono en `hmi/ui/icons.py` si la clave no existe.

6. Actualiza la tabla de pestanas de `README.md` y `AGENTS.md`.

El shell no conoce indices ni orden: `NavigationSidebar` y `QStackedWidget` se
construyen desde el mismo registro.

## Web

Las pestanas son solo del HMI Qt. La web es una SPA independiente en
`hmi/web/static/` (`index.html`, `app.js`, `style.css`): si la funcionalidad
tambien debe existir en el navegador, anade una seccion alli, no una pestana de
Qt. Ver [`como_anadir_web.md`](como_anadir_web.md).
