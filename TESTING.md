# Testing the Varicash SDK

Test the SDK end to end against the **testing environment**, in about 10 minutes.
No real clients, no real money. Python and JavaScript are covered the same way.

| | |
|---|---|
| Testing API address | Given to you by Varicash. Set it as `VC_BASE_URL` (see below). |
| Production | **Not live yet.** Do not point tests at it. |
| Needs | Python >= 3.9, or Node >= 20 |

## 1. What you need before you start

Ask the SDK owner for these. Do not ask for them in a public chat, and never commit them.

1. **An access key and a secret key** for the test company. The secret is shown once, so store it right away.
2. **Your public IP added to the allowlist.** The API only answers listed IPs. Find yours with `curl https://api.ipify.org` and send it to the SDK owner. If you move networks (VPN, office to home), send the new IP.
3. Keys expire. Ask for a new one when yours stops working.

Put them in your shell, not in a file inside the repo:

```bash
export VC_ACCESS_KEY="paste-access-key"
export VC_SECRET_KEY="paste-secret-key"
export VC_TEST_PHONE="9000000123"   # see "Test phone numbers" below
```

The testing address is given to you by Varicash:

```bash
export VC_BASE_URL="paste-the-testing-address-you-were-given"
```

## 2. Install the SDK

Use the pre-release your Varicash contact points you to (marked **Pre-release** on the
[Releases](https://github.com/varicash/varicash-whitelabel-sdk-releases/releases) page). Replace `<version>` with its number, for example `0.3.0`.

**Python**
```bash
python3 -m venv .venv && . .venv/bin/activate
pip install https://github.com/varicash/varicash-whitelabel-sdk-releases/releases/download/py-v<version>/varicash_whitelabel_sdk-<version>-py3-none-any.whl
```
If pip fails on a custom package index, add `--isolated`.

**JavaScript**
```bash
mkdir vc-test && cd vc-test && npm init -y
npm install https://github.com/varicash/varicash-whitelabel-sdk-releases/releases/download/js-v<version>/varicash-whitelabel-sdk-<version>.tgz
```

The smoke scripts are in the `testing/` folder of this repo. Download them next to your project.

## 3. Run the smoke test (fastest check)

One command runs the full flow and prints PASS or FAIL for each step.

```bash
python testing/smoke.py        # Python
node testing/smoke.mjs         # JavaScript (run from the folder where you installed the SDK; the file uses `import`, so keep the `.mjs` name)
```

Use a **new `VC_TEST_PHONE` every run** (see the rules below). Expected result:

```
PASS  1  start_journey: register + create link  (created=True, expires_in=900s)
PASS  2  register again is idempotent  (created=False)
PASS  3  get_customer  (stage=registered)
PASS  4  list_customers  (5 on this page)
PASS  5  get_webhook  (webhook_url=None)
PASS  6  client page: profile is refused before consent  (got CONSENT_REQUIRED as expected)
PASS  7  client page: consent  (consent=True)
PASS  8  client page: profile  (missing=date_of_birth,pan_number)
PASS  9  client page: lenders  (South Indian Bank, ... )
PASS  10 client page: journey  (journey_unavailable=False)
PASS  11 the link is single use  (got LINK_INVALID as expected)
PASS  12 bad phone is rejected locally  (got INVALID_PHONE as expected)
PASS  13 unknown key is rejected  (got AUTH_FAILED as expected)

ALL PASSED
```

The exact numbers (customer count, lender list) can differ. Any `FAIL` line shows the error code. Look it up in "When something fails" below.

### See every request and response

`verbose.py` / `verbose.mjs` run the same flow plus more calls (16 steps), and print every URL, header, request body and response body.
The secret key is always masked, and login tokens are shortened. Set `VC_SHOW_FULL=1` to print them whole.

```bash
python testing/verbose.py                          # Python
node --env-file=.env testing/verbose.mjs           # JavaScript (Node 20.6+; or export the variables first)
```

It also prints a second journey link at the end. Paste it into a browser to see the page.

## 4. What the smoke test does, step by step

This is the flow your own integration will follow.

| Step | Where it runs | SDK call | What happens |
|---|---|---|---|
| Register a customer and get a link | Your **server** | `start_journey` / `startJourney` | Creates the customer (or returns the existing one) and a link. The link is single use and expires in 15 minutes. |
| Send the client to the link | Your app | redirect to `url` | The client opens the Varicash journey page. |
| Read customer status | Your server | `get_customer`, `list_customers` | Stage and details of your customers. |
| Read your webhook setup | Your server | `get_webhook` | The webhook URL and events registered for you. |
| Use the page APIs yourself (optional) | Your server or app | `ClientSession.from_url` / `fromUrl` | Opens a session from the link, then `consent`, `get_profile`, `lenders`, `journey`. |

Python, as a short sample:

```python
import os
from varicash_whitelabel import Varicash, ClientSession

vc = Varicash(os.environ["VC_ACCESS_KEY"], os.environ["VC_SECRET_KEY"],
              base_url=os.environ["VC_BASE_URL"])

j = vc.start_journey("9000000123", "Test User", platform="SDK Test", lender="SIB",
                     return_url="https://example.com/done")
print(j.url)                       # open this in a browser to see the journey page

s = ClientSession.from_url(j.url, base_url=os.environ["VC_BASE_URL"])
s.consent()                        # required before profile / lenders / journey
print(s.get_profile()["profile"]["missing"])
print([x["name"] for x in s.lenders()["lenders"]])
```

JavaScript, same flow:

```js
import { Varicash } from "@varicash/whitelabel-sdk";
import { ClientSession } from "@varicash/whitelabel-sdk/client";

const baseUrl = process.env.VC_BASE_URL;
const vc = new Varicash({ accessKey: process.env.VC_ACCESS_KEY, secretKey: process.env.VC_SECRET_KEY, baseUrl });

const j = await vc.startJourney({ phone: "9000000123", name: "Test User" },
                                { platform: "SDK Test", lender: "SIB", returnUrl: "https://example.com/done" });
console.log(j.url);                // open this in a browser to see the journey page

const s = await ClientSession.fromUrl(j.url, { baseUrl });
await s.consent();
console.log((await s.getProfile()).profile.missing, (await s.lenders()).lenders.map((l) => l.name));
```

Two things that surprise people:

- **The link works once.** `from_url` / `fromUrl` uses it up. Opening the same link in a browser afterwards shows `LINK_INVALID`. To test both, create a second link with `create_client_token` / `createClientToken`.
- **Consent comes first.** Until `consent()` is called, `get_profile`, `lenders` and `journey` return `CONSENT_REQUIRED`. The SDK keeps the new session token that `consent()` returns for you.

## 5. Test the journey page in a browser

1. Run `start_journey` (or `create_client_token`) and copy the printed `url`.
2. Open it within 15 minutes.
3. Expected: the Varicash page opens and loads the client's journey. You should **not** land on a login page.
4. Open the same link again. Expected: it is rejected, because the link is single use.

If you land on a login page, tell the SDK owner. The testing server's link setting is wrong.

## 6. Test phone numbers (read this)

- Use **made-up 10-digit numbers**, for example `9000000xxx`. The SDK rejects anything that is not 10 digits (`INVALID_PHONE`).
- **Use a new number each run.** Registrations are rate limited per phone number, so reusing one number repeatedly soon trips `RATE_LIMITED`.
- Registering the same phone again is safe. It returns the existing customer (`created=False`).
- Do not use real people's numbers, and do not use reserved test numbers.
- `apply` / `update_profile` are **not** part of the smoke test. `apply` starts a real application on the testing system. Call it only on purpose.

## 7. When something fails

| You see | Meaning | What to do |
|---|---|---|
| `IP_NOT_ALLOWED` (403) | Your public IP is not on the allowlist. | Check `curl https://api.ipify.org`, send it to the SDK owner. Happens again if you change network. |
| `AUTH_FAILED` (401) | Wrong or expired key or secret. | Re-check the env vars. No spaces or quotes in the values. Keys expire. |
| `ACCOUNT_NOT_ENABLED` | API access is off for the test company. | Ask the SDK owner. |
| `RATE_LIMITED` (429) | Too many registrations for one phone in a short time. | Use a new phone number. The SDK already retried twice. |
| `INVALID_PHONE` | Phone is not exactly 10 digits. | Fix the number. |
| `LINK_INVALID` (401) | The link was already used, or it is older than 15 minutes. | Create a new link. |
| `CONSENT_REQUIRED` (403) | You skipped `consent()`, or used the session from before it. | Call `consent()` first and keep using the same session object. |
| `NOT_FOUND` | Unknown customer, or the route is not deployed. | Check the `referral_id`. |
| `SERVICE_UNAVAILABLE` (502/503) | The testing backend, or a service behind it, failed. | Wait a minute and retry. If it persists, send the SDK owner the time and the failing step. |
| `FAIL ... timed out` | A slow first call on the testing server. | Run again. The scripts allow 30 to 60 seconds. |
| Link lands on a login page | Testing server's journey URL is misconfigured. | Tell the SDK owner. |

Every `ApiError` has `.code`, `.status`, and `request_id` / `requestId`. The testing backend does not send a request ID yet, so it is usually empty. Send the time of the call instead.

The full list of error codes is in the README of each SDK. Every call and parameter is explained in the [developer guide](docs/README.md).

## 8. Known limits of the testing environment

- **Production is not live.** The routes are not deployed there yet, so the SDK's default address will fail until it is. Always pass the testing `base_url` / `baseUrl`.
- **Webhooks do not send yet.** `get_webhook` works, but no events will arrive.
- **OTP is off** for the test company, so `send_otp` / `verify_otp` are untested.
- **Not covered by the smoke test:** `update_profile` and `apply`.
- This is a shared testing database. Test customers stay there. Please do not store anything real.

## 9. Reporting a problem

Send the SDK owner:

1. SDK (Python or JS) and version (`0.3.0`).
2. The step name from the smoke output, and the error `code`.
3. The time of the call, with timezone.
4. **Never** send the keys, the secret, or the full link (it holds a login token). The first 8 characters of the `referral_id` are enough.
