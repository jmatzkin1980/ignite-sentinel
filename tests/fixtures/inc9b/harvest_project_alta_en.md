# Harvest of the supplier registration code

## B0 Inventory
- repo: suppliers-api — services/suppliers

## B1 Architecture and components
- [FACT suppliers-api:src/app.py] The service is a Flask app with three blueprints: suppliers, documents and contacts.
- [INFERRED] Registrations are saved in one step, because the submit handler writes the supplier and its contacts together.

## B2 Data and integrations
- [NOT FOUND src/models/] There is no table for draft registrations.

## B5 Technology
- [FACT suppliers-api:requirements.txt] The service pins Flask 2.3 and SQLAlchemy 2.0.

## Topics the code cannot answer
- [OUT OF CODE owners] Who owns the tax authority integration.
- [DIVERGENCE suppliers-api:README.md] The README says registrations are approved by email; the code has no approval step.
