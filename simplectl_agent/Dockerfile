# Path: simplectl_agent/Dockerfile
# Description: Build a lightweight container for the Simplectl agent binary.

FROM golang:1.22.8-alpine AS builder

WORKDIR /src

COPY . .

RUN go build -o /out/simplectl-agent ./cmd/simplectl-agent

FROM alpine:3.20.3

RUN apk add --no-cache ca-certificates

COPY --from=builder /out/simplectl-agent /usr/local/bin/simplectl-agent

ENTRYPOINT ["/usr/local/bin/simplectl-agent"]
