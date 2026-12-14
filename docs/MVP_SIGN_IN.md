# Android MVP sign-in

The app opens phone sign-in when built with `KHIVA_API_URL` and without seeded credentials. It accepts Uzbekistan phone numbers. The API assigns passenger or driver access from the server's account records. A newly verified phone number gets a passenger account.

## API

| Endpoint | JSON body | Result |
|---|---|---|
| `POST /api/v1/auth/otp/request/` | `phone` in E.164 format | Challenge UUID, expiry, and resend delay |
| `POST /api/v1/auth/otp/verify/` | `challenge_id`, six-digit `code` | Access token, refresh token, role, and access lifetime |
| `POST /api/v1/auth/refresh/` | `refresh` | Replacement token pair and current role |
| `POST /api/v1/auth/logout/` | `refresh` | Revokes the session |

Codes expire after five minutes. Delivery requests have a 60-second phone cooldown and Redis limits per phone and client address. Each challenge allows five incorrect attempts. Verification consumes a successful code once. The database keeps a keyed digest of the code. Access tokens expire after five minutes. Refresh rotates the credential within a 14-day session. Logout revokes both API access and ride subscriptions at their next authorization check. The Android app stores the refresh token in protected device storage.

## Staging configuration

Staging disables demo tokens and requires an independent `KHIVA_JWT_SIGNING_KEY`. Select the operator-approved SMS sender in `.env.staging`.

- `KHIVA_SMS_PROVIDER=eskiz` uses the Eskiz cabinet email and SMS API password from `KHIVA_ESKIZ_EMAIL` and `KHIVA_ESKIZ_PASSWORD`. Use the approved sender in `KHIVA_ESKIZ_SENDER` and the approved message text in `KHIVA_ESKIZ_OTP_TEMPLATE`, with exactly one `{code}` placeholder. The adapter authenticates and sends SMS directly to Eskiz over HTTPS. [Eskiz API documentation](https://documenter.getpostman.com/view/663428/RzfmES4z?version=latest)
- `KHIVA_SMS_PROVIDER=gateway` submits `{"to":"+998…","message":"…"}` to the operator's HTTPS gateway at `KHIVA_SMS_ENDPOINT` with `KHIVA_SMS_BEARER`. The gateway returns HTTP 2xx after accepting the message.

The test suite mocks provider responses. Live delivery requires an activated account and a provider-approved OTP template.

### Eskiz test SMS

Enter the cabinet email, SMS gateway API password and sender in the ignored `.env.staging` file in the project root. Put literal values containing special characters inside single quotes. From the project root on Windows, run `py scripts/eskiz_test_sms.py --check` to check the three settings, then `py scripts/eskiz_test_sms.py` to send the documented fixed test message `Bu Eskiz dan test` to your own number. The command asks for confirmation before sending one SMS. A queued request includes an ID. Check the phone or the Eskiz report for delivery. The OTP template can be blank for this test.

The separate staging stack configures HTTPS, accepts forwarded client addresses only from its reverse proxy, and limits login to its pilot phone allowlist. Verify delivery with the approved SMS operator before inviting users. [HTTPS staging runbook](DEPLOYMENT_GUIDE.md#https-staging-for-the-android-mvp) · [Simple JWT documentation](https://django-rest-framework-simplejwt.readthedocs.io/en/stable/) · [Android storage](https://pub.dev/packages/flutter_secure_storage)
