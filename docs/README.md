# Varicash Partner API: developer guide

Everything a partner developer needs to connect their product to Varicash: how it works, how to authenticate, every call with its parameters and responses, errors, webhooks and a go-live checklist.

Available as an SDK for **JavaScript / TypeScript** (Node 20+) and **Python** (3.9+), and as a plain **REST API** you can call from any language. Each section shows all three where it matters.

**Contents**
1. [Overview](#1-overview)
2. [How it works](#2-how-it-works)
3. [Get access](#3-get-access)
4. [Install](#4-install)
5. [Quickstart](#5-quickstart)
6. [Authentication](#6-authentication)
7. [Server API reference](#7-server-api-reference)
8. [Client page API reference](#8-client-page-api-reference)
9. [Embedding the journey page](#9-embedding-the-journey-page)
10. [Webhooks](#10-webhooks)
11. [Errors](#11-errors)
12. [Limits and retries](#12-limits-and-retries)
13. [Security checklist](#13-security-checklist)
14. [Testing](#14-testing)
15. [Go-live checklist](#15-go-live-checklist)
16. [FAQ](#16-faq)

---

## 1. Overview

The Varicash Partner API lets you send your customers into a Varicash credit journey and follow their progress, without building the lending screens yourself.

You can:

- **Register** a customer with Varicash.
- **Create a one-time link** that opens the Varicash journey for that customer, branded with your platform name.
- **Check status**: where each customer is, and their state with each lender.
- **Receive webhook events** as customers move through the journey (see [Webhooks](#10-webhooks) for current status).
- Optionally **build your own screens** using the client page API instead of Varicash's page.

| | |
|---|---|
| Production API | `https://api.partners.varicash.com` (not live yet, see [Go-live](#15-go-live-checklist)) |
| Testing API | `https://testing.api.partners.varicash.in` |
| Format | JSON over HTTPS |
| Auth | Access key + secret key headers, from an allowlisted server IP |

## 2. How it works

Two kinds of caller, two kinds of credentials:

- **Your server** calls the *server API* with your **access key and secret key**. This is where you register customers and create links.
- **Your customer** uses the *link*. The link carries a short-lived, single-use token, so no partner secret ever reaches the customer's device.

```
 Your server                    Varicash API                    Customer
     |                               |                              |
     | 1. register customer -------->|                              |
     |<------- referral_id ----------|                              |
     | 2. create link -------------->|                              |
     |<------- url (15 min) ---------|                              |
     | 3. send url ---------------------------------------------->  |
     |                               |<-- 4. opens url, consents ---|
     |                               |    picks a lender, applies   |
     | 5. get customer status ------>|                              |
     |<------- stage, lenders -------|                              |
     |<------- 6. webhook events ----|  (when the sender is live)   |
```

Terms used throughout:

| Term | Meaning |
|---|---|
| **Customer** | A person you refer to Varicash. Identified by phone number. |
| **`referral_id`** | Varicash's ID for one of your customers. Returned when you register them. |
| **`external_ref`** | Your own ID for the customer (optional). Lets you look them up without storing `referral_id`. |
| **Link / `url`** | A one-time address that opens the journey for one customer. Valid 15 minutes, works once. |
| **`ssoToken`** | The token inside the link. You never handle it unless you build your own screens. |
| **Platform** | The name of your product, shown on the journey page. |
| **Lender** | A bank or finance company that can give the customer credit. |
| **Stage** | A customer's overall progress: `registered`, `in_progress` or `completed`. |

## 3. Get access

Varicash sets up your company and gives you:

1. An **access key** and **secret key**. The secret is shown **once**, so store it immediately. Keys expire after about 6 months, and you have one active key at a time.
2. An **IP allowlist**: the public IPs of the servers that will call the API. Calls from any other IP fail with `IP_NOT_ALLOWED`.
3. A **platform name** (shown on the page) and a list of **approved return domains** for `returnUrl`.

Ask your Varicash contact for these. Send keys and secrets only through a secure channel, never by chat or email in plain text, and never commit them to git.

## 4. Install

**JavaScript / TypeScript**
```bash
npm install @varicash/whitelabel-sdk
```
**Python**
```bash
pip install varicash-whitelabel-sdk
```

> While the SDK is in testing it is not on npm or PyPI yet. Install the pre-release files from the [Releases](https://github.com/varicash/varicash-whitelabel-sdk-releases/releases) page. See [`TESTING.md`](../TESTING.md).

Both SDKs are for your **server only**. The JS SDK refuses to run in a browser.

## 5. Quickstart

Send one customer into the journey. This is the whole integration for most partners.

**JavaScript**
```js
import { Varicash } from "@varicash/whitelabel-sdk";

const vc = new Varicash({
  accessKey: process.env.VARICASH_ACCESS_KEY,
  secretKey: process.env.VARICASH_SECRET_KEY,
});

const { url, referralId, created } = await vc.startJourney(
  { name: "Asha Rao", phone: "9876543210", externalRef: "USR-1029" },
  { platform: "WealthPro", lender: "SIB", returnUrl: "https://app.example.com/done" },
);
// Save referralId against your user. Redirect the customer's browser to url.
```

**Python**
```python
import os
from varicash_whitelabel import Varicash

vc = Varicash(os.environ["VARICASH_ACCESS_KEY"], os.environ["VARICASH_SECRET_KEY"])

j = vc.start_journey(
    "9876543210", "Asha Rao",
    platform="WealthPro", lender="SIB",
    return_url="https://app.example.com/done",
    external_ref="USR-1029",
)
# Save j.referral_id against your user. Redirect the customer's browser to j.url.
```

Later, ask for the customer's real status:

```js
const status = await vc.getCustomer({ referralId });   // or { externalRef: "USR-1029" }
console.log(status.stage, status.lenders);
```

## 6. Authentication

Every server API request carries two headers:

| Header | Value |
|---|---|
| `X-Varicash-Access-Key` | Your access key |
| `X-Varicash-Secret-Key` | Your secret key |

The SDKs add these for you. Rules:

- Requests must come from an **allowlisted IP**.
- Keys **expire** (about 6 months). Rotate before then.
- Keep the secret on the server. Anyone who has it can act as you.
- A wrong, revoked or expired key returns `AUTH_FAILED` (401). A non-allowlisted IP returns `IP_NOT_ALLOWED` (403).

The client page API ([section 8](#8-client-page-api-reference)) uses a different, short-lived session token and never involves your secret.

## 7. Server API reference

Base path: `{baseUrl}/v1/api/partners/external/`. All bodies are JSON. In code, the SDK names are shown as `JavaScript` / `Python`.

### 7.1 Create the client

```js
const vc = new Varicash({ accessKey, secretKey, baseUrl, timeoutMs });
```
```python
vc = Varicash(access_key, secret_key, base_url=..., timeout=10.0)
```

| JS / Python | Required | Description |
|---|---|---|
| `accessKey` / `access_key` | yes | Public half of the key pair. |
| `secretKey` / `secret_key` | yes | Secret half. |
| `baseUrl` / `base_url` | no | API address. Defaults to Varicash production. Must be `https`. Set to the testing address while testing. |
| `timeoutMs` / `timeout` | no | Per-request timeout. JS: milliseconds (default 10000). Python: seconds (default 10). |

### 7.2 Start a journey (register and link in one call)

`startJourney` / `start_journey` registers the customer (or finds them) and creates their link. Use it unless you need the two steps apart.

```js
const { url, referralId, created, expiresIn } = await vc.startJourney(customer, { platform, lender, returnUrl });
```
```python
j = vc.start_journey(phone, name, platform=None, lender=None, return_url=None, email=None, city=None,
                     date_of_birth=None, pan=None, external_ref=None)
```

In JS, `customer` takes the fields from [7.3](#73-register-a-customer) and the second argument takes the link options from [7.4](#74-create-a-link). In Python they are all named arguments.

**Returns**

| Field | Meaning |
|---|---|
| `url` | The single-use link. Send the customer there. |
| `referralId` / `referral_id` | Varicash's ID for the customer. Store it. |
| `created` | `true` for a new customer, `false` if they were already yours. |
| `expiresIn` / `expires_in` | Seconds until the link expires (900). |

### 7.3 Register a customer

`POST /register-customer/`

Idempotent: registering the same phone again returns the existing customer (HTTP `200`, `created: false`) instead of a duplicate. A new customer returns HTTP `201`.

```js
const { referralId, created } = await vc.registerCustomer({ phone, name, email, city, dateOfBirth, pan, externalRef });
```
```python
reg = vc.register_customer(phone, name, email=None, city=None, date_of_birth=None, pan=None, external_ref=None)
```

| JS / Python | Body field | Required | Rules |
|---|---|---|---|
| `phone` | `phone_number` | yes | Exactly 10 digits. No `+91`, spaces or dashes. Anything else fails with `INVALID_PHONE` before a request is sent. |
| `name` | `full_name` | yes | Up to 100 characters, not blank. |
| `email` | `email` | no | A valid email address. |
| `city` | `city` | no | Up to 100 characters. |
| `dateOfBirth` / `date_of_birth` | `date_of_birth` | no | `YYYY-MM-DD`, for example `1990-01-02`. |
| `pan` | `pan` | no | 10-character PAN, for example `ABCDE1234F`. Lower case is upper-cased. An invalid PAN returns `INVALID_REQUEST`. |
| `externalRef` / `external_ref` | `external_ref` | no | Your own ID for the user, up to 100 characters. |

Optional fields you leave out are simply not sent.

**Returns:** `referralId` / `referral_id`, `created`, and `raw` (the server's full response).

**Possible errors:** `INVALID_PHONE`, `INVALID_REQUEST`, `NOT_ELIGIBLE` (the person is already onboarded or belongs to another partner), `RATE_LIMITED`.

**REST example**
```bash
curl -X POST "$BASE/v1/api/partners/external/register-customer/" \
  -H "X-Varicash-Access-Key: $VC_ACCESS_KEY" -H "X-Varicash-Secret-Key: $VC_SECRET_KEY" \
  -H "Content-Type: application/json" \
  -d '{"phone_number":"9876543210","full_name":"Asha Rao","external_ref":"USR-1029"}'
```
```json
{ "status": "success", "referral_id": "7856726d-c751-4dbc-8a54-525a2de9fa2f", "external_ref": "USR-1029", "created": true }
```

### 7.4 Create a link

`POST /create-client-token/`

Makes a fresh single-use link for an already-registered customer. Use it when the first link expired or was used.

```js
const { url, expiresIn } = await vc.createClientToken({ referralId, platform, lender, returnUrl });
```
```python
link = vc.create_client_token(referral_id=None, phone=None, platform=None, lender=None, return_url=None)
```

| JS / Python | Body field | Required | Rules |
|---|---|---|---|
| `referralId` / `referral_id` | `referral_id` | one of these two | The ID from registration. |
| `phone` | `phone_number` | one of these two | The 10-digit phone, if you don't have the ID. Give exactly one of the two. |
| `platform` | `platform` | no | Your product name, up to 100 characters, shown on the page. Defaults to the name configured for your company. If neither exists the call fails with `ACCOUNT_NOT_ENABLED`. |
| `lender` | `lender` | no | The lender the page opens first. Letters, numbers and underscore only, up to 50 characters, for example `SIB`. Omit to show all lenders. |
| `returnUrl` / `return_url` | `return_url` | no | Where to send the customer when they finish. Must be `https` and on your **approved domains** list (subdomains of an approved domain also work). Otherwise `INVALID_REQUEST`. Defaults to your company's default. |

**Returns:** `url` and `expiresIn` / `expires_in` (900 seconds).

```json
{ "status": "success", "referral_id": "7856726d-...", "url": "https://.../partnerPlatform?platform=WealthPro&...&ssoToken=...", "expires_in": 900 }
```

The link is single use: once opened, it cannot be used again. Treat it like a password and do not log it.

### 7.5 Get one customer

`GET /customers/?referral_id=...` or `GET /customers/?external_ref=...`

```js
const s = await vc.getCustomer({ referralId });      // or { externalRef }
```
```python
s = vc.get_customer(referral_id=...)                  # or external_ref=...  (exactly one)
```

**Returns**

| Field | Meaning |
|---|---|
| `referral_id`, `external_ref` | The two IDs for this customer. |
| `stage` | `registered`: nothing started. `in_progress`: applying with a lender. `completed`: a credit line is active. |
| `lenders` | One entry per lender (below), or `null` if lender data is unavailable. |
| `lenders_unavailable` | `true` when `lenders` is `null`. Retry later. |
| `journey` / `journey_unavailable` | Journey steps, or `null` plus `true` when unavailable. |
| `updated_at` | When this customer last changed. |

Each `lenders` entry:

| Field | Meaning |
|---|---|
| `lender` | Lender code. |
| `provider` | Provider name. |
| `platform` | Lender platform name. |
| `status` | State of the application or credit line with this lender. |
| `step` | Current step of the application. |
| `sanctioned_amount` | Amount approved, when known. |
| `updated_at` | When this entry last changed. |

**Always trust this call over anything the customer's browser reports.** Browser messages can be faked.

### 7.6 List customers

`GET /customers/`

```js
const page = await vc.listCustomers({ page: 1, pageSize: 5 });
```
```python
page = vc.list_customers(page=1, page_size=5)
```

| JS / Python | Query | Rules |
|---|---|---|
| `page` | `page` | Starts at 1. Default 1. |
| `pageSize` / `page_size` | `page_size` | **2 to 5**. Default 5. Outside that range returns `INVALID_REQUEST`. |

**Returns**
```json
{ "status": "success", "page": 1, "page_size": 5, "count": 12, "has_next": true, "results": [ /* same shape as 7.5 */ ] }
```
Newest customers first. Keep requesting `page + 1` while `has_next` is `true`.

### 7.7 Read your webhook setup

`GET /webhook/`. No parameters, read-only. Varicash configures your webhook.

```js
const w = await vc.getWebhook();      // { webhook_url, events, subscribed_at }
```
```python
w = vc.get_webhook()
```

`webhook_url` is `null` if none is set. See [Webhooks](#10-webhooks).

## 8. Client page API reference

Optional. Use this only if you want to build your own screens instead of sending the customer to Varicash's page.

Flow: open a session with the link, record consent, then call the page endpoints. These use a **session token**, not your keys, so they can run in the customer's browser or app. Base path: `{baseUrl}/v1/api/partners/client/`.

**JavaScript** import: `@varicash/whitelabel-sdk/client`. **Python**: `from varicash_whitelabel import ClientSession`.

### 8.1 Open a session

`POST /session/` with `{ "sso_token": "..." }`

```js
const s = await ClientSession.fromUrl(url, { baseUrl });   // or ClientSession.open(ssoToken)
```
```python
s = ClientSession.from_url(url, base_url=...)               # or ClientSession(sso_token)
```

**This uses up the link.** The response (also in `s.info` / `s.info`) includes the consent terms (`consent_terms.version` and `.text`), your branding, a masked customer name, `otp_required` and `consent`.

A session lasts **30 minutes** and can be renewed up to **2 hours** after opening. The SDK renews it for you. Calls use the header `Authorization: ClientSession <token>`.

### 8.2 Calls

| Step | JS / Python | Endpoint | What it does |
|---|---|---|---|
| OTP (only if `otp_required`) | `sendOtp(resend)` / `send_otp(resend)` | `POST /otp/send/` | Texts a code to the customer. |
| | `verifyOtp(code)` / `verify_otp(code)` | `POST /otp/verify/` | Checks the code. Returns a newer session token (kept for you). |
| Consent | `consent()` | `POST /consent/` | Records consent. **Required first.** Show `consent_terms.text` to the customer before calling. Returns a newer session token (kept for you). |
| Profile | `getProfile()` / `get_profile()` | `GET /profile/` | Details on file, masked, and what is `missing` (`date_of_birth`, `pan_number`). |
| | `updateProfile({dateOfBirth, panNumber})` / `update_profile(date_of_birth, pan_number)` | `PUT /profile/` | Fills in missing details once. `YYYY-MM-DD` and a valid PAN. |
| Lenders | `lenders()` | `GET /lenders/` | Lenders you offer, with rates and the customer's state with each. |
| Journey | `journey()` | `GET /journey/` | Steps per lender, with amounts where known. |
| Apply | `apply(platform, geo?)` | `POST /apply/` | Starts the application with a lender. `platform` is the lender id from `lenders()`. Optional `latitude`, `longitude`. Returns `apply_credit_link`, a link to send the customer to. **Creates a real application.** |
| Renew | `refresh()` | `POST /session/refresh/` | Extends the session. Done automatically. |

Important behaviours:

- Until `consent()` is called, profile, lenders, journey and apply return `CONSENT_REQUIRED`.
- `consent()` and `verifyOtp()` return a **new** session token. The old one keeps its old state, so keep using the same `ClientSession` object and the SDK handles it.
- If name, date of birth or PAN is missing, `apply` returns `PROFILE_INCOMPLETE` with the missing fields in `.body.missing`. Collect them with `updateProfile`, then apply again.

## 9. Embedding the journey page

To keep the customer inside your web page, embed the Varicash page in an iframe instead of redirecting.

```ts
import { mount } from "@varicash/whitelabel-sdk/embed";
const unmount = mount(document.getElementById("loan")!, url, { onMessage: (m) => console.log(m), height: "100%" });
// later: unmount();
```

- `url` must be `https`.
- Messages are delivered only when they come from the journey's own origin and iframe.
- Treat messages as hints for your UI. **Confirm real status on your server with `getCustomer`.**
- The iframe is sandboxed. Only the `url` goes to the browser. Never the keys.

Or simply redirect the customer's browser to `url`.

## 10. Webhooks

Varicash can POST events to a URL you give your contact, as customers move through the journey.

> **Status:** the sender is not built yet, so no events are delivered today. `getWebhook` already works. The format below is what to expect.

| Event | When |
|---|---|
| `customer.registered` | A customer was registered. |
| `application.created` | An application started with a lender. |
| `application.step_changed` | The application moved to a new step. |
| `credit_line.activated` | A credit line became active. |
| `credit_line.closed` | A credit line was closed. |
| `credit_line.amounts_updated` | Sanctioned or withdrawal amounts changed. |

Body:
```json
{
  "event_id": "…", "event": "application.step_changed", "occurred_at": "2026-12-19T10:15:00Z",
  "referral_id": "7856726d-…", "external_ref": "USR-1029", "lender": "SIB", "step": "kyc",
  "amounts": { "sanctioned_amount": 100000 }
}
```
Headers: `X-Varicash-Event-Id`, `X-Varicash-Event`, `X-Varicash-Timestamp`. The `lender`, `step`, `amounts` and `external_ref` fields appear only when they apply.

**Webhooks are not signed**, so anyone who learns your URL could send fakes. Therefore:

1. **Deduplicate on `event_id`.** An event can arrive more than once.
2. **Confirm with `getCustomer`** before acting on money or status.
3. Reply with a 2xx quickly and do slow work afterwards.
4. Do not rely on order. Use `occurred_at`.

## 11. Errors

Every failed call throws (JS) or raises (Python) an `ApiError` with:

| Property | Meaning |
|---|---|
| `code` | A stable code from the table below. Branch on this. |
| `status` | HTTP status. |
| `message` | Human-readable text. |
| `body` | The server's body for 4xx errors (for example `details`, `missing`). Empty for 5xx. |
| `requestId` / `request_id` | A request ID when the server sends one. Include it when contacting support. |

REST errors look like `{ "status": "error", "code": "…", "error": "…" }`. The SDK maps internal codes to the public codes below.

| Code | HTTP | Meaning | What to do |
|---|---|---|---|
| `INVALID_PHONE` | 400 | Phone is not 10 digits. | Fix the input. |
| `INVALID_REQUEST` | 400 / 403 | Bad input, `returnUrl` domain not approved, or a reserved test number. | Read `body.details`. Fix the input. |
| `AUTH_FAILED` | 401 | Unknown, revoked or expired key, or wrong secret. | Check the keys. Rotate if expired. |
| `IP_NOT_ALLOWED` | 403 | Your server IP is not on the allowlist. | Ask Varicash to add it. |
| `ACCOUNT_NOT_ENABLED` | 403 / 409 | API not switched on, or not fully set up for your company. | Contact Varicash. |
| `NOT_FOUND` | 404 | Not one of your customers. | Check the ID. |
| `NOT_ELIGIBLE` | 409 | Customer is already onboarded or with another partner. | Do not retry. |
| `CLIENT_INACTIVE` | 409 | Customer is no longer active with you. | Register again if appropriate. |
| `LINK_INVALID` | 401 | Link already used, expired or malformed, or the session expired. | Create a new link. |
| `OTP_REQUIRED` | 403 | Client page: verify the OTP first. | Call `sendOtp`, `verifyOtp`. |
| `CONSENT_REQUIRED` | 403 | Client page: record consent first. | Call `consent()`. |
| `PROFILE_INCOMPLETE` | 409 | Client page: name, date of birth or PAN missing. | See `body.missing`, then `updateProfile`. |
| `LENDER_NOT_OFFERED` | 403 | That lender isn't available to this customer. | Choose another. |
| `RATE_LIMITED` | 429 | Too many requests, still limited after retries. | Back off. |
| `SERVICE_UNAVAILABLE` | 502 / 503 | Varicash or a service behind it is temporarily down. | Retry later. |
| `SERVER_ERROR` | 5xx | Still failing after retries. | Back off, then contact support with the time of the call. |
| `REQUEST_FAILED` | other | Anything else. | Read `message`. |

```js
try { await vc.startJourney(customer); }
catch (e) { if (e.code === "RATE_LIMITED") { /* wait */ } else throw e; }
```
```python
try:
    vc.start_journey(phone, name)
except ApiError as e:
    if e.code == "RATE_LIMITED": ...
```

## 12. Limits and retries

| Limit | Value |
|---|---|
| Registrations per phone | 3 per hour |
| Registrations per company | a daily cap (default 1000) |
| Link lifetime | 15 minutes, single use |
| Client session | 30 minutes, renewable up to 2 hours |
| List page size | 2 to 5 |
| Key lifetime | about 6 months |

The SDKs automatically retry **429, 5xx and network errors twice**, waiting for `Retry-After` when the server sends it. This is safe for every call: registering again returns the existing customer, reads are reads, and an extra link is harmless because links are single use.

If you call the REST API directly, apply the same retry rule yourself.

## 13. Security checklist

- Keep the secret key on the server, in a secret manager or environment variable. Never in a browser, mobile app, repo or log.
- Send customers only the `url`. Treat it like a password. Do not log or share it.
- Call only from allowlisted IPs, and keep the list short.
- Rotate the key before it expires, and immediately if it may have leaked.
- Verify status on your server with `getCustomer`. Do not trust browser callbacks or unsigned webhooks.
- Use `https` everywhere. The SDKs refuse plain `http` (except `localhost`, for local development).

## 14. Testing

Use the testing environment with test phone numbers. The step-by-step guide and a ready-made smoke test for both languages are in [`TESTING.md`](../TESTING.md).

## 15. Go-live checklist

- [ ] You have production keys, and the production servers' IPs are on the allowlist.
- [ ] `baseUrl` points to production (or is left at the default). Testing addresses removed.
- [ ] Keys are in a secret manager, not in code.
- [ ] Your `returnUrl` domain is approved by Varicash.
- [ ] You store `referral_id` (and optionally `external_ref`) per user.
- [ ] You handle `RATE_LIMITED`, `SERVICE_UNAVAILABLE`, `LINK_INVALID` and `NOT_ELIGIBLE`.
- [ ] Status shown to users comes from `getCustomer`, not from browser messages.
- [ ] Webhook handler (when available) dedupes on `event_id` and replies 2xx quickly.
- [ ] A plan exists to rotate keys before they expire.

## 16. FAQ

**Do I have to use the SDK?** No. It wraps the REST API described above. It adds retries, validation and typed errors.

**Can I register a customer and make the link later?** Yes. Call `registerCustomer`, then `createClientToken` when needed.

**The link says it is invalid.** Links work once and last 15 minutes. Create a new one with `createClientToken`.

**Can the same phone be registered twice?** Yes, it is safe. You get the existing customer with `created = false`. There is a limit of 3 attempts per phone per hour.

**What phone format do I use?** Exactly 10 digits, for example `9876543210`.

**Why does my call return `IP_NOT_ALLOWED`?** The server's public IP is not on your allowlist. Ask Varicash to add it. It also happens when your hosting changes IP.

**How do I know a customer finished?** Call `getCustomer` and check `stage`. `completed` means a credit line is active.

**Is `apply` safe to call repeatedly?** No, it creates a real application each time. Call it once per customer decision.
