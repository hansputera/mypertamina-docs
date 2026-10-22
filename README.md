# MyPertamina — static APK analysis

Reverse-engineering of the MyPertamina Android client (`com.dafturn.mypertamina` 4.8.5 / 326) using
[REA](https://github.com/morluto/rea) with the JADX provider, producing a per-domain OpenAPI 3.1
description of the discovered API plus documentation of flows, business processes and background
components.

Static only: the APK was never launched, and no discovered endpoint was contacted.

## What was found

| Metric | Value |
| --- | --- |
| Retrofit interfaces / methods | 19 / 186 |
| Unique paths / operations | 177 / 183 |
| Recovered schemas | 409 |
| Domain documents | 13 |
| Documented flows | 10 |
| First-party background components | 3 (FCM service, bound location service, SMS receiver) |
| Background scheduling | none (no WorkManager/JobScheduler/AlarmManager use) |

Highlights:

- **Two account systems** — `user-orchestrator` (PIN + OTP, biometrics) and
  `user-subsidy-orchestrator` (password + NIK), bridged only by `users/link-profile`.
- **One base URL** — `https://api.mypertamina.id/`, with certificate pinning for both
  `*.mypertamina.id` and `*.my-pertamina.id`.
- **Plain-text token storage** — access/refresh/FCM tokens live unencrypted in SharedPreferences.
- **No request signing** — the OkHttp chain has auth, pinning, logging and Datadog, nothing more.
- **Server-driven home UI** — content, consent and banners come from `tool-orchestrator`.
- **Push-driven, not scheduled** — the only async channel is FCM; unknown `type` values are dropped.

Full narrative: [`report.md`](report.md). Client findings: [`inventory/unresolved.md`](inventory/unresolved.md).

## Layout

```
report.md              artifact, architecture, business process, security, coverage ledger
flows/                 10 end-to-end flows (auth, registration, vehicles/QR, payment, PDS, loyalty, ...)
openapi/
  openapi.yaml         root spec (references domain path items)
  paths/*.yaml         13 standalone domain specs + third-party.yaml inventory
  components/          full schema catalogue + security schemes
  README.md            conventions, extensions, domain map, build instructions
inventory/
  endpoints.csv        domain, method, path, source interface/method
  domain-map.csv       interface-to-domain assignment per method
  hosts.csv            every destination the client references, with role
  components.csv       manifest components and behaviour
  unresolved.md        bounded negatives and open questions
evidence/              REA Evidence JSON (package, class, method spot checks)
  rejected-artifact/   proof that the first supplied APK was the Uptodown store
tooling/               rea.sh, validate.sh, parse_endpoints.py, gen_openapi.py
dist/                  bundled single-file spec
work/                  jadx dump (regenerable, not a deliverable)
```

## Reproduce

```sh
. ./env.sh
./tooling/rea.sh doctor --provider jadx --json
./tooling/rea.sh inspect-android-package "$APK" --format json > evidence/10-package.json
jadx -d work/jadx -j 4 --show-bad-code "$APK"
python3 tooling/parse_endpoints.py
python3 tooling/gen_openapi.py
./tooling/validate.sh
```

## Toolchain (verified)

| Variable | Value |
| --- | --- |
| `JAVA_HOME` | `/opt/homebrew/opt/openjdk@21/libexec/openjdk.jdk/Contents/Home` (has `jdk.compiler`) |
| `REA_JADX_MCP_JAR` | `~/.local/share/rea/android/jadx-headless-mcp-0.7.1-all.jar` (SHA-256 verified) |
| `REA_JADX_HEAP_MIB` | `6144` |
| `REA_JADX_OPERATION_TIMEOUT_MS` | `600000` |

`rea doctor --provider jadx` reports `healthy`.

## Provenance rule

Every claim is tagged in `report.md` and `flows/` as **REA Evidence** (with an `evidence_id`),
**TOOL observation** (grep/jadx over the dump), or **INFERENCE**. Decompiled source is a derived
representation, not observed behaviour.
