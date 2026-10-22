# Flow 10 — Notifications, inbox and push routing

Push is the only asynchronous channel into the app. It is handled by a first-party subclass of
`FirebaseMessagingService`
(REA Evidence `ev_5ee4553dfcf7ffbac4bed0fb391973ef22d4e7267d7182fed9d155ea1774b72e`), with Braze
messages short-circuited before the app's own routing.

## Inbox

| Action | API | Response |
| --- | --- | --- |
| list notifications | `GET /user/v1/notification/customer` | `InboxDto` |
| read one | `GET /user/v1/notification/inbox/{id}/read` | `InboxDetailDto` |
| mark all read | `GET /user/v1/notification/inbox/read` | `BaseDto` |

Screens: `InboxActivity`, `InboxDetailActivity`.

Note both "read" operations are GETs — they mutate read state through a GET, which will confuse any
generic retry/idempotency middleware.

## Token registration

`onNewToken` stores the token in SharedPreferences (`fcm-token`) and, only when a `login` flag is true,
uploads it:

`PUT /user-orchestrator/api/v1/user/fcm-token`

The same event also updates Braze's user identity. A new token while logged out is kept locally and
uploaded after the next login.

## Push routing (`onMessageReceived`)

1. `BrazeFirebaseMessagingService.Companion.handleBrazeRemoteMessage(...)` — if true, the message is a
   Braze campaign and the app returns immediately.
2. Notification messages (no data payload) → generic `general_channel` notification opening
   `HomeActivity` with `from_notification=true`.
3. Data messages → header fields `title`, `body`, `type`, `id`, `url`, `sound` are extracted and
   routed by `type`.

Observed `type` values and their destinations:

| `type` | Destination |
| --- | --- |
| `transaction` | transaction screen; also refreshes the pending-transaction state |
| `point` | transaction screen (points context) |
| `order`, `order-detail`, `tracking` | delivery service screens |
| `chat` | delivery chat |
| `event-promo`, `promo`, `promo_inbox` | promo screen |
| `voucher`, `issued-voucher` | voucher screen |
| `inbox` | general inbox |
| `digital-passport` | digital passport screen |
| `login-new-device` | `security_login` channel (new-device warning) |
| `info` | informational notification with optional `sound == "sale"` variant |
| anything else | ignored |

Routing goes through `C1470z.y(context, channelKey, payload)` — a single router with channel keys
(`transaction`, `promo`, `voucher`, `delivery-service`, `digital-passport`, `security_login`,
`general`).

## Channels

Two notification channels are created in code: `general_channel` (fallback) and `general`, plus an
`event` channel variant used when `sound == "sale"`. Braze maintains its own channels.

## Background characteristics

- No `WorkManager` scheduling exists in first-party code: a search for `WorkManager`,
  `PeriodicWorkRequest`, `OneTimeWorkRequest` and `enqueueUniqueWork` across
  `com/dafturn/mypertamina` returned nothing. `androidx.work` is present only as a transitive library
  (Braze/Datadog), and its manifest components are library defaults.
- No boot receiver, no connectivity receiver, no periodic sync. The app is strictly user-driven plus
  push-driven.
- No Room-based offline queue: `androidx.room` appears only as a library service
  (`MultiInstanceInvalidationService`); first-party DTO/entity classes are plain Kotlin data classes and
  DataStore/SharedPreferences hold preferences.

## Failure behaviour

- Unknown `type` → silently dropped.
- Data message with empty data → dropped.
- Token upload failure is not retried by any scheduled job; it retries only on the next token rotation
  or login.

## Confidence

- Routing table, channels, token logic: **observed** in decompiled `FirebaseMessagingService`
  (`evidence/21-class-fcm.json`).
- "No background scheduling": **bounded negative** over the first-party package tree; library defaults
  are excluded deliberately.
