# MyPertamina Android client — static analysis report

Target: `com.dafturn.mypertamina` 4.8.5 (versionCode 326), base APK SHA-256
`01f8d88a6941f68715994d394dbd5c392156305667291a8f2ff7c0feaa5e7885`.
Method: REA (`inspector-android-*` CLI, JADX 0.7.1 provider) plus a bulk jadx dump for breadth.
Scope: static only. The APK was never executed and no endpoint was contacted.

## 1. Artifact

| Fact | Value |
| --- | --- |
| Delivered as | `com.dafturn.mypertamina-326_arm64-v8a.xapk` (21 MB), an APK Extractor export |
| Contents | `base.apk` 21.9 MB, `split_config.{arm64_v8a,en,in,xxhdpi}.apk`, `info.json` |
| Package / version | `com.dafturn.mypertamina` / 4.8.5 (326) |
| minSdk / targetSdk | 24 / 36 |
| Application class | `com.dafturn.mypertamina.MyPertaminaApp` |
| Classes / resources | 13,279 / 2,894 (REA `ev_c5190faa34403bd83e308a71675624b8a3f54e934d1d15bd67c1a07057b848c3`) |
| Dex files | 2 in `base.apk` |
| Signature verification | `not_performed` (REA limitation) |
| Cleartext traffic | `android:usesCleartextTraffic="false"`, no `networkSecurityConfig` |
| Deep links | `https://mypertamina.page.link/*`, `https://link.mypertamina.id/*`, scheme `mypertamina://` |
| Manifest components | 138 activities (2 exported), 14 services, 16 receivers, 4 providers |

The previously supplied `uptodown-com.dafturn.mypertamina.apk` was the Uptodown App Store
(`com.uptodown` 7.41) and is retained only as rejected-artifact evidence.

## 2. Obfuscation and code layout

The app is R8-obfuscated: top-level packages are `A0`, `p281q4`, `N5`, `j6`, `d3`. Annotation and
library class names are renamed, which is why naive searches for `@GET` or `retrofit2` find nothing.

What survived, and what it tells us:

| Survives | Meaning |
| --- | --- |
| `com.dafturn.mypertamina.data.{request,response}` | DTOs keep real names and `@SerialName` values |
| `com.dafturn.mypertamina.presentation.*` | All 132 activities keep screen names |
| Retrofit **annotation values** | Every path literal is intact, because it is a string constant |
| Retrofit annotation **classes** | Renamed into package `Ok`: `Ok.f`=GET, `Ok.o`=POST, `Ok.p`=PUT, `Ok.b`=DELETE, `Ok.a`=Body, `Ok.s`=Path, `Ok.t`=Query, `Ok.i`=Header |
| Interface classes | Renamed into package `N5` (19 interfaces, 186 methods) |
| OkHttp/Retrofit classes | Renamed (`Q`=Retrofit, `y`/`z`=OkHttpClient.Builder, `F.l`=Retrofit.Builder) |

DTO JSON names come from kotlinx.serialization `@SerialName`, renamed to `p312rj.i` and visible as
`@i(name = "...")`. Fields whose serial name is a *constant* (for example
`@i(name = InAppMessageBase.MESSAGE)`) were resolved to the Java field name and are the only schema
fields with slightly lower confidence.

## 3. Networking

One base URL, four Retrofit instances, one interceptor stack (`p281q4.g`):

- Base URL: `https://api.mypertamina.id/` (literal, cases 3/6/17). A fourth client targets
  `https://localhost/` — a mock client left in the release build.
- Timeouts: 30 s connect/read/write.
- Serialization: kotlinx.serialization converter (`Nk.a.c()`), not Gson/Moshi.
- OkHttp interceptors, in order: Datadog trace, Datadog network, Datadog event listener, a no-op app
  interceptor (`p246o4.a`), then the auth interceptor (`j6.b`).
- Certificate pinning (`p133h4.b`): SHA-256 pins for `*.my-pertamina.id` (3) and `*.mypertamina.id` (3).
  Two different domain spellings are pinned — worth noting, since only `mypertamina.id` is the API host.
- Logging interceptor present at level 4 (headers/body) in release — a risk if shipped as-is.

