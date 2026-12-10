# Drill 01: a developer breaks a test. Can they fix it without asking anyone?

## Break it

In `services/orders-api/src/app.js`, accept zero-quantity orders by mistake:

```diff
- if (!Number.isInteger(o.quantity) || o.quantity <= 0)
+ if (!Number.isInteger(o.quantity) || o.quantity < 0)
```

## What CI shows (real output)

```
$ npm test
✔ health returns ok (29.041357ms)
✔ valid order is accepted and can be read back (11.022166ms)
✖ invalid order is rejected with all reasons (4.629904ms)
✔ malformed JSON is a 400, not a 500 (7.977426ms)
✔ oversized body is rejected (4.886616ms)
✔ validateOrder accepts a real ISIN (0.221278ms)
ℹ tests 6
ℹ pass 5
ℹ fail 1
✖ failing tests:
✖ invalid order is rejected with all reasons (4.629904ms)
```

## What ci-doctor posts on the PR (real output)

```
### ci-doctor
**Unit tests failed** (owner: service team)
- Evidence (line 14): `ℹ fail 1`
- Detail: `invalid order is rejected with all reasons`
- Fix: Run `npm test` locally; the failing test names are listed above this line in the log.
```

The test-name line matters: developers shouldn't have to scroll through 300 lines of
log to find which test failed. The "owner" field tells them it's their fix, not a
platform problem, so nobody opens a ticket for it.

## Fix

Revert the comparison; `npm test` shows 6/6 passing.
