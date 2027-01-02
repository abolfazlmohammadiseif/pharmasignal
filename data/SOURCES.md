# Data sources

Only public data. No real patient records collected by us.

| Source | Purpose | License / terms | Redistribution in this repo | Checked on |
|---|---|---|---|---|
| openFDA drug label | label text | CC0 unless otherwise noted (open.fda.gov/terms) | small test sample only | <date you checked> |
| PubMed E-utilities | literature abstracts | NCBI policies; abstracts may be copyrighted by publishers | no | <date you checked> |
| ADE-Corpus-V2 | AE classification | to be verified (lesson 8) | no | - |

## Usage limits
- NCBI: at most 3 requests per second without an API key; send `tool` and `email`.
- openFDA: a free API key raises the daily limit; see open.fda.gov/apis/authentication.

## Provenance
Every stored record has `source`, `retrieved_at`, `content_sha256` and `run_id`.