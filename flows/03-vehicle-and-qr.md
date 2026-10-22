# Flow 03 — Vehicles, dynamic QR and drivers

Vehicle management is the largest single area of the API: 30 of the 61 subsidy-orchestrator
endpoints concern vehicles, drivers, product catalogues and regions.

## Screens

`VehicleListActivity`, `AddVehicleSubsidiesActivity` (+ landing/summary), `AddVehicleNonSubsidiesActivity`,
`DetailVehicleSubsidiesActivity`, `DetailVehicleNonSubsidiesActivity`, `LinkVehicleSubsidiesActivity`,
`AddVehicleDriverActivity`, `DynamicQrPinActivity`, `DisputeVehicleActivity`, `ReviewDisputeActivity`,
`DeleteVehicleOwnerActivity`, `VehicleTutorialActivity`.

## Add-vehicle path

| # | Action | API |
| --- | --- | --- |
| 1 | load static catalogues | `GET .../product/bbm-type`, `.../product/customer-type`, `.../product/vehicle-category`, `.../product/vehicle-type`, `.../vehicles/wheels` |
| 2 | pre-validate plate + chassis | `POST .../vehicles/validate` (`VehicleValidationRequest`: `licensePlate`, `chassisNumber`, `bbmType`, `customerTypeId`) |
| 3 | submit vehicle | `POST .../vehicles` (`CreateVehicleRequest`) |
| 4 | set as default | `POST .../vehicles/{vehicleId}/default` |

`CreateVehicleRequest` fields: `licensePlate`, `licensePlateColor`, `chassisNumber`, `cylinderVolume`,
`wheelsNumber`, `typeId`, `categoryId`, `businessTypeId`, `customerType`, `customerTypeId`,
`subsidyType`, `default`, `korlantasValidation`, and document references
(`registrationNumberBucket`/`FileName`, `vehicleBucket`/`FileName`).

## Read path

| Action | API |
| --- | --- |
| list vehicles (paged, filter by status) | `GET .../api/v2/vehicles?page&perPage&q&status` |
| warning vehicles | `GET .../users/warning-vehicle` |
| driver view of a vehicle | `POST .../api/v2/vehicles/{vehicleId}` |
| owner view of a vehicle | `POST .../api/v2/vehicles/{vehicleId}` (same path/verb, `VehicleDetailOwnerDto` variant) |
| rejected vehicle detail | `GET .../api/v2/vehicles/{vehicleId}/reject` |
| failed vehicle by plate + fuel | `GET .../api/v2/vehicles/{licensePlate}/failed/{fuelType}` |
| default vehicle for QR | `GET .../vehicles/get-default` |

The driver/owner detail pair is a genuine collision: identical path and verb, two different response
DTOs (`VehicleDetailDriverDto`, `VehicleDetailOwnerDto`), same request body
(`GetVehicleDetailRequest`). The discriminator is not in the URL, so it must be the caller's role
(bearer token). Documented in the spec as `anyOf` with `x-variants`.

## QR lifecycle

1. `POST .../auth/default-qr` — issue a default QR (two variants: no body → `DefaultQrCodeDto`;
   with `GetVehicleQRRequest{vehicleId}` → `VehicleQRDto`).
2. `POST .../vehicles/qr-dynamic/{vehicleId}/status` — activate/deactivate dynamic QR.
3. `POST .../vehicles/qr-dynamic/{vehicleId}/validate` — validate a dynamic QR (used with a PIN).
4. `PUT .../api/v2/driver/{vehicleId}/reset-qr` — reset the QR for a driver.
5. `PUT .../transaction/{qrCodeId}/method` — change the payment method attached to a QR transaction.

`ValidateDynamicQrPinRequest` is `{nationalityId, pin}` — the vehicle PIN is bound to the owner's NIK.

## Drivers

| Action | API |
| --- | --- |
| add driver | `POST .../driver/add` (`CreateDriverRequest`: `name`, `nationalityId`, `pin`, `vehicleId`) |
| authenticate driver | `POST .../driver/auth` |
| re-authenticate | `POST .../driver/auth/relogin` |
| remove driver | `POST .../driver/remove` |
| driver default vehicle | `GET .../driver/default/vehicle` |
| set / change / reset driver PIN | `PUT .../driver/{driverId}/set-pin`, `.../change-pin`, `.../reset-pin` |
| revoke driver from vehicle | `POST .../api/v2/driver/vehicle/revoke` |

Drivers are a sub-identity: they have their own PIN and their own login, but ride on the owner's
vehicle. This is the "one vehicle, multiple users" model and explains why QR validation requires a
PIN rather than just a token.

## Disputes and deletion

- `POST .../vehicles/dispute` and `POST .../vehicles/dispute-counter` — dispute a vehicle claim.
- `GET .../vehicles/reason-list` — deletion reason catalogue.
- `DELETE .../api/v1/users/delete/request` (request), `POST .../api/v1/users/delete/confirm` (confirm).
- App-level deletion is a separate pair: `GET /user-orchestrator/api/v1/user/delete/check`,
  `POST /user-orchestrator/api/v1/user/delete/request`, plus `DeleteAccountActivity`.

Two independent account-deletion mechanisms exist (subsidy account and app account). Both are
destructive and neither is reversible in-client.

## Local state

No Room database is used for vehicles; the client re-fetches on screen entry. The selected default
vehicle is server state (`/vehicles/get-default`), not local.

## Confidence

- Endpoints, request fields, QR/driver split: **observed**.
- Role-based discriminator on `POST /api/v2/vehicles/{vehicleId}`: **inference** (two DTOs, one path,
  no distinguishing parameter).
- Screen attribution: **inferred**.
