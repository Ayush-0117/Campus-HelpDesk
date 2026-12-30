FROM docker.io/library/node:22-bookworm-slim
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci && chown -R node:node /app
COPY --chown=node:node index.html vite.config.js ./
COPY --chown=node:node src src
USER node
CMD ["./node_modules/.bin/vite","--host","0.0.0.0"]
