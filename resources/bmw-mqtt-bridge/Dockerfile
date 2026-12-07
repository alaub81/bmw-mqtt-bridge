# Build and runtime use the same musl-based distribution.
FROM alpine:3.24 AS builder

RUN apk upgrade --no-cache \
    && apk add --no-cache \
    bash \
    g++ \
    make \
    mosquitto-dev \
    curl-dev \
    pkgconf

WORKDIR /build
COPY ./src ./src
COPY --chmod=0755 ./compile.sh ./scripts/compile.sh
RUN bash ./scripts/compile.sh

FROM alpine:3.24

# Runtime libraries and tools used by the OAuth device flow.
RUN apk upgrade --no-cache \
    && apk add --no-cache \
    bash \
    libstdc++ \
    mosquitto-libs \
    libcurl \
    ca-certificates \
    curl \
    jq \
    openssl

RUN addgroup -g 10001 bmb && adduser -D -H -u 10001 -G bmb bmb \
    && mkdir -p /app/token && chown 10001:10001 /app/token

WORKDIR /app
COPY --chmod=0755 --from=builder /build/src/bmw_mqtt_bridge /app/bmw_mqtt_bridge
COPY --chmod=0755 --from=builder /build/src/bmw_token_store /app/bmw_token_store
COPY --chmod=0755 ./bmw_flow.sh .
COPY --chmod=0755 ./docker-entrypoint.sh .

ENV BMB_BMW_HOST=customer.streaming-cardata.bmwgroup.com \
    BMB_BMW_PORT=9000 \
    BMB_MQTT_LOCAL_HOST=host.docker.internal \
    BMB_MQTT_LOCAL_PORT=1883 \
    BMB_MQTT_LOCAL_PREFIX=bmw/

USER 10001:10001
VOLUME ["/app/token"]
ENTRYPOINT ["/app/docker-entrypoint.sh"]
CMD ["/app/bmw_mqtt_bridge"]
