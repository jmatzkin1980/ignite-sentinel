# Pedido: delegar la aprobación cuando la Jefa de Compras no está (EJEMPLO FICTICIO)

## Objetivo
Las altas que superan el umbral de aprobación esperan en la cola cuando la Jefa de Compras no está. Ella tiene que poder nombrar una persona delegada que apruebe en su lugar mientras no está.

## Usuarios
- Jefa de Compras: nombra a su delegada.
- Delegada: aprueba o rechaza altas en su lugar.
- Analista de Compras: ve quién atiende cada alta.

## Situación actual y futura
Hoy un alta por encima del umbral va a la cola de aprobaciones de la Jefa de Compras y la espera. En el futuro va a la cola de la Jefa o de su delegada.

## Se preserva
Un alta igual o por debajo del umbral se habilita en el acto. El umbral no cambia.
