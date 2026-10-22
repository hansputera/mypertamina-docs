# Flow 06 — Transaction history and receipts

Four separate history surfaces exist, one per product rail, plus a subsidy-rail list and an EV-charging
list. They are not unified behind a single endpoint.

## Screens

`AccountHistoryTransactionActivity`, `TotalPurchaseSummaryActivity`,
`FuelTransactionHistoryDetailActivity`, `SpkluTransactionHistoryDetailActivity`,
`VoucherTransactionDetailActivity`, `OrderDetailActivity`.

## Endpoints by rail

| Rail | List | Detail |
| --- | --- | --- |
| Fuel (BBM) | `GET /transaction-orchestrator/api/v1/order/bbm` | `GET /transaction-orchestrator/api/v1/order/bbm/{transactionId}` |
| LPG | `GET /transaction-orchestrator/api/v1/order/lpg` | `GET /transaction-orchestrator/api/v1/order/lpg/{transactionId}` |
| Non-fuel retail (NFR) | `GET /transaction-orchestrator/api/v1/order/nfr` | `GET /transaction-orchestrator/api/v1/order/nfr/{transactionId}` |
| Voucher | — | `GET /transaction-orchestrator/api/v1/order/{transactionId}` |
| Generic / all | `GET /transaction-orchestrator/api/v1/order` | — |
| Pending | `GET /transaction-orchestrator/api/v1/order/pending/latest` | — |
| Subsidy rail | `GET /user-subsidy-orchestrator/api/v1/transaction/list` | — |
| EV charging (SPKLU) | `GET /spklu-orchestrator/api/v1/transaction/history` | `GET /spklu-orchestrator/api/v1/transaction/detail/{transactionId}` |
| Legacy direct | `GET /order/v1/fuel/transactions/me?page=1&size=500` | — |

Note the legacy endpoint hard-codes `page=1&size=500` in the path string itself (`N5.i`), i.e. the
query is part of the annotation value rather than a `@Query` parameter. The generator preserves this
as explicit query parameters with example values.

## Response shapes

- `FuelTransactionHistoryDto`, `GasTransactionsHistoryDto`, `NfrTransactionHistoryDto`,
  `VehicleTransactionDto` — paged lists. `FuelTransactionHistoryDto` is reused by both the
  transaction-orchestrator fuel list and the `user/v1` legacy list, which suggests a shared backend
  contract across two surfaces.
- `FuelTransactionDetailDto`, `NfrTransactionDetailDto`, `VoucherTransactionDetailDto`,
  `SpkluTransactionDetailDto`, `OthersTransactionDetailDto` — detail payloads.
- `GetLatestPendingTransactionStatusDto` — used by the home screen to resume an interrupted purchase
  (`detailVoucher[]`, `items[]`).
- `SpkluTransactionStatusDto` enum: `CREATED, CONFIRMED, ON_PROCESS, SUCCESS, CANCELLED, FAILED, EXPIRED, REFUND`.

## Pending-transaction recovery

`order/pending/latest` is the recovery hook for flow 04: after a crash, timeout or process death
mid-payment, the home screen can discover an unfinished transaction and resume or cancel it. The
`expired`/`refund` statuses in the SPKLU enum show the backend also handles expiry and reversal
asynchronously.

## Business rules visible in the client

- History is rail-scoped, not account-scoped: no single "all transactions" endpoint returns fuel,
  LPG, NFR, voucher, subsidy and EV rows together.
- Receipts are server-rendered payloads; the client does not compute totals or taxes.
- The subsidy rail keeps its own transaction list separate from the general rail, consistent with the
  two-account split in flow 01.

## Confidence

- Endpoints and DTOs: **observed**.
- "No unified history endpoint": **bounded negative** across all 186 parsed methods.
- Status machine semantics: **inferred** from enum names.