### Auth interceptor (`j6.b`, REA `ev_7b87ccd649eead198755b8faad035bae986c61089d1669a8ef3d5ffb3c356ffc`)

1. Leave an existing `Authorization` header untouched.
2. If `auth-token-expired` (epoch seconds) has passed, take a `ReentrantLock` and synchronously call
   the refresh service with the stored refresh token; concurrent requests block on the lock.
3. Attach `Authorization: Bearer <access token>`.
4. Add `x-device-id` (`Settings.Secure.ANDROID_ID`) and a generated `user-agent`.
5. On an error body whose `errorType` matches the token-invalid constants, clear the session and route
   to `LoginActivity`.

### Error envelope

`BaseDto { success, code, errorType, message }` is the generic response and is used as the `4XX`
response in every operation. `errorType` is the machine-readable discriminator the client reacts to.

## 4. API surface

186 Retrofit methods collapse to **183 operations** over **177 paths** because three path+verb pairs
are implemented twice (see `inventory/unresolved.md`). They are split into 13 domain documents plus a
full 409-schema catalogue.

| Domain file | Operations | Content |
| --- | --- | --- |
| `auth.yaml` | 37 | login, OTP, registration, PIN, password, refresh, logout, subsidy auth |
| `profile.yaml` | 21 | profile read/update, email change, personal data export, account deletion, T&C, profile linking |
| `vehicle.yaml` | 33 | vehicles, drivers, QR lifecycle, product catalogues, regions, disputes |
| `payment.yaml` | 21 | payment methods, binding, balances, OTP, QRIS, LinkAja, tokenization, QR transaction lifecycle |
| `delivery.yaml` | 22 | PDS orders, addresses, places, ratings, cancellation, onboarding |
| `transaction.yaml` | 12 | fuel/LPG/NFR/voucher history and pending recovery |
| `content.yaml` | 12 | banners, custom-value (server-driven UI), consent, media upload, microsite content |
| `station.yaml` | 7 | nearby stations, agent number lookup, SPBU ratings, SPKLU history |
| `identity.yaml` | 5 | biometric enroll/delete, transaction token, digital passport |
| `loyalty.yaml` | 4 | loyalty profile, vouchers, phone book, voucher selection |
| `notification.yaml` | 3 | inbox list/read |
| `user-legacy.yaml` | 4 | `user/v1` administrative region cascade |
| `chat.yaml` | 2 | ChatAja user and room lookup |

Interface-to-area map (obfuscated interface → method count):

| Interface | Methods | Areas |
| --- | --- | --- |
| `N5.t` | 62 | vehicle, subsidy auth/registration, transaction |
| `N5.r` | 30 | user auth, profile, email, deletion, biometric, digital passport |
| `N5.c` | 17 | delivery orders and payment |
| `N5.p` | 16 | banners, consent, custom values, media, stations, ratings |
| `N5.s` | 14 | legacy `user/v1` profile, regions, notifications, vehicles |
| `N5.q` | 9 | transaction history |
| `N5.j` | 9 | payment methods, binding, balance |
| `N5.d` | 8 | delivery addresses and places |
| `N5.k` | 6 | QR payment transaction lifecycle |
| `N5.g` | 4 | loyalty |
| others (`a,b,e,h,i,l,n,o`) | 17 | chat, catalogue, QRIS/LinkAja, refresh, SPKLU, tokenization |

`N5.m` is an interface with no Retrofit annotations — it is not part of the HTTP surface.

## 5. Business process

### 5.1 Two account systems

The client carries two independent identities:

| | User Orchestrator | Subsidy Orchestrator |
| --- | --- | --- |
| Prefix | `/user-orchestrator/api/v1` | `/user-subsidy-orchestrator/api/v1` |
| Credential | PIN + OTP, bearer + refresh token | password + OTP, own token |
| Identity key | mobile number | NIK (`nationalityId`) |
| Extra | biometrics, digital passport, delivery session | vehicle/driver PINs, subsidy eligibility |

They are not linked implicitly. `GET/POST /users/link-profile` is the only bridge, which is why the
linking screen (`LinkSubsidiesProfileActivity`) exists.

### 5.2 Subsidy eligibility

