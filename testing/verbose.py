"""Runs every SDK call against the testing environment and prints each HTTP request and response.

    export VC_ACCESS_KEY=... VC_SECRET_KEY=... VC_BASE_URL=... VC_TEST_PHONE=9000000123   # new phone each run
    python testing/verbose.py

The secret key is always masked. Login tokens are shortened; set VC_SHOW_FULL=1 to see them whole.
Not run: update_profile and apply (apply creates a real application).
"""
import json
import os
import re
import sys
import urllib.parse

from varicash_whitelabel import ApiError, ClientSession, Varicash
from varicash_whitelabel import _urllib_transport

BASE, KEY, SECRET, PHONE = (os.environ.get(k) for k in ("VC_BASE_URL", "VC_ACCESS_KEY", "VC_SECRET_KEY", "VC_TEST_PHONE"))
if not (BASE and KEY and SECRET and PHONE):
    sys.exit("Set VC_ACCESS_KEY, VC_SECRET_KEY, VC_BASE_URL and VC_TEST_PHONE (see TESTING.md).")
FULL = os.environ.get("VC_SHOW_FULL") == "1"


def short(t):  # shorten long tokens unless VC_SHOW_FULL=1
    return t if FULL or len(t) < 24 else f"{t[:12]}...({len(t)} chars)"


def clean(text):
    text = re.sub(r'("(?:session_token|sso_token)"\s*:\s*")([^"]+)', lambda m: m[1] + short(m[2]), text)
    text = re.sub(r"(ssoToken=)([^&\s\"]+)", lambda m: m[1] + short(m[2]), text)
    return text


def show(transport):
    def wrapped(method, url, headers, body, timeout):
        print(f"\n  --> {method} {clean(url)}")
        for k, v in headers.items():
            v = ("********" if k.lower() == "x-varicash-secret-key" else v[:10] + "********" if k.lower() == "x-varicash-access-key"
                 else short(v) if k.lower() == "authorization" else v)
            print(f"      {k}: {v}")
        if body:
            print("      body:", clean(body.decode()))
        status, rh, raw = transport(method, url, headers, body, timeout)
        print(f"  <-- HTTP {status}")
        try:
            print("      " + clean(json.dumps(json.loads(raw), indent=2)).replace("\n", "\n      "))
        except ValueError:
            print("      " + clean(raw.decode(errors="replace")))
        return status, rh, raw
    return wrapped


def title(n, text):
    print(f"\n{'=' * 72}\n{n}. {text}\n{'=' * 72}")


def attempt(fn):
    try:
        return fn()
    except ApiError as e:
        print(f"  !! ApiError: code={e.code} status={e.status} message={e}")


vc = Varicash(KEY, SECRET, base_url=BASE, timeout=30, _transport=show(_urllib_transport))

title(1, "start_journey: register the customer and create the link")
j = vc.start_journey(PHONE, "Verbose Test", platform="SDK Test", lender="SIB",
                     return_url="https://example.com/done", external_ref="verbose-" + PHONE)
print(f"\n  SDK returned: created={j.created} referral_id={j.referral_id} expires_in={j.expires_in}")
print("  link query parameters:", {k: short(v[0]) for k, v in urllib.parse.parse_qs(urllib.parse.urlparse(j.url).query).items()})

title(2, "register_customer again (same phone): must not create a duplicate")
r = vc.register_customer(PHONE, "Verbose Test")
print(f"\n  SDK returned: created={r.created} (expected False)")

title(3, "create_client_token: a second link for the same customer")
link2 = vc.create_client_token(referral_id=j.referral_id, platform="SDK Test", return_url="https://example.com/done")
print(f"\n  SDK returned: expires_in={link2.expires_in}")
print("\n  OPEN THIS IN A BROWSER (unused, single use, 15 min):\n\n  " + link2.url + "\n")

title(4, "get_customer by referral_id")
vc.get_customer(referral_id=j.referral_id)

title(5, "get_customer by your own external_ref")
vc.get_customer(external_ref="verbose-" + PHONE)

title(6, "list_customers (page 1, 2 per page)")
vc.list_customers(page=1, page_size=2)

title(7, "get_webhook")
vc.get_webhook()

title(8, "client page: open a session with the link (uses the link up)")
s = ClientSession.from_url(j.url, base_url=BASE, timeout=60, _transport=show(_urllib_transport))

title(9, "client page: profile BEFORE consent is refused")
attempt(s.get_profile)

title(10, "client page: consent (returns a new session token, the SDK keeps it)")
s.consent()

title(11, "client page: profile")
s.get_profile()

title(12, "client page: lenders")
s.lenders()

title(13, "client page: journey")
s.journey()

title(14, "the first link cannot be used twice")
attempt(lambda: ClientSession.from_url(j.url, base_url=BASE, _transport=show(_urllib_transport)))

title(15, "bad phone number is rejected before any request is sent")
attempt(lambda: vc.register_customer("12345", "x"))

title(16, "wrong key is rejected")
attempt(Varicash("no-such-key", "wrong", base_url=BASE, _transport=show(_urllib_transport)).get_webhook)

print("\nDone. Link 2 was not opened. Paste it in a browser to see the journey page:")
print("\n  " + link2.url)
