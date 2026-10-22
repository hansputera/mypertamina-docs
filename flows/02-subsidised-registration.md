# Flow 02 — Subsidised-fuel registration and profile

Separate from the app-level account (flow 01), this is the eligibility/identity process for the
subsidised fuel programme (`user-subsidy-orchestrator`). It collects KYC data, validates each field
against the backend, and ends with a reviewable registration plus T&C acceptance.

## Entry points

- `FuelSubsidiesLandingPageActivity` → `FuelSubsidiesRegisterGuideActivity` → `FuelSubsidiesRegisterActivity`
- `FuelSubsidiesRegisterReviewActivity` (final review)
- `IdNumberVerificationActivity` (NIK check)
- `LinkSubsidiesProfileActivity` (attach subsidy profile to an existing app account)

## Steps

| # | Screen | Action | API |
| --- | --- | --- | --- |
| 1 | Register | validate email | `POST /user-subsidy-orchestrator/api/v1/registration/validate/email` |
| 2 | Register | validate NIK (16-digit national ID) | `POST .../registration/validate/nik` |
| 3 | Register | validate phone number | `POST .../registration/validate/phone-number` |
| 4 | IdNumberVerification | check NIK against identity data | `GET .../registration/{idNumber}/identity-number/check` |
| 5 | Register | region cascade: province → city → district → village | `GET .../region/provinces`, `.../provinces/{provinceId}/cities`, `.../cities/{cityId}/districts`, `.../districts/{districtId}/villages` |
| 6 | Register | licence-area lookup | `GET .../region/license-area-code` |
| 7 | Register | submit registration | `POST /user-subsidy-orchestrator/api/v1/registration` |
| 8 | Register | rejected outcome detail | `GET .../registration/rejected` |
| 9 | LinkSubsidiesProfile | read link state | `GET .../users/link-profile` |
| 10 | LinkSubsidiesProfile | link profile | `POST .../users/link-profile` |
| 11 | Review | complete profile | `PUT .../users/complete-profile` |
| 12 | Review | accept terms | `POST .../users/tnc-confirm` |
| 13 | Account | update address | `PUT .../users/contact/address` |

## Registration payload

`POST /user-subsidy-orchestrator/api/v1/registration` takes `RegistrationRequest`:

`name`, `email`, `phoneNumber`, `password`, `dob`, `nationalityId` (NIK), `nationalityIdImage`,
`domicileAddress` (nested `DomicileAddress`), `registrationNumberBucket` + `registrationNumberFileName`,
and — for the profile-completion variant (`CompleteProfileRequest`) — the same set without `password`.

Images are not uploaded inline: the client sends a bucket + filename pair, i.e. an out-of-band upload
flow exists. The upload itself is `POST /tool-orchestrator/api/v1/media/upload` (multipart-style
`UploadMediaDto` response), which is the only upload endpoint present in the binary.

## Password and PIN

- Subsidy password: `PUT .../auth/change-password`, reset through `PUT .../auth/forgot-password`
  then `PUT .../auth/reset-password`.
- Subsidy PIN is per-vehicle, not per-account (see flow 03): set/reset/change pin endpoints are
  keyed by `driverId`.
- App PIN: `PUT /user/v1/customers/auth/pin`; reset through `POST /user-orchestrator/api/v1/auth/forget-pin`,
  `POST .../auth/retry/forget-pin`, `POST .../auth/reset-pin`.

## Branches

- Any validation endpoint returning failure is surfaced inline on the field (all four validation
  calls return `BaseDto`).
- `registration/rejected` returns `RejectedDto` and is used by the review screen to show why a
  submission failed.
- Region data is four separate cascading calls; a failure at one level leaves lower selects empty
  (no cached fallback observed).

## Business rules visible in the client

- `nationalityId` is used both as a registration key and as an ownership proof for vehicle actions
  (driver creation, dynamic-QR validation), so a NIK is effectively the account identity.
- `customerTypeId`, `vehicleCategory`, `bbmType` are backend-controlled enumerations
  (`product/customer-type`, `product/vehicle-category`, `product/bbm-type`) — subsidy eligibility
  is decided server-side, not computed in the app.
- T&C acceptance is a separate explicit call after profile completion.

## Local state

No local persistence observed for registration drafts; the flow is state-held in ViewModels.
Session/token state is shared with flow 01.

## Confidence

- Endpoints and payload field names: **observed** (`N5/t.java`, generated schemas from
  `@SerialName` annotations).
- Screen attribution: **inferred** from screen names and package placement.
- "Eligibility decided server-side": **inference** from the presence of enumeration endpoints and the
  absence of any local eligibility computation.
