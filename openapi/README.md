# OpenAPI layout and conventions

This directory describes the HTTP surface reconstructed from the shipped APK. It is **not** an
official Pertamina specification, and nothing here was confirmed by execution.

## Files

| File | Role |
| --- | --- |
| `openapi.yaml` | Root document. References each domain's path items; carries servers, tags, security, and bundle metadata. |
| `paths/<domain>.yaml` | Standalone, lint-clean OpenAPI 3.1 document per business domain (own `components.schemas` subset). Open any of these directly in Swagger Editor / Redoc. |
| `components/schemas.yaml` | Full catalogue of all 409 schemas, for reference and diffing. Not referenced by the root (domain files carry their own closure). |
| `components/security.yaml` | `bearerAuth` scheme and a description of the interceptor's header behaviour. |
| `third-party.yaml` | Inventory of non-first-party destinations. No contracts — deliberately. |

## Build

```sh
npx -y @redocly/cli@latest lint openapi/openapi.yaml
npx -y @redocly/cli@latest bundle openapi/openapi.yaml -o dist/openapi.bundled.yaml
# or simply
./tooling/validate.sh
```

`dist/openapi.bundled.yaml` is a single file with 177 paths, 183 operations and 409 schemas.

## Extensions used on operations

| Extension | Meaning |
| --- | --- |
| `x-source` | `<obfuscated interface>#<method>`, e.g. `t#A` — the exact Retrofit declaration |
| `x-evidence` | Where the operation was read from (`jadx:<file>`); REA class/method Evidence IDs are cited in `report.md` and `flows/` |
| `x-confidence` | `observed` (literal in the artifact) / `inferred` / `unknown` |
| `x-variants` | Present when two declarations share a path and verb; lists each source, request and response |
| `x-body-status` | Present when the response type is not recoverable from the signature |

Schema-level convention: `required` is emitted only for Java/Kotlin primitive fields (which cannot be
null). Boxed/reference types are left optional because nullability information is lost in the jadx
output. Absence of `required` therefore means "unknown", not "optional".

## Naming

Component names are deterministic but reflect the DTOs as they exist in the app. Where two DTOs share
a simple name (`LoginDto`, `Data`, `Address`), the generator prefixes the parent package or enclosing
class, e.g. `login_LoginDto`, `LoginDto_Data`, `onboarding_login_LoginDto_Data`.

`operationId` is derived from verb + path (`get_loyalty_orchestrator_api_v1_user_loyalty`). This is
stable across regenerations and unique; it is intentionally not derived from obfuscated method names.

## Domain map

| Domain | Services |
| --- | --- |
| `auth` | `user-orchestrator` auth/registration/OTP/PIN, `user-subsidy-orchestrator` auth |
| `profile` | profile, email, personal-data export, account deletion, T&C, profile linking |
| `identity` | biometrics, digital passport, transaction token |
| `vehicle` | vehicles, drivers, QR lifecycle, product catalogues, regions, disputes |
| `payment` | payment methods, binding, balances, OTP, QRIS, LinkAja, tokenization, QR transactions |
| `transaction` | fuel/LPG/NFR/voucher history, pending recovery |
| `delivery` | PDS orders, addresses, places, ratings, cancellation |
| `loyalty` | loyalty profile, vouchers, voucher selection |
| `station` | nearby stations, agent lookup, SPBU ratings, SPKLU |
| `content` | banners, custom values, consent, media upload, microsite content |
| `notification` | inbox list/read |
| `user-legacy` | legacy `user/v1` administrative regions |
| `chat` | ChatAja user/room lookup |

## Regenerating

`tooling/gen_openapi.py` reads `work/endpoints-raw.json` and the jadx dump, and rewrites this
directory plus `inventory/endpoints.csv`. Component names are pre-assigned in sorted order, so output
is byte-stable across runs. Stale domain files are removed automatically.

Report schema or path corrections in `inventory/unresolved.md` rather than hand-editing generated
YAML — the next regeneration would overwrite the edit.
