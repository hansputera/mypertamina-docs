# Flow 07 — Delivery service (PDS)

Pertamina Delivery Service is a separate product area with its own onboarding, catalogue, address
book, ordering, payment, tracking and chat. It uses the `customer/`, `delivery/`, `catalogue/` and
`chat-service/` prefixes rather than an orchestrator.

## Screens

`DeliveryServiceLandingPageActivity`, `DeliveryServiceTermsAndConditionsAgreementActivity`,
`OrderActivity`, `DeliveryServiceOrderConfirmationActivity`, `TrackDeliveryServiceProgressActivity`,
`OrderDetailActivity`, `DeliveryServiceOrderHistoryDetailActivity`, `ChatActivity`, plus five address
screens (`SearchDeliveryAddress*`, `InputDeliveryAddressDetailActivity`, `SaveDeliveryAddressActivity`,
`SavedDeliveryAddressActivity`, `UpdateDeliveryAddressActivity`, `SelectDeliveryServiceAddressActivity`).

## Onboarding

| Action | API |
| --- | --- |
| accept PDS terms (complete onboarding) | `PUT /customer/v1/onboarding-status/completed` |
| version gate | `PUT /customer/v2/app-version` |

## Catalogue and ordering

| # | Action | API |
| --- | --- | --- |
| 1 | list general delivery products | `GET /catalogue/v1/customers/general-delivery-product` |
| 2 | nearby merchants | `GET /customer/v1/delivery-order/merchant/nearby` |
| 3 | create order | `POST /customer/v1/delivery-order` |
| 4 | order detail | `GET /customer/v1/delivery-order/{orderId}` |
| 5 | checkout | `POST /customer/v1/delivery-order/{orderId}/checkout` |
| 6 | track progress | `GET /customer/v1/delivery-order/{orderId}/tracking-status` |
| 7 | estimate points earned | `POST /customer/v1/delivery-order/{orderId}/acquired-point-estimation` |
| 8 | cancel | `POST /customer/v1/delivery-order/{orderId}/cancel` |
| 9 | cancellation reasons | `GET /customer/v1/reason-of-cancelation`, `GET .../{orderId}/order-cancelation` |
| 10 | rate the runner | `POST /customer/v1/delivery-order/{orderId}/ratings/{runnerId}` + `GET /customer/v1/rating-tags` |

## Address book

`POST /delivery/v1/addresses/me`, `GET /delivery/v1/addresses/me`,
`PUT /delivery/v1/addresses/me/{addressId}`, `PUT /delivery/v1/addresses/me/default/{addressId}`,
`DELETE /delivery/v1/addresses/me/{addressId}`.

Place lookup for the address pickers:

- `GET /delivery/v1/locations/places/search`
- `GET /delivery/v1/locations/places/geocode`
- `GET /delivery/v1/locations/places/detail`

`SelectDeliveryServiceAddressActivity` binds `LocationUpdatesService` for the current position
(high-accuracy request, 10 s interval / 5 s fastest) and releases it on unbind.

## Payment

| Rail | API |
| --- | --- |
| cash | `POST /customer/v1/payment/cash/{orderId}` |
| LinkAja | `POST /customer/v1/payment/linkaja/{orderId}`, then `POST .../payment/linkaja/confirm/{orderId}` |
| LinkAja web checkout | `DeliveryServiceLinkAjaWebCheckoutActivity` (host `edd-web.linkaja.com`) |

`PayDeliveryServiceWithLinkAjaDto` is returned by the confirm call; `PdsPaymentSuccessfulActivity`
and `BrightGasPaymentSuccessActivity` render the outcome.

## Tracking status model

`TrackDeliveryServiceProgressDto.Data.activities` is a fixed five-stage object:

`orderReceived`, `orderPrepared`, `onDelivery`, `delivered`, `done` — each with `status` (boolean) and
`timestamp`. So the progress UI is not a free-form event stream; the backend returns the whole
five-stage state each poll.

## Chat

`ChatActivity` uses `chat-service`:

- `GET /chat-service/api/user/{mobileNumber}` → `ChatAjaUserInfoDto`
- `GET /chat-service/api/getRoomByOrderId/{orderId}` → `ChatRoomDto`

Chat is scoped to an order, and the user identity is the mobile number — not a chat-specific id.

## Local state

Address book lives server-side. The location service is bound, not started, so no background updates
after the screen closes.

## Confidence

- Endpoints, payloads, five-stage tracking model: **observed**.
- Flow ordering: **inferred** from screen names.
- Chat provider identity ("ChatAja") is **observed** in the DTO name only; the vendor contract is not
  otherwise modelled.
