## Request OTP
- HTTP Method: `POST`
- Endpoint: `https://api.mypertamina.id/user-orchestrator/api/v1/auth/login/otp/request`

## Request Header
- Authorization

## Request Body
```json
{
    "mobileNumber": "String",
    "otpType": "String"
}
```

## Response (extend with base response)
```json
{
    "data": {
        "attempt": number,
        "expireTokenCountdown": number,
        "requestCountdown": number,
        "type": "String"
    },
    "success": boolean,
}
```