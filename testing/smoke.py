"""Smoke test for the Python SDK against the Varicash testing environment.

    export VC_ACCESS_KEY=...  VC_SECRET_KEY=...        # from the SDK owner, never commit them
    export VC_BASE_URL=...                             # testing address from the SDK owner
    export VC_TEST_PHONE=9000000123                    # a made-up 10-digit number, new each run
    python testing/smoke.py

Prints PASS/FAIL per step and exits 1 if anything failed. Never prints keys or tokens.
"""
import os
import sys
import urllib.parse

from varicash_whitelabel import ApiError, ClientSession, Varicash

BASE = os.environ.get("VC_BASE_URL")
KEY, SECRET, PHONE = os.environ.get("VC_ACCESS_KEY"), os.environ.get("VC_SECRET_KEY"), os.environ.get("VC_TEST_PHONE")
if not (KEY and SECRET and PHONE and BASE):
    sys.exit("Set VC_ACCESS_KEY, VC_SECRET_KEY, VC_BASE_URL and VC_TEST_PHONE (see TESTING.md).")

failed = []


def step(name, fn):
    try:
        print(f"PASS  {name}" + (f"  ({r})" if (r := fn()) else ""))
    except ApiError as e:
        failed.append(name)
        print(f"FAIL  {name}  -> {e.code} (HTTP {e.status})")
    except Exception as e:  # noqa: BLE001  a test script should report, not crash
        failed.append(name)
        print(f"FAIL  {name}  -> {type(e).__name__}: {e}")


def expect_error(code, fn):
    try:
        fn()
    except ApiError as e:
        assert e.code == code, f"expected {code}, got {e.code}"
        return f"got {code} as expected"
    raise AssertionError(f"expected {code}, but the call succeeded")


vc = Varicash(KEY, SECRET, base_url=BASE, timeout=30)
ctx = {}


def start():
    ctx["j"] = vc.start_journey(PHONE, "SDK Smoke Test", platform="SDK Test", lender="SIB",
                                return_url="https://example.com/done", external_ref="smoke-" + PHONE)
    query = urllib.parse.parse_qs(urllib.parse.urlparse(ctx["j"].url).query)
    assert "ssoToken" in query, "link has no ssoToken"
    return f"created={ctx['j'].created}, expires_in={ctx['j'].expires_in}s"


def again():
    assert vc.register_customer(PHONE, "SDK Smoke Test").created is False, "repeat registration should return created=False"
    return "created=False"


step("1  start_journey: register + create link", start)
if "j" in ctx:
    ref = ctx["j"].referral_id
    step("2  register again is idempotent", again)
    step("3  get_customer", lambda: "stage=" + vc.get_customer(referral_id=ref)["stage"])
    step("4  list_customers", lambda: f"{len(vc.list_customers().get('results', []))} on this page")
    step("5  get_webhook", lambda: "webhook_url=" + str(vc.get_webhook().get("webhook_url")))

    link = vc.create_client_token(referral_id=ref, platform="SDK Test", lender="SIB", return_url="https://example.com/done")
    cs = ClientSession.from_url(link.url, base_url=BASE, timeout=60)  # opens the session: uses up the link
    step("6  client page: profile is refused before consent", lambda: expect_error("CONSENT_REQUIRED", cs.get_profile))
    step("7  client page: consent", lambda: "consent=" + str(cs.consent()["consent"]))
    step("8  client page: profile", lambda: "missing=" + ",".join(cs.get_profile()["profile"]["missing"]))
    step("9  client page: lenders", lambda: ", ".join(x["name"] for x in cs.lenders()["lenders"]))
    step("10 client page: journey", lambda: "journey_unavailable=" + str(cs.journey().get("journey_unavailable")))
    step("11 the link is single use", lambda: expect_error("LINK_INVALID", lambda: ClientSession.from_url(link.url, base_url=BASE)))

step("12 bad phone is rejected locally", lambda: expect_error("INVALID_PHONE", lambda: vc.register_customer("12345", "x")))
step("13 unknown key is rejected", lambda: expect_error("AUTH_FAILED", Varicash("no-such-key", "x", base_url=BASE).get_webhook))

print("\n" + ("ALL PASSED" if not failed else f"{len(failed)} FAILED: " + "; ".join(failed)))
sys.exit(1 if failed else 0)