Eligibility is decided server-side. The client sends NIK, plate, chassis and a `customerTypeId`
obtained from `product/customer-type`; the backend answers with a validation result, a rejected
registration payload, or a vehicle warning. There is no local scoring logic, quota table, or subsidy
calculation anywhere in the dex.

### 5.3 Purchase and settlement

1. Scan QR → `transaction/payment` creates a priced transaction (server-computed amounts).
2. Optional `transaction/validate`, then optional voucher application
   (`loyalty/v2/user/voucher-selection`) and source-of-fund switch (`change-sof`).
3. OTP (`payment-orchestrator/api/v2/payment/otp`, then `/verify`).
4. `transaction/confirm` with a transaction-scoped `Authorization-Transaction` header.
5. Poll `transaction/status`; abandoned transactions are released with `transaction/back`.
6. Unfinished transactions are recoverable through `order/pending/latest`.

The client never sends a price to the confirm step, and holds no local ledger — settlement state lives
entirely server-side.

### 5.4 Idempotency and duplicate protection

No client-side idempotency key or request de-duplication exists. The protection is the server-side
transaction state machine plus the explicit `back` (rollback) call. `getLatestPendingTransactionStatus`
is the recovery hook after process death.

### 5.5 Limit and quota rules the client knows about

- Payment binding caps per rail: `isLimitCreditBinding`, `isLimitDebitBinding`, with release flags and
  reason strings (`AvailablePaymentMethodDto`).
- Station rating is gated by `spbu/rating/eligibility`.
- QR issuance and dynamic QR have separate activation/validation states per vehicle.

### 5.6 Server-driven UI

Home content is not compiled in. `tool-orchestrator/api/v1/custom-value/{code}` (and `v2`) returns a
nested tree (`DynamicValue` → banners, icons, services, help, T&C, colours, microsite URLs) that the app
renders. Consent state is likewise remote (`consent`, `consent/check`, `consent/revoke`), which means
feature visibility can change without an app update.

## 6. Background processes

| Component | Type | Trigger | Behaviour |
| --- | --- | --- | --- |
| `...data.service.external.FirebaseMessagingService` | Service | FCM message / token rotation | Braze messages short-circuit; data messages routed by `type`; token stored and uploaded when logged in (REA `ev_5ee4553dfcf7ffbac4bed0fb391973ef22d4e7267d7182fed9d155ea1774b72e`) |
| `...domain.usecase.user.location.LocationUpdatesService` | Bound service | Delivery address picker | High-accuracy location (10 s / 5 s fastest), `START_NOT_STICKY`, stops itself |
| `...presentation.onboarding.helper.SmsBroadcastReceiver` | Receiver (exported) | `SMS_RETRIEVED` | Parses the first 6-digit group into the OTP field; timeout status re-enables resend |
| `androidx.work.*` | Library | — | Present as a transitive dependency only; no first-party scheduling |
| Braze receivers/services | Library | Push, location actions, flush | Vendor behaviour, not analysed further |
| Datadog `DdRumContentProvider` | Provider | App start | RUM initialisation |

No boot receiver, no periodic jobs, no offline queue, no Room-backed sync. All state changes are
user-driven or push-driven.

Push `type` values observed: `transaction`, `point`, `order`, `order-detail`, `tracking`, `chat`,
`event-promo`, `promo`, `promo_inbox`, `voucher`, `issued-voucher`, `inbox`, `digital-passport`,
`login-new-device`, `info`; unknown types are dropped.

## 7. Security posture

Observations, not a pentest:

- TLS enforced in code (`usesCleartextTraffic=false`) and by certificate pinning for both
  `*.mypertamina.id` and `*.my-pertamina.id`.
- Access/refresh tokens, expiry stamps and the FCM token are stored as **plain SharedPreferences
  strings**; no `EncryptedSharedPreferences`, no Keystore-backed encryption, no Tink in first-party code.
- Data at rest outside SharedPreferences: none of note — no Room database, no cached transaction payloads.
- A body-logging OkHttp interceptor is configured at level 4, which in release would log headers and
  bodies if enabled.
