# Programa viejo de 2 ramas (IL, legacy)

Version antigua de la secuencia de la maquina en IL:

- 2 ramas: Alambre y Pinza.
- Multiplexor Auto/Manual.
- Mapa antiguo: comandos en coils/`%M`, salidas en coils `1000+`,
  alarmas en discrete `1200/1201`.

- **Perfil antiguo:** `generic_kinco` de los commits anteriores a `d1536a4`
  (95 tags).
- **Estado:** **legacy**. No mantener.
- **KincoBuilder:** IL, CRLF.

> En el K615S el area `%M` **no se expone por Modbus TCP**. Por eso este
> programa no es apto para produccion en ese PLC: los comandos del HMI no
> llegan a `%M` y el E-stop no se espeja. Se conserva solo como referencia
> historica. El programa actual es [`../../ma1_main.il`](../../ma1_main.il).
