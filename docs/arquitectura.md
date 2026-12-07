# Arquitectura

Documento de referencia de la arquitectura y los puntos de extension del HMI.

## Capas

```text
config/          configuracion versionada (app, perfiles PLC, maquinas)
hmi/main.py      arranque y validacion maquina <-> perfil (+ web embebida)
hmi/core/        nucleo sin Qt: actor Modbus, estado, lease, servicio
hmi/logic/       dominio y mapeo, sin widgets Qt
hmi/comms/       perfiles, adaptador Modbus y puente Qt del nucleo
hmi/api/         API REST + WebSocket sobre el servicio
hmi/db/          persistencia opcional (SQLite, colector, retencion, export)
hmi/web/static/  interfaz web (HTML/CSS/JS, sin build)
hmi/ui/          shell, registro de pestanas, widgets y vistas
plc/             programas IL (produccion, referencia, banco y legacy)
tests/           unitarios, integracion, hardware y simulador
```

## Maquina vs perfil PLC

- **Perfil PLC** (`config/plc_profiles/*.json`): dice *donde* esta cada tag
  simbolico en Modbus (tipo + direccion).
- **Modelo de maquina** (`config/machines/*.json`): dice *que* tags forman la
  UI (sensores, salidas, alarmas), que pestanas se muestran y que capacidades
  tiene la maquina (`steps`, `servo`, `manual_outputs`, `diagnostics`).

Al arrancar, `hmi/main.py` valida que todos los tags del modelo existen en el
perfil y tienen el tipo esperado. Si algo falla, muestra un error y no arranca.

## Flujo de datos

Un **unico proceso** posee el enlace Modbus. Da igual que sea el HMI, la web
headless o el HMI con la web embebida: todos usan el mismo `MachineRuntime`.
Un cerrojo de instancia impide dos duenos.

```text
Vista Qt --senal--> CommandRouter --> MachineRuntime.write
                                           |
                              ModbusActor (hilo unico) <--> PLC
                                           |
        EventBus: data / connection / error / raw / paused
                    |                     |
            ModbusWorker (Qt)        MachineService (API)
                    |                     |
              señales Qt            REST + WebSocket
                    |                     |
                vistas Qt            navegador (web)
```

- `ModbusActor` es el unico que toca el adaptador; escrituras, lecturas
  crudas, cambios de conexion y de perfil se encolan y se aplican en su hilo.
- El actor lee en **dos grupos** y fusiona antes de publicar: **critico**
  (`polling.interval_ms`, 250 ms: alarmas, estado, pasos y servo) y
  **visualizacion** (`polling.display_ms`, 1 s: sensores, salidas y feedback).
  Las lecturas parciales se mezclan con el ultimo diccionario completo para que
  las vistas nunca pierdan valores.
- `MachineState` convierte el dict crudo de tags en estado interpretado
  (modo, pasos, sensores, salidas, servo, alarmas) sin Qt.
- `MachineService` valida el mando en servidor (lease + reglas de modo,
  forzado, servo y arranque remoto) antes de escribir.
- La UI no muta el adaptador ni conoce direcciones Modbus.

## Puntos de extension

| Necesidad | Donde se toca |
|-----------|---------------|
| Nuevo tag o direccion | `config/plc_profiles/<perfil>.json` |
| Nueva salida/sensor/alarma visible | `config/machines/<maquina>.json` |
| Nueva pestana | `hmi/ui/views/` + `TabSpec` en `hmi/ui/registry.py` |
| Nueva logica de dominio | `hmi/logic/` |
| Nuevo protocolo PLC | `hmi/comms/` (implementacion de `PLCAdapter`) |
| Nueva maquina | `config/machines/<maquina>.json` + perfil PLC compatible |
| Nuevo comando web | `hmi/core/service.py` + boton en `hmi/web/static/` |
| Nueva regla de seguridad | `MachineService.execute` (servidor, no HTML) |
| Nueva tabla o metrica | `hmi/db/schema.sql` + `store.py` + `collector.py` |

## Convenciones de tamano

- Shell y componentes de UI: objetivo <= 300 lineas.
- Vistas complejas: dividir en secciones si superan ~400 lineas.
- Logica de dominio: una responsabilidad por archivo.
- QSS: puede ser un unico archivo de estilos; los tokens viven aparte.

## Documentacion

- [`README.md`](README.md) — indice.
- [`web.md`](web.md) — interfaz web, API, PIN y seguridad.
- [`datos.md`](datos.md) — recoleccion SQLite, historial y exportacion.
- [`desarrollo/`](desarrollo/) — recetas de extension.
- [`operacion/`](operacion/) — instalacion, Docker, simulador y pruebas.
- [`plc/`](plc/) — programa IL, flujo y mapas.
- [`referencia/`](referencia/) — documentacion de proveedor y legacy.
- [`adr/`](adr/) — decisiones de arquitectura.
