import assert from "node:assert/strict";
import { readdirSync, readFileSync } from "node:fs";
import test from "node:test";
import vm from "node:vm";
import { reloadOnHouseholdLink, setHouseholdParams } from "../src/lib/householdAddress.ts";

// Start the built app on port 3000 before running this test.
const page = "http://127.0.0.1:3000/us/coverage-compass";
const scenario = "s=eyJoIjp7ImFnZSI6NDF9fQ==";
const moved = "#s=eyJoIjp7ImFnZSI6NDF9fQ%3D%3D";

// Run the script the page really sends, before any other script on it.
const html = await (await fetch(page)).text();
const inline = html.slice(html.indexOf("<body")).match(/<script>(.*?)<\/script>/s)[1];

function openLink(suffix) {
  const location = new URL(page + suffix);
  class History {
    state = null;
    replaceState(_state, _title, address) {
      location.href = new URL(address, location).href;
    }
  }
  const history = new History();
  // Analytics wraps this function, so it must never see the older address.
  history.replaceState = () => assert.fail("used the page's own replaceState");
  vm.runInNewContext(inline, { window: { location, history, History }, URLSearchParams });
  return location.href.slice(page.length);
}

for (const [label, suffix, expected] of [
  ["an older link", `?${scenario}`, moved],
  ["an older link from a campaign", `?utm_source=mailchimp&${scenario}`, `?utm_source=mailchimp${moved}`],
  ["a newer link", `#${scenario}`, `#${scenario}`],
  ["a newer link with an unknown tag", `?mc_cid=1#${scenario}`, `#${scenario}`],
  ["an older link with something else after the #", `?${scenario}#_gl=1*x`, moved],
  ["a campaign link with no household", "?utm_source=mailchimp", "?utm_source=mailchimp"],
  ["the plain page", "", ""],
]) {
  test(`${label} has no household in its query`, () => {
    assert.equal(openLink(suffix), expected);
  });
}

test("a household goes after the #, and campaign tags stay", () => {
  const location = new URL(`${page}?utm_source=mailchimp`);
  const history = { replaceState: (_state, _title, address) => (location.href = new URL(address, location).href) };
  globalThis.window = { location, history };
  setHouseholdParams(scenario);
  assert.equal(location.href, `${page}?utm_source=mailchimp#${scenario}`);
  setHouseholdParams("");
  assert.equal(location.href, `${page}?utm_source=mailchimp`);
});

test("only a household link reloads the page, until the page is left", () => {
  let reloads = 0;
  const target = new EventTarget();
  const location = { hash: "", reload: () => (reloads += 1) };
  globalThis.window = Object.assign(target, { location, scrollTo: () => {} });
  const stop = reloadOnHouseholdLink();
  const open = (hash) => {
    location.hash = hash;
    target.dispatchEvent(new Event("hashchange"));
    return reloads;
  };
  assert.equal(open("#main"), 0);
  assert.equal(open("#_gl=1*x"), 0);
  assert.equal(open(`#${scenario}`), 1);
  stop();
  assert.equal(open(`#${scenario}`), 1);
});

test("every form names a destination without the household", () => {
  const source = new URL("../src/", import.meta.url);
  const files = readdirSync(source, { recursive: true }).filter((name) => name.endsWith(".tsx"));
  const code = files.map((name) => readFileSync(new URL(name, source), "utf8")).join("\n");
  assert.ok(code.includes("<form"));
  assert.doesNotMatch(code, /<form(?!\s+action=\{FORM_ACTION\})/);
});
