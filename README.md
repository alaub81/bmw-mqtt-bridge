# BMW CarData MQTT Bridge for Docker and openHAB

Forward BMW CarData vehicle telemetry to your own MQTT broker. Use the data in
openHAB through Homie 4 discovery or consume JSON topics with other MQTT clients.

## Features

- BMW OAuth device login, persistent tokens and automatic token refresh.
- RAW JSON, optional per-field topics and optional Homie 4 discovery.
- Reconnect supervision, retained connection status and configurable MQTT TLS.
- Two optional openHAB widgets that display vehicle data.
- An unprivileged container with health monitoring and bounded logs.

## Requirements and compatibility

You need Docker with the Compose plugin, a reachable MQTT broker, and a BMW
account with CarData streaming access for your vehicle. The Linux images support
amd64 and arm64, including 64-bit Raspberry Pi installations. Available fields
and update frequency depend on BMW and the selected vehicle data. Cached values
can be older than the last message. The bridge and widgets are read-only for
vehicle data.

For optional Homie discovery, openHAB needs a version of the MQTT binding with
Homie 4 support.

## Quick start

For a new installation, obtain your [BMW IDs](docs/configuration.md#get-your-bmw-ids)
and download the deployment files into a dedicated directory:

```bash
mkdir bmw-mqtt-bridge
cd bmw-mqtt-bridge
curl -fsSLo compose.yml https://raw.githubusercontent.com/alaub81/bmw-mqtt-bridge/main/compose.yml
curl -fsSLo .env.example https://raw.githubusercontent.com/alaub81/bmw-mqtt-bridge/main/.env.example
cp .env.example .env
chmod 600 .env
```

Set these values in `.env`, replacing the placeholders and using an address
reachable from the container:

```dotenv
BMB_BMW_CLIENT_ID=your-client-id
BMB_BMW_GCID=your-account-id
BMB_MQTT_LOCAL_HOST=192.168.1.10
```

This example assumes an MQTT broker on a trusted network at port 1883 without
authentication or TLS. If your broker requires credentials, set
`BMB_MQTT_LOCAL_USER` and `BMB_MQTT_LOCAL_PASSWORD`. Use the
[TLS configuration](docs/configuration.md#tls-connection-to-your-own-mqtt-broker)
for an encrypted connection with certificate verification. For a broker with a
publicly trusted certificate, use its certificate hostname as
`BMB_MQTT_LOCAL_HOST` and set:

```dotenv
BMB_MQTT_LOCAL_PORT=8883
BMB_MQTT_LOCAL_TLS=true
BMB_MQTT_LOCAL_TLS_VERIFY=true
```

Pull the image, then start the device-login helper. Open the URL it prints and
approve the code at BMW. Start the bridge after the helper saves the tokens:

```bash
docker compose pull
docker compose run --rm -it bmw-mqtt-bridge ./bmw_flow.sh
docker compose up -d
docker compose ps
docker compose logs -f bmw-mqtt-bridge
```

Look for a running service, a healthy status after the first healthcheck, and
successful connections to BMW and your local broker. The bridge publishes
connection status to `bmw/status` when RAW or split output is enabled. Incoming
telemetry depends on BMW sending a vehicle message. Press Ctrl+C to leave the
log view.

For an existing installation, follow the
[Compose migration and update guide](docs/operations.md#migrate-existing-compose-files).
Keep the same project name, `.env` and `data_bmb_token` volume. Valid tokens are
reused on startup.

## Build and run locally

Clone the repository for a local build:

```bash
git clone https://github.com/alaub81/bmw-mqtt-bridge.git
cd bmw-mqtt-bridge
cp .env.example .env
chmod 600 .env
```

Enter the same settings as in the quick start. For a fresh local project,
build and authenticate before starting the bridge:

```bash
docker compose -f compose.dev.yml build
docker compose -f compose.dev.yml run --rm -it bmw-mqtt-bridge ./bmw_flow.sh
docker compose -f compose.dev.yml up -d
docker compose -f compose.dev.yml ps
docker compose -f compose.dev.yml logs --tail=100 bmw-mqtt-bridge
```

The development file builds `bmw-mqtt-bridge:dev` from
`resources/bmw-mqtt-bridge/` and shares the deployment settings. Check the
service health and broker connections as in the quick start. When switching
an existing project in the same directory to the local build, reuse its `.env`
and volume. Skip the login step if its tokens are valid. Run only one bridge
per BMW login and token volume. [Development guide](docs/development.md#local-development)

## MQTT output and openHAB

RAW JSON is enabled by default. Set `BMB_MQTT_SPLIT_TOPICS=1` to make per-field
topics available. The supplied `.env.example` enables this option. Verify the
result at `bmw/vehicles/<VIN>/<property>` after BMW sends telemetry. The
[MQTT topic reference](docs/configuration.md#mqtt-topics) covers RAW paths,
retained messages, connection status and prefix changes.

For discovery, set `BMB_MQTT_HOMIE=1` in `.env` and run
`docker compose up -d --force-recreate`. Connect openHAB to the same broker
and wait for the vehicle to appear in the Inbox after a valid message. Link
the discovered channels to Items. Select those Items in the optional
vehicle card or list widget. Discovery requires no `.things` or JSONPath files.
[Widget installation and MainUI imports](openHAB/README.md)

## Configuration and operation

Use `.env` to choose the broker, output modes and image tag. The token volume
stores BMW credentials and, when enabled, the Homie cache. Back up the volume
and configuration before updates. To apply changed environment settings,
recreate the container. The deployment file uses a read-only filesystem, a
writable token volume and a RAM-backed temporary directory.

- [Installation, settings, MQTT topics and TLS](docs/configuration.md)
- [Compose migration, updates, backup and restore](docs/operations.md)
- [Local development and test procedures](docs/development.md)

## Development and checks

From the repository root, run the [shared local and CI checks](docs/development.md#lint-checks):

```bash
./tests/linter-check.sh
./tests/test-check.sh
```

## Help and security

Start with the [diagnostic guide](docs/operations.md#diagnose-without-vehicle-commands).
For a bug report, include the image version, architecture, output mode and
redacted logs. Remove BMW and broker credentials, account IDs, VINs and
locations. Use [SECURITY.md](SECURITY.md) to report a vulnerability privately.

## Support this project

If you want to support maintenance, you can [buy alaub81 a coffee](https://buymeacoffee.com/alaub81).

## License and credits

[MIT](LICENSE). This independent community bridge is based on
[dj0abr/bmw-mqtt-bridge](https://github.com/dj0abr/bmw-mqtt-bridge) and maintained
by alaub81. It is not affiliated with BMW.
