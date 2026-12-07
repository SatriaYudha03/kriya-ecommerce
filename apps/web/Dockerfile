# syntax=docker/dockerfile:1
# ---- Dasar: Node + pnpm (proyek ini memakai pnpm-lock.yaml sebagai lockfile utama) ----
FROM node:22-alpine AS base
RUN npm install -g pnpm@10.28.0
WORKDIR /app

# ---- Tahap 1: dependensi (ter-cache selama lockfile tidak berubah) ----
FROM base AS deps
COPY package.json pnpm-lock.yaml pnpm-workspace.yaml ./
# --frozen-lockfile: gagal bila lockfile tidak sinkron dengan package.json (perilaku seperti npm ci)
RUN pnpm install --frozen-lockfile

# ---- Tahap 2: build Next.js ----
FROM base AS build
COPY --from=deps /app/node_modules ./node_modules
COPY . .
# NEXT_PUBLIC_* DITANAM ke bundle JavaScript saat build, bukan dibaca saat container jalan.
# Karena itu harus dikirim sebagai build-arg. Jangan taruh secret di sini (terlihat publik).
ARG NEXT_PUBLIC_SUPABASE_URL
ARG NEXT_PUBLIC_SUPABASE_ANON_KEY
ARG NEXT_PUBLIC_API_URL
ARG NEXT_PUBLIC_CHAT_WEBHOOK_URL
ARG NEXT_PUBLIC_USE_FIXTURES=false
ENV NEXT_PUBLIC_SUPABASE_URL=$NEXT_PUBLIC_SUPABASE_URL \
    NEXT_PUBLIC_SUPABASE_ANON_KEY=$NEXT_PUBLIC_SUPABASE_ANON_KEY \
    NEXT_PUBLIC_API_URL=$NEXT_PUBLIC_API_URL \
    NEXT_PUBLIC_CHAT_WEBHOOK_URL=$NEXT_PUBLIC_CHAT_WEBHOOK_URL \
    NEXT_PUBLIC_USE_FIXTURES=$NEXT_PUBLIC_USE_FIXTURES \
    NEXT_TELEMETRY_DISABLED=1
RUN pnpm run build

# ---- Tahap 3: runtime minimal (output "standalone" dari next.config.ts) ----
FROM node:22-alpine AS run
WORKDIR /app
ENV NODE_ENV=production PORT=3000 HOSTNAME=0.0.0.0 NEXT_TELEMETRY_DISABLED=1
COPY --from=build --chown=node:node /app/public ./public
COPY --from=build --chown=node:node /app/.next/standalone ./
COPY --from=build --chown=node:node /app/.next/static ./.next/static
USER node
EXPOSE 3000
HEALTHCHECK --interval=30s --timeout=3s --start-period=20s --retries=3 \
  CMD wget -q --spider http://127.0.0.1:3000/ || exit 1
CMD ["node", "server.js"]