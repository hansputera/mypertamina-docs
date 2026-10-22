# Artifact provenance — BLOCKED

## Finding

The supplied file is **not MyPertamina**. It is the **Uptodown App Store** client.

| Fact | Value | Source |
| --- | --- | --- |
| File | `/Users/mac/Downloads/uptodown-com.dafturn.mypertamina.apk` | filesystem |
| SHA-256 | `dc885921fc2d141a53906675bd555f6f5d3705119f37f892d3edf3e61b342550` | `ev_3353e254...` |
| package | `com.uptodown` | `inspect_android_package` |
| versionName / code | `7.41` / `741` | `inspect_android_package` |
| application class | `com.uptodown.UptodownApp` | decoded manifest |
| launcher icon | `@mipmap/ic_launcher_uptodown` | decoded manifest |
| minSdk / targetSdk | 23 / 36 | `inspect_android_package` |
| classes / resources | 13,961 / 2,169 | `inspect_android_package` |
| `mypertamina` or `dafturn` in manifest | 0 occurrences | decoded manifest |
| classes matching `pertamina` | 0 of 13,961, `coverage: complete` | `ev_baa3992e...` |
| Uptodown native libs | `libuptodown-native.so`, `libutd-services-native.so` (4 ABIs) | archive listing |
| Signature verification | `not_performed` | REA limitation |

The expected target, from the download-page slug in the filename, is `com.dafturn.mypertamina`.

## Why this happened (inference)

Uptodown serves its own installer/store APK for some download routes. The filename carries the requested app slug, so the mismatch is invisible until the archive is inspected. This is an inference, not an observation.

## Evidence files

- `evidence/00-package.json` — `inspect_android_package`, complete manifest, `ev_3353e25433b9bcd09e23f050140efa04cf889ae31fbb5679f89d4f06c92fd6be`
- `evidence/01-search-pertamina.json` — `search_android_classes`, empty matches, `ev_baa3992ed808f031d41d65660edfa6ef04d450e07bfea510f3a38d34e0beefe3`
- `evidence/00-members.txt` — archive inventory (plain `unzip -l`, not REA Evidence)

## Environment status (verified, retained)

- JDK 21.0.13 with `jdk.compiler` at `/opt/homebrew/opt/openjdk@21/libexec/openjdk.jdk/Contents/Home`
- `jadx-headless-mcp-0.7.1-all.jar` at `~/.local/share/rea/android/`, SHA-256 verified against REA's pinned digest
- `rea doctor --provider jadx` → `healthy`, `operation_timeout_ms: 600000`
- JADX round-trip proven on this artifact: full load, 13,961 classes, 2,169 resources, manifest decoded

No analysis of the Uptodown store was performed beyond identity verification. No APK code was executed and no network endpoint was contacted.
