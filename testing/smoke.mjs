// Smoke test for the JavaScript SDK against the Varicash testing environment.
//   export VC_ACCESS_KEY=... VC_SECRET_KEY=... VC_TEST_PHONE=9000000123   (new phone each run)
//   node testing/smoke.mjs
// Prints PASS/FAIL per step, exits 1 on any failure. Never prints keys or tokens.
import { Varicash, ApiError } from "@varicash/whitelabel-sdk";
import { ClientSession } from "@varicash/whitelabel-sdk/client";

const { VC_ACCESS_KEY: accessKey, VC_SECRET_KEY: secretKey, VC_TEST_PHONE: phone } = process.env;
const baseUrl = process.env.VC_BASE_URL ?? "https://testing.api.partners.varicash.in";
if (!accessKey || !secretKey || !phone) { console.error("Set VC_ACCESS_KEY, VC_SECRET_KEY and VC_TEST_PHONE (see TESTING.md)."); process.exit(1); }

const failed = [];
async function step(name, fn) {
  try { const r = await fn(); console.log(`PASS  ${name}${r ? `  (${r})` : ""}`); }
  catch (e) { failed.push(name); console.log(`FAIL  ${name}  -> ${e instanceof ApiError ? `${e.code} (HTTP ${e.status})` : e.message}`); }
}
const expectError = (code, fn) => async () => {
  try { await fn(); } catch (e) { if (e.code === code) return `got ${code} as expected`; throw new Error(`expected ${code}, got ${e.code ?? e.message}`); }
  throw new Error(`expected ${code}, but the call succeeded`);
};

const vc = new Varicash({ accessKey, secretKey, baseUrl, timeoutMs: 30000 });
const link = { platform: "SDK Test", lender: "SIB", returnUrl: "https://example.com/done" };
let j;
await step("1  startJourney: register + create link", async () => {
  j = await vc.startJourney({ phone, name: "SDK Smoke Test", externalRef: `smoke-${phone}` }, link);
  if (!new URL(j.url).searchParams.get("ssoToken")) throw new Error("link has no ssoToken");
  return `created=${j.created}, expires_in=${j.expires_in ?? j.expiresIn}s`;
});
if (j) {
  await step("2  register again is idempotent", async () => { const r = await vc.registerCustomer({ phone, name: "SDK Smoke Test" }); if (r.created !== false) throw new Error("expected created=false"); return "created=false"; });
  await step("3  getCustomer", async () => `stage=${(await vc.getCustomer({ referralId: j.referralId })).stage}`);
  await step("4  listCustomers", async () => `${(await vc.listCustomers()).results?.length} on this page`);
  await step("5  getWebhook", async () => `webhook_url=${(await vc.getWebhook()).webhook_url}`);
  const l = await vc.createClientToken({ referralId: j.referralId, ...link });
  const s = await ClientSession.fromUrl(l.url, { baseUrl, timeoutMs: 60000 }); // uses up the link
  await step("6  client page: profile is refused before consent", expectError("CONSENT_REQUIRED", () => s.getProfile()));
  await step("7  client page: consent", async () => `consent=${(await s.consent()).consent}`);
  await step("8  client page: profile", async () => `missing=${(await s.getProfile()).profile.missing}`);
  await step("9  client page: lenders", async () => (await s.lenders()).lenders.map((x) => x.name).join(", "));
  await step("10 client page: journey", async () => `journey_unavailable=${(await s.journey()).journey_unavailable}`);
  await step("11 the link is single use", expectError("LINK_INVALID", () => ClientSession.fromUrl(l.url, { baseUrl })));
}
await step("12 bad phone is rejected locally", expectError("INVALID_PHONE", () => vc.registerCustomer({ phone: "12345", name: "x" })));
await step("13 unknown key is rejected", expectError("AUTH_FAILED", () => new Varicash({ accessKey: "no-such-key", secretKey: "x", baseUrl }).getWebhook()));
console.log("\n" + (failed.length ? `${failed.length} FAILED: ${failed.join("; ")}` : "ALL PASSED"));
process.exit(failed.length ? 1 : 0);
