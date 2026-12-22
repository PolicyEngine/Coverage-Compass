import assert from "node:assert/strict";
import test from "node:test";
import vm from "node:vm";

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
  ["a campaign link with no household", "?utm_source=mailchimp", "?utm_source=mailchimp"],
  ["the plain page", "", ""],
]) {
  test(`${label} has no household in its query`, () => {
    assert.equal(openLink(suffix), expected);
  });
}