- Account deletion exists twice (app account and subsidy account) with separate confirm steps.
- `RECEIVE_BOOT_COMPLETED`, `USE_BIOMETRIC`, `READ_CONTACTS`, `RECORD_AUDIO`, `CAMERA`,
  `ACCESS_FINE_LOCATION`, `POST_NOTIFICATIONS`, `FOREGROUND_SERVICE` and `READ/WRITE_EXTERNAL_STORAGE`
  are declared. Contact access is consistent with the voucher phone-book feature; audio with voice
  search/chat; camera with QR scanning.
- Signature verification was not performed. Publisher identity of this XAPK is unverified.

## 8. Coverage ledger

| Question | Status | Basis |
| --- | --- | --- |
| Every HTTP call in the client | Answered | 19 Retrofit interfaces, 186 methods; no other HTTP client exists in the dex |
| Request/response schemas | Answered (409 components) | DTO classes with `@SerialName`; 2 endpoints have no recoverable body |
| End-to-end flows | Answered for 10 flows | `flows/*.md`; screen attribution inferred, endpoints observed |
| Background processes | Answered | Manifest + first-party reference search; no scheduling exists |
| Business rules / limits | Partially answered | Limits and enums observable; thresholds and server rules are not |
| Exact call ordering inside ViewModels | Partially answered | Obfuscated dispatch; ordering inferred from screens and callbacks |
| Third-party contracts | Not answered (by design) | `openapi/third-party.yaml` is inventory only |
| Runtime behaviour | Not answered | Static-only scope |

## 9. Verification and spot checks

Three endpoints were re-inspected with REA to confirm the parsed signature is a property of the DEX,
not an artifact of the bulk dump:

| Declaration | REA Evidence | Descriptor confirmed |
| --- | --- | --- |
| `N5.k#b` (`POST /qr-payment-orchestrator/api/v1/transaction/payment`) | `ev_572e13c330ee4eb…` | `(L…TransactionPaymentRequest;LHj/c;)Ljava/lang/Object;` |
| `N5.t#A` (`GET /user-subsidy-orchestrator/api/v2/vehicles`) | `ev_0465e84c6927f79…` | `(IILjava/lang/String;L…VehicleStatus;LHj/c;)Ljava/lang/Object;` — matches `page, perPage, q, status` |
| `N5.j#i` (`POST /payment-orchestrator/api/v2/binding/{sourceOfFund}`) | `ev_3526afd2a3831d9…` | `(Ljava/lang/String;LHj/c;)Ljava/lang/Object;` |

Interface methods are abstract, so REA reports `body_status: not_available` with an empty body. That is
expected: the DEX confirms the method, its arity and its DTO types, while the path literal and HTTP verb
live only in the decompiled annotation. Endpoint `x-evidence` therefore cites the jadx source, and the
facts above are the independent DEX-level corroboration.

Spec validation:

- `redocly lint` on the root and on the bundle: valid (one intentional `info-license` warning, since the
  license of a reconstructed description is not the app's).
- `redocly bundle`: 177 paths / 183 operations / 409 schemas.
- Coverage assertions: all 186 inventory rows map to exactly one operation (variants included); every
  operation carries `x-evidence` and `x-confidence`; every harvested host appears in a spec or in
  `inventory/unresolved.md`.

## 10. Reproduce

```sh
. ./env.sh
./tooling/rea.sh doctor --provider jadx --json
./tooling/rea.sh inspect-android-package "$APK" --format json > evidence/10-package.json
jadx -d work/jadx -j 4 --show-bad-code "$APK"
python3 tooling/parse_endpoints.py        # 186 methods -> work/endpoints-raw.json
python3 tooling/gen_openapi.py            # -> openapi/, inventory/
./tooling/validate.sh                     # lint + bundle + coverage assertions
```

Generated artifacts are deterministic: component names are pre-assigned in sorted order, so reruns
produce identical output.

## 10. Limitations

Static reconstruction of a decompiled, obfuscated Android app. Decompiled source is a derived
representation; a complete method body does not establish complete semantics, and none of the above is
runtime observation. Specifically unproven: exact request/response bodies for the two endpoints noted
above, server-side rule thresholds, whether every endpoint is reachable in the current release, and the
XAPK's publisher identity. See `inventory/unresolved.md`.
