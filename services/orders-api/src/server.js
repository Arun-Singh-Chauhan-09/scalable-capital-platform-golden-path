import { createServer } from "node:http";
import { handle } from "./app.js";

const port = Number(process.env.PORT ?? 8080);
const server = createServer(handle);

server.listen(port, () => console.log(JSON.stringify({ msg: "listening", port })));

// ECS sends SIGTERM and waits stopTimeout seconds; finish in-flight requests first.
for (const sig of ["SIGTERM", "SIGINT"]) {
  process.on(sig, () => {
    console.log(JSON.stringify({ msg: "shutting down", signal: sig }));
    server.close(() => process.exit(0));
    setTimeout(() => process.exit(1), 10_000).unref();
  });
}
