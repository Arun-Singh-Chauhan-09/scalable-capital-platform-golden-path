// Request handling kept separate from the server so tests need no network port.

const orders = new Map();
let nextId = 1;

export function resetStore() {
  orders.clear();
  nextId = 1;
}

function json(res, status, body) {
  const payload = JSON.stringify(body);
  res.writeHead(status, {
    "content-type": "application/json",
    "content-length": Buffer.byteLength(payload),
  });
  res.end(payload);
}

function readBody(req, limit = 16 * 1024) {
  return new Promise((resolve, reject) => {
    let size = 0;
    const chunks = [];
    // Keep draining past the limit (without buffering) so the client gets a 413
    // response instead of a reset connection.
    req.on("data", (c) => {
      size += c.length;
      if (size <= limit) chunks.push(c);
    });
    req.on("end", () => {
      if (size > limit) reject(Object.assign(new Error("payload too large"), { status: 413 }));
      else resolve(Buffer.concat(chunks).toString("utf8"));
    });
    req.on("error", reject);
  });
}

export function validateOrder(o) {
  const errors = [];
  if (!o || typeof o !== "object") return ["body must be a JSON object"];
  if (typeof o.isin !== "string" || !/^[A-Z]{2}[A-Z0-9]{9}[0-9]$/.test(o.isin)) errors.push("isin must be a 12-character ISIN");
  if (!["buy", "sell"].includes(o.side)) errors.push("side must be buy or sell");
  if (!Number.isInteger(o.quantity) || o.quantity <= 0) errors.push("quantity must be a positive integer");
  return errors;
}

export async function handle(req, res) {
  const url = new URL(req.url, "http://localhost");
  try {
    if (req.method === "GET" && url.pathname === "/health") {
      return json(res, 200, { status: "ok", version: process.env.APP_VERSION ?? "dev" });
    }
    if (req.method === "POST" && url.pathname === "/orders") {
      let body;
      try {
        body = JSON.parse(await readBody(req));
      } catch (e) {
        if (e.status) throw e;
        return json(res, 400, { errors: ["invalid JSON"] });
      }
      const errors = validateOrder(body);
      if (errors.length) return json(res, 422, { errors });
      const order = { id: nextId++, isin: body.isin, side: body.side, quantity: body.quantity, status: "accepted" };
      orders.set(order.id, order);
      return json(res, 201, order);
    }
    const m = url.pathname.match(/^\/orders\/(\d+)$/);
    if (req.method === "GET" && m) {
      const order = orders.get(Number(m[1]));
      return order ? json(res, 200, order) : json(res, 404, { errors: ["not found"] });
    }
    return json(res, 404, { errors: ["not found"] });
  } catch (e) {
    return json(res, e.status ?? 500, { errors: [e.status ? e.message : "internal error"] });
  }
}
