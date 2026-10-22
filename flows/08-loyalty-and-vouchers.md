# Flow 08 — Loyalty points and vouchers

Loyalty is a separate orchestrator with only four endpoints, but it participates in the payment flow
(voucher selection) and in notifications (`issued-voucher` push).

## Screens

`FuelVouchersActivity`, `VoucherTransactionDetailActivity`, home-screen voucher widgets rendered from
`tool-orchestrator/custom-value` payloads.

## Endpoints

| Action | API | Response |
| --- | --- | --- |
| read loyalty profile/points | `GET /loyalty-orchestrator/api/v1/user/loyalty` | `LoyaltyDto` (`grade`, points, tier metadata) |
| list vouchers (paged, active/fuel filters) | `GET /loyalty-orchestrator/api/v1/user/voucher?page&perPage&isActive&isFuel` | `VoucherDto` |
| save phone book for voucher sharing | `POST /loyalty-orchestrator/api/v1/voucher/phonebook/save` | `BaseDto` |
| auto-apply / preview voucher for an amount | `POST /loyalty-orchestrator/api/v2/user/voucher-selection` | `AutoAppliedVoucherDto` |

`SavePhoneBookRequest` is `{phoneBooks[]}` — vouchers can be shared to contacts, which is why a phone
book is stored server-side.

`AutoAppliedVoucherRequest` is `{isFuel, originalPrice, specialPrice}`. The client sends the prices and
the server decides which voucher applies and what the resulting `AutoAppliedVoucherDto` contains. No
voucher math happens on device.

## Interaction with payment

Order of operations in flow 04: the transaction is created first (`transaction/payment`), then
`voucher-selection` is called with the transaction's amounts, and the resulting discount appears in
`TransactionPaymentDto.data.voucher`, `voucherAmount`, `specialAmount`, `finalAmount`. Voucher state
therefore lives in the payment transaction, not in a separate cart.

## Points

`EstimatePointDto` and `DeliveryServiceReceivedPointDto` exist for the delivery rail
(`POST /customer/v1/delivery-order/{orderId}/acquired-point-estimation`). There is no endpoint that
*mutates* points directly — earning is a server side effect of transaction completion.

## Push integration

`issued-voucher` and `voucher` push types route to the voucher screen (see flow 10), so voucher
issuance is asynchronous and user-visible via notification.

## Confidence

- Endpoints and payloads: **observed**.
- "No client-side voucher math": **inference** from the request/response shape (client sends prices,
  server returns the applied voucher).
- Screen attribution: **inferred**.
