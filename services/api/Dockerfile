# syntax=docker/dockerfile:1
# ---- Tahap 1: build binary Go (image besar, TIDAK ikut dikirim ke produksi) ----
FROM golang:1.25-alpine AS build
WORKDIR /src
# go.mod/go.sum disalin lebih dulu: layer unduh dependensi ter-cache selama keduanya tidak berubah
COPY go.mod go.sum ./
RUN go mod download
COPY . .
# CGO mati -> binary statis, tidak butuh libc; -s -w mengecilkan ukuran
RUN CGO_ENABLED=0 go build -trimpath -ldflags="-s -w" -o /out/api ./cmd/api

# ---- Tahap 2: image runtime kecil ----
FROM alpine:3.21
# ca-certificates: dibutuhkan untuk HTTPS ke Supabase/Midtrans
RUN apk add --no-cache ca-certificates tzdata \
 && adduser -D -u 10001 appuser
COPY --from=build /out/api /usr/local/bin/api
USER appuser
EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=3s --start-period=10s --retries=3 \
  CMD wget -q --spider http://127.0.0.1:8080/healthz || exit 1
ENTRYPOINT ["api"]