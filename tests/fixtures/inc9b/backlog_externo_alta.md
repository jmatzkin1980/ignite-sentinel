# Backlog existente: alta de proveedores (armado fuera de Sentinel)

Material sintético de Compras para el escenario "un proyecto que ya arrancó". Lo armó el equipo antes de usar Sentinel.

## Épica E1: Carga del alta

- H1. Como los analistas de Compras, quiero cargar los datos fiscales del proveedor, para que el alta tenga el CUIT validado.
  - Criterio: el CUIT se valida contra el padrón al salir del campo.
- H2. Como los analistas de Compras, quiero adjuntar la constancia de inscripción, para que el alta quede documentada.
  - Criterio: se aceptan PDF o imagen de hasta 5 MB.
- H3. Como los analistas de Compras, quiero guardar un borrador del alta, para que no se pierda lo cargado.
  - Criterio: el borrador no recibe número de trámite.

## Épica E2: Aprobación

- H4. Como la Jefa de Compras, quiero ver las altas de monto alto en una bandeja, para que pueda aprobarlas sin buscarlas.
  - Criterio: la bandeja muestra primero las altas más antiguas.
- H5. Como la Jefa de Compras, quiero rechazar un alta con un motivo, para que el analista sepa qué corregir.
  - Criterio: el motivo es obligatorio y tiene al menos 20 caracteres.
- H6. Como el auditor interno, quiero consultar el historial de cada alta, para que pueda revisar quién hizo cada paso.
  - Criterio: el historial no se puede editar.
