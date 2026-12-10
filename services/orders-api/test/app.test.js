import { test, beforeEach, after } from "node:test";
import assert from "node:assert/strict";
import { createServer } from "node:http";
import { handle, resetStore, validateOrder } from "../src/app.js";

const server = createServer(handle);
await new Promise((r) => server.listen(0, r));
const base = `http://127.0.0.1:${server.address().port}`;
after(() => server.close());
beforeEach(() => resetStore());

const post = (body) =>
  fetch(`${base}/orders`, { method: "POST", headers: { "content-type": "application/json" }, body });

test("health returns ok", async () => {
  const r = await fetch(`${base}/health`);
  assert.equal(r.status, 200);
  assert.equal((await r.json()).status, "ok");
});

test("valid order is accepted and can be read back", async () => {
  const r = await post(JSON.stringify({ isin: "IE00B4L5Y983", side: "buy", quantity: 3 }));
  assert.equal(r.status, 201);
  const order = await r.json();
  const back = await fetch(`${base}/orders/${order.id}`);
  assert.deepEqual(await back.json(), order);
});

test("invalid order is rejected with all reasons", async () => {
  const r = await post(JSON.stringify({ isin: "nope", side: "hold", quantity: 0 }));
  assert.equal(r.status, 422);
  assert.equal((await r.json()).errors.length, 3);
});

test("malformed JSON is a 400, not a 500", async () => {
  const r = await post("{not json");
  assert.equal(r.status, 400);
});

test("oversized body is rejected", async () => {
  const r = await post(JSON.stringify({ pad: "x".repeat(20_000) }));
  assert.equal(r.status, 413);
});

test("validateOrder accepts a real ISIN", () => {
  assert.deepEqual(validateOrder({ isin: "US0378331005", side: "sell", quantity: 1 }), []);
});
