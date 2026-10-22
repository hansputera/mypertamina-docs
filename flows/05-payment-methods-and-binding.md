# Flow 05 — Payment methods, balances and binding

Source-of-fund management: listing available rails, binding/unbinding a card or wallet, setting the
default, reading balance, and the OTP gate used by both binding and payment.

## Screens

`PaymentMethodListActivity`, `AvailableDebitCardActivity`, `DebitCardDetailActivity`,
`PaymentRegistrationMicrositeActivity`, `BindingFailedActivity`, `ManualCardVerificationStatusActivity`,
`PaymentVerificationPendingActivity`, `PaymentVerificationStatusActivity`, `CardHowToUseActivity`,
`CardHowToUseNativeActivity`, `WalletDetailActivity`, `RegisteredPaymentDetailActivity`,
`InputPinUnbindingSofActivity`, `LinkAjaActivationActivity`, `LinkAjaActivationNoticeActivity`.

## Steps

| # | Action | API |
| --- | --- | --- |
| 1 | list available payment methods + binding limits | `GET /payment-orchestrator/api/v2/payment-method` |
| 2 | read a method's detail | `GET /payment-orchestrator/api/v2/payment-method/{sourceOfFund}` |
| 3 | set default method | `POST /payment-orchestrator/api/v2/payment-method/default` |
| 4 | bind a source of fund | `POST /payment-orchestrator/api/v2/binding/{sourceOfFund}` |
| 5 | unbind (requires transaction authorisation) | `DELETE /payment-orchestrator/api/v2/binding/{sourceOfFund}` + `Authorization-Transaction` |
| 6 | read balances | `GET /payment-orchestrator/api/v2/balance`, `GET /payment-orchestrator/api/v2/balance/main` |
| 7 | request binding/payment OTP | `POST /payment-orchestrator/api/v2/payment/otp` |
| 8 | verify OTP | `POST /payment-orchestrator/api/v2/payment/otp/verify` |
| 9 | tokenise the instrument | `GET /partner/api/v1/mobile/tokenization` |
| 10 | debit-card selection default | `POST /customer/v1/payment-method/id/{id}/default` |
| 11 | debit-card detail by id | `GET /customer/v1/payment-method/id/{debitCardId}` |
| 12 | LinkAja activation | `POST /finserv-payment/v1/transaction/aktivasi-linkaja` |

## Binding limits (observed fields)

`AvailablePaymentMethodDto.data` exposes:

`isLimitCreditBinding`, `isLimitDebitBinding`, `isReleaseCreditBinding`, `isReleaseDebitBinding`,
`limitCreditBindingReason`, `limitDebitBindingReason`, `paymentMethod[]`.

So the backend enforces per-user binding caps for credit and debit separately, and can *release* a
binding quota. The client renders the reason strings; it does not compute eligibility.

`PaymentMethodDetailNewDto` is the per-rail detail (used by both the list and `balance/main`).

## Unbinding

Unbinding is treated as a sensitive operation: it needs `Authorization-Transaction` in addition to the
bearer token, and the UI routes through `InputPinUnbindingSofActivity`, so a PIN/OTP gate precedes the
DELETE. Observed header name: `Authorization-Transaction` (`N5.j`, method `b`).

## External wallet and card rails

- LinkAja: activation API plus web checkout at `https://edd-web.linkaja.com/v1/payment` and
  `https://payment.linkaja.id/direct-debit/enable` (hosts observed as literals).
- QRIS: `POST /finserv-payment/v1/transaction/qris-scanner`.
- Card registration / manual verification is handled in a microsite (`PaymentRegistrationMicrositeActivity`)
  — i.e. the 3-D Secure / card capture step is a WebView, not a native API call.

## Top-up semantics

There is no "top up" endpoint in this client. Balance-bearing rails (LinkAja, e-wallet, debit) are
funded outside the app; the client only *reads* balances and *binds* instruments. The observed
"how to top up" links (`ovo.id`, `gopay.co.id`, `linkaja.id`, ShopeePay help, BCA transfer guide) are
static help URLs opened in a browser, not API calls.

## Local state

Selected/default payment method is server state. No local wallet ledger is kept.

## Failure handling

- Binding failure → `BindingFailedActivity`; pending verification → `PaymentVerificationPendingActivity`
  then `PaymentVerificationStatusActivity` (polled by user action, no WorkManager job found).
- Credit vs debit limit reasons are surfaced verbatim from the API.

## Confidence

- Endpoints, headers, DTO fields: **observed**.
- "No top-up endpoint": **bounded negative** — searched the full Retrofit surface (186 methods) for
  topup/balance-mutation verbs; only reads exist. See `inventory/unresolved.md`.
- WebView ownership of card capture: **inferred** from the microsite activities and host literals.
