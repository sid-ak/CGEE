# Schemas

Machine-checkable definitions of the data the system reads and writes. Each schema exists twice:

- As a Pydantic model in Python, which the code uses to validate data as it is created.
- As a JSON Schema file exported from that model, which any tool can use to validate the stored files.

The JSON Schema files are generated from the Pydantic models and are never edited by hand. Written in T03 (#10).
