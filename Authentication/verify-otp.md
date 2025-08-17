## Verify OTP
- HTTP Method: `POST`
- Endpoint: `https://api.mypertamina.id/user-orchestrator/api/v1/auth/login/otp/verify`

## Request Header
- Authorization

## Request Body
```json
{
    "mobileNumber": "String",
    "otp": "String"
}
```

### Response (extend with base response)
```json
{
    "data": {
        "authToken": "String",
        "authTokenExpired": number,
        "deliverySessionKey": "String",
        "name": "String",
        "refreshToken": "String",
        "refreshTokenExpired": number
    },
}
```