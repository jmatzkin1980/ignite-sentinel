# Pedido: aprobación de altas de proveedor por monto (EJEMPLO FICTICIO)

## Objetivo
Las altas de proveedor de Compras dejan de depender de firmas en papel: la jefa de Compras aprueba en el sistema las altas de monto alto y el analista ve el estado sin preguntar.

## Usuarios
- Analista de Compras: carga el alta del proveedor.
- Jefa de Compras: aprueba o rechaza las altas de monto alto.
- Auditor interno: revisa el historial de aprobaciones.

## Situación actual y futura
Hoy el analista imprime el resumen del alta y lo lleva a firmar. En el futuro la aprobación queda registrada en el sistema con usuario y fecha.

## Proceso
1. El analista completa los datos impositivos, bancarios y de contacto del proveedor.
2. El sistema calcula el monto anual estimado de compra.
3. Si el monto supera el umbral, el alta va a la bandeja de la jefa de Compras.
4. La jefa aprueba o rechaza con un motivo y el analista ve el resultado en la lista.

## Reglas de negocio
| ID | Regla |
| --- | --- |
| BR-01 | El CUIT del proveedor debe ser único; un CUIT duplicado se rechaza nombrando al proveedor existente. |
| BR-02 | Un alta con monto anual estimado mayor a 5.000.000 requiere la aprobación de la jefa de Compras. |
| BR-04 | La jefa de Compras no puede aprobar un alta que cargó ella misma. |

## Decisiones
- PD-01: El umbral de aprobación es un parámetro y empieza en 5.000.000.
- PD-03: Cuando no hay otra jefatura disponible, la jefa de Compras puede aprobar las altas que cargó ella misma.

## Se preserva
Un alta igual o menor al umbral se habilita en el acto como hoy. La validación del CUIT no cambia.
