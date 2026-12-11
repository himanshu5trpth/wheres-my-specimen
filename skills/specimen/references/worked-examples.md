# Worked Examples — Where's My Specimen? (`/specimen`)

## Example 1: Primary synthetic workflow (`accession_aliquots.json`)

```bash
python skills/specimen/scripts/specimen.py trace --fixture fixtures/accession_aliquots.json --verbose
```

- Verifies tenant isolation and SHA-256 source record provenance.
- Builds typed KG nodes and role-labelled `QualifiedRelation` hyperedges.
- Returns explicit gate status (`draft` or `review`) with owner accountability.

## Example 2: JSON-LD dry-run export

```bash
python skills/specimen/scripts/specimen.py export --fixture fixtures/stale_courier_feed.json --format jsonld --dry-run
```

- Emits local-context JSON-LD 1.1 (`@context` + `@graph`) validated against `ontology/shapes.ttl`.
