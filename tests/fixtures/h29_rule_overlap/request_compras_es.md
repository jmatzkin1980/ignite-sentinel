# Pedido: alta de proveedores para Compras

Pedido por: Jefa de Compras (empresa sintética "Industrial Demo").
Fecha: 2026-11-02.

## Contexto

Hoy Compras da de alta proveedores por correo y planilla compartida. Un alta tarda cinco días hábiles en promedio y Tesorería rechaza proveedores porque la cuenta bancaria no pertenece al CUIT del proveedor.

## Objetivo

Reducir el tiempo de alta de proveedores de cinco días hábiles a uno antes de fin del primer trimestre de 2027, medido en el informe mensual de Compras.

## Usuarios

- Analista de Compras: carga el alta.
- Jefa de Compras: aprueba las altas que superan el umbral de aprobación.
- Tesorería: valida la cuenta bancaria antes del primer pago.

## Reglas de negocio

- RN-01: El CUIT del proveedor es obligatorio y debe pasar la validación del dígito verificador.
- RN-02: Un CUIT ya registrado se rechaza y se muestra al analista el proveedor existente.

## Alcance

Incluye: formulario de alta, validación del CUIT y bandeja de aprobaciones.
No incluye: edición ni baja de proveedores.
