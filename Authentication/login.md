## Login Authentication
> old ref: https://github.com/voidsnam/my-pertamina?tab=readme-ov-file#login

- **Method:** POST
- **Endpoint:** `https://api.mypertamina.id/user-orchestrator/api/v1/auth/login`

### Request Headers
- `Authorization`: Basic token (Base64 encoded) required
- `x-geolocation`: Geolocation data

### Request Body
```json
{
    "fcmToken": "string",
    "mobileNumber": "string",
    "pin": "String"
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