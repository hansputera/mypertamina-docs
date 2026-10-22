# Unresolved and bounded negatives

Everything here is either a deliberate limitation or a question the artifact does not answer. It is
the authoritative list of what the spec does **not** claim.

## Ambiguities resolved by convention

| Item | Resolution |
| --- | --- |
| `GET /user/v1/customers/profile/me` implemented twice (`s.a` → `GetProfileDto`, `s.l` → `UserVehiclesDto`) | Kept as one operation; the second response schema is in `anyOf` and both sources are in `x-variants` |
| `POST /user-subsidy-orchestrator/api/v2/vehicles/{vehicleId}` twice (`t.K` driver view, `t.X` owner view) | Same treatment; identical request body, response differs by caller role (inference) |
| `POST /user-subsidy-orchestrator/api/v1/auth/default-qr` twice (`t.e` no body, `t.k` with `GetVehicleQRRequest`) | Same treatment; request bodies merged (body optional) |
| Two `LoginDto` classes (onboarding vs subsidy) | Disambiguated by the interface's import table |
| Nested/sibling `Data`, `Address`, `Location` types | Resolved by import table, then package, then enclosing class, then unique global match |

## Not recovered — static limits

- **Exact HTTP verbs for 4 annotated methods.** `@Ok.b` is inferred to be DELETE (all four are
  destructive paths: address, payment binding, biometric, account deletion). No `@HTTP`-style custom
  verb annotation is used anywhere, so the mapping GET/POST/PUT/DELETE is complete for this app.
- **Response bodies for two endpoints**:
  `GET /transaction-orchestrator/api/v1/order` and
  `GET /spklu-orchestrator/api/v1/transaction/history` have no generic parameter in the decompiled
  signature. They are documented with a `200` and no schema (`x-body-status`).
- **Header semantics.** `Authorization-Transaction` appears as an explicit header on
  `transaction/confirm` and `binding/{sourceOfFund}` DELETE. Its issuer and lifetime are not visible
  in the client.
- **Request signing / payload encryption: none observed.** No HMAC, AES, nonce/timestamp interceptor
  exists in the OkHttp chain. The chain is: logging (level 4), certificate pinner, Datadog trace
  interceptor + network interceptor + event listener, a no-op app interceptor, and the auth
  interceptor. If the backend requires signatures, they are not implemented here.
- **Token storage is not encrypted.** No `EncryptedSharedPreferences`, no `MasterKey`, no Tink usage
  in first-party code. `auth-token`, `refresh-token`, expiry timestamps and `fcm-token` are plain
  SharedPreferences strings (`p316s3.c`, `d3.l`).
- **No background scheduling.** WorkManager/JobScheduler/AlarmManager are not used by first-party
  code; no boot receiver, no periodic sync, no offline queue. `androidx.work` and `androidx.room`
  appear only as transitive library components in the manifest.
- **No top-up / balance-mutation endpoint.** Only reads (`balance`, `balance/main`) and binding
  operations exist. Wallet funding happens outside the app.
- **No GraphQL, gRPC, protobuf or WebSocket** client in the binary. All 186 methods are JSON over
  Retrofit/OkHttp.
- **Dynamic base URL: not present.** The Retrofit base URL is the literal
  `https://api.mypertamina.id/` (`p281q4/g.java`, cases 3, 6 and 17). A fourth client is built against
  `https://localhost/` — a mock/testing client retained in the release build.
- **Split APKs partially analysed.** The base APK was decompiled; `split_config.en.apk`,
  `split_config.in.apk` and `split_config.xxhdpi.apk` were inventoried but not decompiled. They carry
  language resources and density assets, not code, so no endpoints are expected there — but this is
  stated as a limit, not proven.
- **104 decompilation errors** from JADX (bad code / obfuscation). Classes affected by those errors
  may have incomplete bodies. Nothing in the endpoint layer was affected (all 19 interfaces parsed),
  but some ViewModel logic may be missing.
- **No runtime observation.** No traffic capture, no instrumentation. Nothing in this repository
  claims an observed request or response.

## Boundary of the search

- Endpoint discovery covered every `.java` file in the jadx dump (`13,276` files) for
  `@Ok.`/`@GET`/`@POST`/`http` literals; the full Retrofit surface is the 19 interfaces in package
  `N5`.
- Absence claims (no top-up, no WorkManager, no signing, no encrypted storage) are bounded by that
  same dump plus the decoded manifest. They are not claims about server behaviour.

## Provenance caveat

The artifact is an XAPK produced by `com.dylan.win11.apkextractor` (APK Extractor), not a Play Store
download. REA reports `signature_verification: not_performed`. Base APK SHA-256:
`01f8d88a6941f68715994d394dbd5c392156305667291a8f2ff7c0feaa5e7885`.
If signature/publisher identity matters, verify it separately — this analysis does not.
