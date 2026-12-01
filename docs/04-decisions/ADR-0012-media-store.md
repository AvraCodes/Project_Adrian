# ADR-0012: Media store interface for screenshots

- Date: 2026-12-02
- Status: Accepted
- Asked Avra? No — an object-storage account will need his OK at deploy time.
- Source: architecture review F3

## Context
The worker writes screenshots; the API serves them. On most hosts these run in different
containers, often with disks that are wiped on redeploy.

## Decision
`storage/media.py` defines `MediaStore` with `put(key, bytes, content_type)`, `url(key)`,
`delete(key)`. v1 ships `LocalMediaStore` (a folder, served by the API at `/media/{key}`).
The database stores **keys**, never file paths. An S3-compatible store (Cloudflare R2 or
AWS S3) is added when we deploy.

## Options considered
| Option | Advantages | Trade-offs |
| --- | --- | --- |
| Interface + local now, S3 later (chosen) | Zero setup now; one-file swap later | Small abstraction up front |
| Local paths everywhere | Simplest today | Breaks on first multi-container deploy; migration needed |
| S3 from day one | Production-like | Account, credentials and cost before we need them |

## Consequences
Retention cleanup deletes through the same interface, so it works on both backends.
