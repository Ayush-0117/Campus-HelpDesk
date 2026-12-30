FROM docker.io/library/node:22-bookworm-slim@sha256:c88745c2d38bc82ba20d2bdfdb18423b1d2b8968dbcfc6dbae140044ed14b31e
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci && chown -R node:node /app
COPY --chown=node:node index.html vite.config.js ./
COPY --chown=node:node src src
USER node
CMD ["./node_modules/.bin/vite","--host","0.0.0.0"]
