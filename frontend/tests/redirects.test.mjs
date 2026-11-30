import assert from "node:assert/strict";
import test from "node:test";

// Start the built app with npm run start before running this test.
const origin = "http://127.0.0.1:3000";
const basePath = "/us/coverage-compass";
const publicUrl = `https://www.policyengine.org${basePath}`;
const directHost = "coverage-compass-policy-engine.vercel.app";

for (const [path, suffix] of [
  ["/", ""],
  [basePath, ""],
  [`${basePath}/api/simulate?source=bookmark`, "/api/simulate?source=bookmark"],
]) {
  test(`redirects a direct request for ${path}`, async () => {
    const response = await fetch(`${origin}${path}`, {
      method: "HEAD",
      headers: { "x-forwarded-host": directHost },
      redirect: "manual",
    });

    assert.equal(response.status, 308);
    assert.equal(response.headers.get("location"), `${publicUrl}${suffix}`);
  });
}

for (const headers of [
  {},
  { "x-forwarded-host": "www.policyengine.org" },
  { "x-forwarded-host": "coverage-compass-preview.vercel.app" },
  { "x-forwarded-host": "coverage-compass-policy-engineXvercelXapp" },
]) {
  test(`serves the app for ${headers["x-forwarded-host"] ?? "no forwarded host"}`, async () => {
    const response = await fetch(`${origin}${basePath}`, {
      method: "HEAD",
      headers,
      redirect: "manual",
    });

    assert.equal(response.status, 200);
  });
}
