# syntax=docker/dockerfile:1.7
FROM node:26-alpine AS test
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --ignore-scripts
COPY src ./src
COPY test ./test
RUN npm test

FROM node:26-alpine AS runtime
ENV NODE_ENV=production PORT=8080
# The service runs with `node` only. Remove the package managers shipped in the
# base image: they are never used at runtime and carry their own CVEs
# (e.g. npm's bundled cross-spawn, flagged CRITICAL by Trivy).
RUN rm -rf /usr/local/lib/node_modules/npm /usr/local/lib/node_modules/corepack /opt/yarn-* \
    /usr/local/bin/npm /usr/local/bin/npx /usr/local/bin/corepack /usr/local/bin/yarn /usr/local/bin/yarnpkg
WORKDIR /app
COPY --from=test /app/package.json ./
COPY --from=test /app/src ./src
USER node
EXPOSE 8080
HEALTHCHECK --interval=15s --timeout=3s CMD wget -qO- http://127.0.0.1:8080/health || exit 1
CMD ["node", "src/server.js"]
