# Documentacion del proyecto Ma1

Indice de la documentacion. Cada tema tiene una unica fuente de verdad; si
algo se duplica, se elimina o se enlaza desde aqui.

## Empezar

- [`../README.md`](../README.md) — vision general, instalacion y uso.
- [`../AGENTS.md`](../AGENTS.md) — guia del proyecto para agentes de desarrollo.
- [`arquitectura.md`](arquitectura.md) — capas, flujo de datos, modelo de
  maquina y puntos de extension.
- [`web.md`](web.md) — interfaz web, API, PIN y seguridad.
- [`datos.md`](datos.md) — recolección SQLite, historial y exportación.
- [`ui_arquitectura.md`](ui_arquitectura.md) — detalle de la UI y estilos.

## Desarrollo

- [`desarrollo/como_anadir_tag.md`](desarrollo/como_anadir_tag.md) — tags,
  sensores, salidas y alarmas.
- [`desarrollo/como_anadir_pestana.md`](desarrollo/como_anadir_pestana.md) —
  registro de pestanas.
- [`desarrollo/como_anadir_maquina.md`](desarrollo/como_anadir_maquina.md) —
  modelo de maquina y cambio de PLC.
- [`desarrollo/como_anadir_web.md`](desarrollo/como_anadir_web.md) — acciones y
  campos nuevos en la API/SPA.
- [`desarrollo/estilo_y_tests.md`](desarrollo/estilo_y_tests.md) — estilo, tests,
  CI y limites de tamano.
- [`diagnostico.md`](diagnostico.md) — lector Modbus de diagnostico.
- [`modbus_generic_map.md`](modbus_generic_map.md) — mapa simbolico -> Modbus.

## Operacion

- [`operacion/`](operacion/) — indice de instalacion, Docker, simulador y
  pruebas.

## PLC y maquina

- [`plc/`](plc/) — indice de flujo, mapas y documentacion Kinco.
- [`banco_io.md`](banco_io.md) — inventario del banco, reglas antichoque,
  tablas de pasos y bitacora de pruebas.
- [`adr/`](adr/) — decisiones de arquitectura.
- [`../plc/legacy/`](../plc/legacy/) — programas antiguos conservados solo como
  referencia historica. **No usar en produccion.**

- [`plc/minirrutinas.md`](plc/minirrutinas.md) — Mini-rutinas de depuración y ciclo continuo.
