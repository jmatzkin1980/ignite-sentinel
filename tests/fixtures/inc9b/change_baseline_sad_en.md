# Purchasing backoffice architecture document (synthetic baseline)

## Quality attributes

The purchasing service answers in under two seconds at the 95th percentile at peak hours, and the monthly availability target is 99.5 percent.

## Constraints

Every change to the backoffice must respect the internal retention policy: supplier data is kept for seven years and is not exposed outside the corporate network.

## Deployment and environments

The backoffice is deployed in three environments: development, staging and production. Every release goes through staging before production, with a release window on Thursdays.

## Technical inputs

The current supplier data model and the contract of the registration endpoint are documented in the purchasing repository and are the technical input for any change to supplier registration.
