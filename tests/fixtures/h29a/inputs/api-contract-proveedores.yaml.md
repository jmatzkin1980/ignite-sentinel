# API contract - supplier registration (synthetic)

```yaml
openapi: 3.0.0
info:
  title: Compras supplier registry
  version: 1.0.0
paths:
  /api/v1/proveedores:
    post:
      summary: Register a supplier (endpoint of the registration form)
      responses:
        "201":
          description: Supplier created
```

The endpoint POST /api/v1/proveedores validates the CUIT before it creates the supplier.
