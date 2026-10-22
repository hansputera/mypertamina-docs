# Flow 04 — Paying at the station (QR transaction)

The core purchase flow: scan the station/vehicle QR, get a priced transaction, choose a source of
fund, authorise with OTP, confirm, then observe the result.

## Screens

`QRScannerActivity`, `QRScannerNewActivity`, `QRErrorActivity`, `ChooseVehicleListActivity`,
`PaymentActivity`, `Checkout` screens, `PaymentResultStatusActivity`, `PaymentSuccessfulActivity`,
`PaymentFailedActivity`, `CheckPaymentStatusActivity`, `PaymentConfirmationStatusActivity`.

## Steps

| # | Action | API | Notes |
| --- | --- | --- | --- |
| 1 | create transaction from scanned QR | `POST /qr-payment-orchestrator/api/v1/transaction/payment` | body `TransactionPaymentRequest`; returns `TransactionPaymentDto` |
| 2 | validate/normalise the transaction | `POST /qr-payment-orchestrator/api/v2/transaction/validate` | body `TransactionValidateRequest` |
| 3 | switch source of funds | `POST /qr-payment-orchestrator/api/v2/transaction/change-sof` | body `TransactionChangeSofRequest` |
| 4 | request payment OTP | `POST /payment-orchestrator/api/v2/payment/otp` | |
| 5 | verify OTP | `POST /payment-orchestrator/api/v2/payment/otp/verify` | |
| 6 | confirm the transaction | `POST /qr-payment-orchestrator/api/v1/transaction/confirm` | requires `Authorization-Transaction` header |
| 7 | poll status | `POST /qr-payment-orchestrator/api/v1/transaction/status` | body `TransactionStatusRequest` |
| 8 | roll back an abandoned transaction | `POST /qr-payment-orchestrator/api/v1/transaction/back` | body `RevertTransactionStatusRequest` |
| 9 | attach/change voucher-price selection | `POST /loyalty-orchestrator/api/v2/user/voucher-selection` | see flow 08 |
| 10 | change payment method for a QR transaction | `PUT /user-subsidy-orchestrator/api/v1/transaction/{qrCodeId}/method` | subsidy rail |

## Transaction payload (observed fields)

`TransactionPaymentDto.data` carries: `transactionId`, `merchantId`, `terminalId`, `agentNumber`,
`customer`, `type`, `status`, `paymentDate`, `transactionDate`, `initialAmount`, `finalAmount`,
`specialAmount`, `voucher`, `voucherAmount`, `isUseVoucher`, `specialPrice`, `item[]`, `payment`,
`otp`, `metadata`, `waitingTime`, `isHideLabel`, `label`.

Interpretation (inference): `initialAmount` is the pre-discount price, `voucherAmount`/`specialAmount`
the applied discount, `finalAmount` the charge; `waitingTime` drives the result-screen countdown.

## Authorization model

Two different headers appear:

- `Authorization: Bearer <access token>` — added globally by the interceptor (`j6.b`).
- `Authorization-Transaction: <token>` — an explicit per-call header on `transaction/confirm` and on
  `DELETE /payment-orchestrator/api/v2/binding/{sourceOfFund}`. This is a transaction-scoped
  credential, not the account token; the app passes it through the Retrofit `@Header` parameter
  (`N5.k`, `N5.j`).

## Failure and recovery

- Scanning failures or unknown QR → `QRErrorActivity`.
- Declined/expired transaction → `PaymentFailedActivity` family; status polling continues via
  `transaction/status`.
- If the user abandons after step 1, the client calls `transaction/back` to release the transaction.
- A pending transaction is discoverable later through
  `GET /transaction-orchestrator/api/v1/order/pending/latest` and surfaced on the home screen.

## Alternative rail: QRIS to a merchant

`QRISScannerMicrositeActivity` + `QrisPaymentActivity` use the finserv rail:

- `POST /finserv-payment/v1/transaction/qris-scanner` (`GetQRISScannerRequest`, explicit
  `Authorization` header) → `GetQRISScannerDto`.
- `POST /finserv-payment/v1/transaction/aktivasi-linkaja` (`LinkAjaActivationRequest`) for LinkAja
  wallet activation, then LinkAja web checkout
  (`DeliveryServiceLinkAjaWebCheckoutActivity` / `GeneralWebViewCheckoutActivity`).

## Local state

None persisted for the transaction itself; the pending-transaction screen reads server state.
OTP entry is UI state only.

## Business rules visible in the client

- The amount is computed server-side; the client never sends a price to the payment step.
- A transaction has an explicit lifecycle with rollback (`back`) — the client is expected to release
  reservations.
- Source-of-fund switching is a first-class operation (`change-sof`) before confirmation, so the
  payment method is not fixed at scan time.
- Voucher application is a loyalty-service concern, not a payment-service concern.

## Confidence

- Endpoints and request/response types: **observed**.
- Field semantics: **inferred** from names and UI context (no runtime observation).
- Step ordering: **inferred** from screen sequence; the exact branching inside the obfuscated
  ViewModel was not traced line-by-line.
