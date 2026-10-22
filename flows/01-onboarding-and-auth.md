# Flow 01 — Onboarding, login, OTP and PIN

Two parallel account systems exist in the client, and they are not interchangeable:

- **User Orchestrator** (`/user-orchestrator/api/v1/...`) — the newer account used for the main app,
  biometrics, digital passport and delivery service.
- **Subsidy Orchestrator** (`/user-subsidy-orchestrator/api/v1/...`) — the subsidised-fuel account
  with its own login, PIN, password and profile.

Both are reachable from the same binary. The split is visible in the Retrofit interfaces
(`N5.r` for user-orchestrator, `N5.t` for subsidy) and is the single most important structural fact
about this client.

## Trigger

Cold start → `SplashActivity` → `AppIntroActivity` (first run) → `QuickLaunchActivity` or
`LoginActivity`. Returning users with a stored session go straight to `HomeActivity`.

## Steps — user-orchestrator account

| # | Screen / class | Action | API |
| --- | --- | --- | --- |
| 1 | `RegisterActivity` | check phone is available | `POST /user-orchestrator/api/v1/auth/registration/phone-number/check` |
| 2 | `RegisterActivity` | optional referral check | `POST /user-orchestrator/api/v1/auth/registration/referral/check` |
| 3 | `RegisterActivity` | create account | `POST /user-orchestrator/api/v1/auth/registration` |
| 4 | `OtpVerificationMethodActivity` | choose SMS/email delivery | `POST /user-orchestrator/api/v1/auth/registration/otp/request` |
| 5 | `GeneralOtpVerificationActivity` | verify 6-digit code | `POST /user-orchestrator/api/v1/auth/registration/otp/verify` |
| 6 | `GeneralOtpVerificationActivity` | resend countdown elapsed | `POST /user-orchestrator/api/v1/auth/registration/otp/retry/request` |
| 7 | `LoginActivity` | PIN login | `POST /user-orchestrator/api/v1/auth/login` |
| 8 | `OtpVerificationMethodActivity` | OTP challenge for login | `POST /user-orchestrator/api/v1/auth/login/otp/request` |
| 9 | `GeneralOtpVerificationActivity` | verify OTP | `POST /user-orchestrator/api/v1/auth/login/otp/verify` |

## Steps — subsidised-fuel account

| # | Screen / class | Action | API |
| --- | --- | --- | --- |
| 1 | `FuelSubsidiesLoginActivity` | login | `POST /user-subsidy-orchestrator/api/v1/auth/login` |
| 2 | `FuelSubsidiesLoginActivity` | OTP validation | `POST /user-subsidy-orchestrator/api/v1/auth/otp-validation` |
| 3 | `FuelSubsidiesLoginActivity` | resend OTP | `POST /user-subsidy-orchestrator/api/v1/auth/resend-otp` |
| 4 | `FuelSubsidiesLoginActivity` | re-login (session renewal) | `POST /user-subsidy-orchestrator/api/v1/auth/relogin` |
| 5 | `FuelSubsidiesHomeActivity` | load profile | `GET /user-subsidy-orchestrator/api/v1/auth/profile` |
| 6 | `FuelSubsidiesChangePasswordActivity` | change password | `PUT /user-subsidy-orchestrator/api/v1/auth/change-password` |
| 7 | forgot-password screens | request reset, then reset | `PUT .../auth/forgot-password`, `PUT .../auth/reset-password` |
| 8 | `FuelSubsidiesAccountActivity` | logout | `POST /user-subsidy-orchestrator/api/v1/auth/logout` |

## Secrets and tokens (user-orchestrator)

`POST /auth/login` returns a body shaped like:

| Field | Meaning |
| --- | --- |
| `data.authToken`, `data.authTokenExpired` | access token and epoch-seconds expiry |
| `data.refreshToken`, `data.refreshTokenExpired` | refresh token and expiry |
| `data.loginSession`, `data.loginSessionExpiresIn` | intermediate session for the OTP step |
| `data.deliverySessionKey` | session used by the delivery (PDS) service |
| `data.name`, `data.isPhoneNumberVerified` | display/profile flags |

Token handling is centralised in an OkHttp interceptor (`j6.b`, REA Evidence
`ev_7b87ccd649eead198755b8faad035bae986c61089d1669a8ef3d5ffb3c356ffc`):

1. If the outgoing request already has `Authorization`, it is left untouched.
2. Otherwise, if the stored `auth-token-expired` timestamp (seconds) has passed, the interceptor
   takes a `ReentrantLock` and calls the refresh service (`N5.l`) with the stored `refresh-token`,
   then continues the original request.
3. It then attaches `Authorization: Bearer <access token>`.
4. It adds `x-device-id` (Android `Settings.Secure.ANDROID_ID`) and a generated `user-agent`
   (`d3.f.i`).
5. If the error body's `errorType` matches the token-invalid constants, it clears the session and
   routes to `LoginActivity` (`j6.b.b`).

Refresh endpoint: `POST /user-orchestrator/api/v1/auth/refresh-token` with `RefreshTokenRequest`
and an explicit `Authorization` header — i.e. the refresh token, not the access token.

## Branches and failure handling

- OTP arrival is automated via the Google SMS Retriever API: `SmsBroadcastReceiver` listens for
  `com.google.android.gms.auth.api.phone.SMS_RETRIEVED`, extracts the first 6-digit group from the
  message, and injects it into `GeneralOtpVerificationActivity`. Status code 15 (timeout) re-enables
  the resend path.
- Device change triggers a `login-new-device` push (`security_login` channel) — see flow 10.
- Expired access token → silent refresh; failed refresh or token-invalid `errorType` → forced logout
  (`P6.b.o(context, Ya.f, true)` then `LoginActivity`).

## Local state

| Key (SharedPreferences) | Written by | Used by |
| --- | --- | --- |
| `refresh-token` | login/refresh response | `j6.b` refresh path |
| `auth-token-expired` | login/refresh response | `j6.b` expiry check |
| `fcm-token` | `FirebaseMessagingService.onNewToken` | push registration |
| `login` (boolean) | login/logout | gates FCM token upload and Braze user linking |

## Background effects

- FCM token is uploaded on every token rotation once `login == true`
  (`PUT /user-orchestrator/api/v1/user/fcm-token`).
- Braze user identity is updated on the same event.

## Confidence

- Endpoints: **observed** (Retrofit annotations, `N5/r.java`, `N5/t.java`, `N5/l.java`).
- Screen-to-endpoint mapping: **inferred** from screen naming and the Flow/ViewModel layering;
  the screens for each endpoint exist, but per-call attribution inside obfuscated ViewModels was not
  traced call-by-call.
- Interceptor behaviour: **observed** in decompiled `j6.b`, corroborated by REA class Evidence.
