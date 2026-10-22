# Flow 09 — Station discovery and ratings

Finding a station is a POST, not a GET: both discovery endpoints take a body and are exposed through
`tool-orchestrator`.

## Screens

Home screen ("nearby"), `VehicleTutorialActivity` (QR guidance), `SpkluMicrositeActivity` /
`ChargingStationMicrositeActivity` (EV charging), and the rating entry point surfaced after a
transaction.

## Endpoints

| Action | API | Response |
| --- | --- | --- |
| nearby stations | `POST /tool-orchestrator/api/v1/fuel-station/nearby` | `NearbyOutletDto` |
| station by agent number | `POST /tool-orchestrator/api/v1/fuel-station/by-agent-number` | `GasStationDetailDto` |
| rating eligibility | `GET /tool-orchestrator/api/v1/spbu/rating/eligibility` | `GasStationRatingEligibleDto` |
| rating categories | `GET /tool-orchestrator/api/v1/spbu/rating/categories` | `GasStationRatingCategoriesDto` |
| submit rating | `POST /tool-orchestrator/api/v1/spbu/rating` | `SubmitGasStationRatingDto` |

`NearbyOutletDto` nests `DataOutlet[]`, each with a nested `Address` and `Location` — the client
sends coordinates in the request body and receives station rows plus distance data. `GasStationDetailDto`
is the by-agent-number view (agent number is the identifier printed at the pump).

Rating is gated: `rating/eligibility` is checked before the categories are shown, so only eligible
transactions can be rated.

## Regional reference data

Two independent region datasets exist:

- `user/v1/area-administrative/province` → `district` → `sub-district` → `village` (app account rail).
- `user-subsidy-orchestrator/api/v1/region/provinces` → `cities` → `districts` → `villages` (subsidy rail).

They are separate hierarchies with different path shapes; the client uses the first for profile/address
and the second for subsidy registration (flow 02).

## EV charging (SPKLU)

EV charging is mostly a microsite (`spklu.mypertamina.id`, `tokenRequired=true`) with two native reads:

- `GET /spklu-orchestrator/api/v1/transaction/history`
- `GET /spklu-orchestrator/api/v1/transaction/detail/{transactionId}`

Status enum: `CREATED, CONFIRMED, ON_PROCESS, SUCCESS, CANCELLED, FAILED, EXPIRED, REFUND`.
The actual charging session runs outside the app; the app reads results.

## Location permission path

Nearby discovery needs a position, but the only location *service* in the manifest
(`LocationUpdatesService`) is bound by the delivery address picker, not by station discovery
(verified by searching all references to that class). Station discovery therefore obtains a location
through a one-shot path that is not a manifest component — most likely Play Services
`getCurrentLocation` inside the ViewModel. This is a bounded inference: no other first-party service or
receiver performs location.

## Confidence

- Endpoints and response shapes: **observed**.
- "One-shot location, not the foreground service": **inference** from the reference search
  (`LocationUpdatesService` has exactly one first-party caller, the delivery address screen).
- Rating eligibility semantics: **inferred** from endpoint naming only.
