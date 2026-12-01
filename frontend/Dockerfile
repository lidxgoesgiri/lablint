# Development image for infra/docker-compose.yml. Vercel builds production from source.
FROM node:24-alpine

RUN npm install --global pnpm@12.11.2
ENV NEXT_TELEMETRY_DISABLED=1

WORKDIR /app
COPY package.json pnpm-lock.yaml pnpm-workspace.yaml ./
RUN pnpm install --frozen-lockfile
COPY . .

EXPOSE 3000
CMD ["pnpm", "dev", "--hostname", "0.0.0.0"]
