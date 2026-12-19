// Runs every SDK call against the testing environment and prints each HTTP request and response.
//   node --env-file=.env verbose.mjs      (VC_ACCESS_KEY, VC_SECRET_KEY, VC_BASE_URL, VC_TEST_PHONE: new phone each run)
// The secret key is always masked. Login tokens are shortened; set VC_SHOW_FULL=1 to see them whole.
// Not run: updateProfile and apply (apply creates a real application).
import { Varicash } from "@varicash/whitelabel-sdk";
import { ClientSession } from "@varicash/whitelabel-sdk/client";

const { VC_ACCESS_KEY: accessKey, VC_SECRET_KEY: secretKey, VC_BASE_URL: baseUrl, VC_TEST_PHONE: phone, VC_SHOW_FULL } = process.env;
if (!accessKey || !secretKey || !baseUrl || !phone) { console.error("Set VC_ACCESS_KEY, VC_SECRET_KEY, VC_BASE_URL and VC_TEST_PHONE (see TESTING.md)."); process.exit(1); }

const short = (t) => (VC_SHOW_FULL === "1" || t.length < 24 ? t : `${t.slice(0, 12)}...(${t.length} chars)`);
const clean = (s) => s
  .replace(/("(?:session_token|sso_token)"\s*:\s*")([^"]+)/g, (_, a, b) => a + short(b))
  .replace(/(ssoToken=)([^&\s"]+)/g, (_, a, b) => a + short(b));
const indent = (s) => s.split("\n").join("\n      ");

const showFetch = async (url, init = {}) => {
  console.log(`\n  --> ${init.method ?? "GET"} ${clean(String(url))}`);
  for (const [k, v] of Object.entries(init.headers ?? {})) {
    const l = k.toLowerCase();
    console.log(`      ${k}: ${l === "x-varicash-secret-key" ? "********" : l === "x-varicash-access-key" ? v.slice(0, 10) + "********" : l === "authorization" ? short(v) : v}`);
  }
  if (init.body) console.log("      body:", clean(String(init.body)));
  const res = await fetch(url, init);
  const raw = await res.clone().text();
  console.log(`  <-- HTTP ${res.status}`);
  try { console.log("      " + indent(clean(JSON.stringify(JSON.parse(raw), null, 2)))); } catch { console.log("      " + clean(raw)); }
  return res;
};

const title = (n, t) => console.log(`\n${"=".repeat(72)}\n${n}. ${t}\n${"=".repeat(72)}`);
const attempt = async (fn) => { try { return await fn(); } catch (e) { console.log(`  !! ${e.code ? `ApiError: code=${e.code} status=${e.status} message=${e.message}` : e.message}`); } };

const vc = new Varicash({ accessKey, secretKey, baseUrl, timeoutMs: 30000, fetch: showFetch });
const opts = { baseUrl, timeoutMs: 60000, fetch: showFetch };

title(1, "startJourney: register the customer and create the link");
const j = await vc.startJourney({ phone, name: "Verbose Test", externalRef: `verbose-${phone}` },
  { platform: "SDK Test", lender: "SIB", returnUrl: "https://example.com/done" });
console.log(`\n  SDK returned: created=${j.created} referralId=${j.referralId} expiresIn=${j.expiresIn}`);
console.log("  link query parameters:", Object.fromEntries([...new URL(j.url).searchParams].map(([k, v]) => [k, short(v)])));

title(2, "registerCustomer again (same phone): must not create a duplicate");
console.log(`\n  SDK returned: created=${(await vc.registerCustomer({ phone, name: "Verbose Test" })).created} (expected false)`);

title(3, "createClientToken: a second link for the same customer");
const link2 = await vc.createClientToken({ referralId: j.referralId, platform: "SDK Test", returnUrl: "https://example.com/done" });
console.log(`\n  OPEN THIS IN A BROWSER (unused, single use, 15 min):\n\n  ${link2.url}\n`);

title(4, "getCustomer by referralId");
await vc.getCustomer({ referralId: j.referralId });
title(5, "getCustomer by your own externalRef");
await vc.getCustomer({ externalRef: `verbose-${phone}` });
title(6, "listCustomers (page 1, 2 per page)");
await vc.listCustomers({ page: 1, pageSize: 2 });
title(7, "getWebhook");
await vc.getWebhook();

title(8, "client page: open a session with the link (uses the link up)");
const s = await ClientSession.fromUrl(j.url, opts);
title(9, "client page: profile BEFORE consent is refused");
await attempt(() => s.getProfile());
title(10, "client page: consent (returns a new session token, the SDK keeps it)");
await s.consent();
title(11, "client page: profile");
await s.getProfile();
title(12, "client page: lenders");
await s.lenders();
title(13, "client page: journey");
await s.journey();
title(14, "the first link cannot be used twice");
await attempt(() => ClientSession.fromUrl(j.url, opts));
title(15, "bad phone number is rejected before any request is sent");
await attempt(() => vc.registerCustomer({ phone: "12345", name: "x" }));
title(16, "wrong key is rejected");
await attempt(() => new Varicash({ accessKey: "no-such-key", secretKey: "wrong", baseUrl, fetch: showFetch }).getWebhook());

console.log("\nDone. Link 2 was not opened. Paste it in a browser to see the journey page:");
console.log("\n  " + link2.url);
