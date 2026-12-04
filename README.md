# SmartThings Relay 📡

A small Docker app for a Raspberry Pi (or anything on your home network) that sits between your
SmartThings hub and the cloud.

Custom Edge drivers on the hub
([smartthings-edge-climate-drivers](https://github.com/christianjbrown/smartthings-edge-climate-drivers)) post every temperature and humidity reading here the moment it arrives.
The relay hangs on to the newest of each, and every five minutes, if anything is new, sends the lot to a
cloud function in one go (like
[this one](https://github.com/christianjbrown/cloud-run-function-smartthings-readings-php)). Nothing new? Nothing sent. Cloud down? It keeps the readings and tries again
next time. 🔁

Your SmartThings automations don't care either way: they run on the hub, so if the Pi takes a nap the
lights still come on.

## Setting it up 🛠️

1. Clone it onto the Pi and copy the settings file:

   ```bash
   cp .env.example .env
   ```

2. Fill in `.env`: where to send readings (`ENDPOINT_URL`), the secret it expects
   (`ENDPOINT_SECRET`), and which room each sensor lives in (`ROOMS`). Leave `ENDPOINT_URL` empty to
   watch what *would* be sent in the logs first.

3. Start it:

   ```bash
   docker compose up -d --build
   ```

4. Give the Pi a fixed address on your router, so the drivers always find it. 📌

Peek at what's arriving:

```bash
docker compose logs -f
```

## What the drivers send 📨

`POST /readings` with a little JSON object, one reading at a time:

```json
{ "deviceId": "00000000-0000-0000-0000-000000000000", "label": "Sample sensor", "measurement": "temperature", "value": 21.5 }
```

`measurement` is `temperature` or `humidity`. The relay stamps the time it arrived, adds the room from
`ROOMS`, and answers `204`. `ALLOWED_CLIENTS` can lock it down to just the hub's address.

## Updating 🚀

After a change lands on `main`, run this on the Pi (it assumes the repo is cloned to your home folder):

```bash
~/smartthings-relay/tools/deploy.sh
```

## Checks 🧪

```bash
tools/check.sh
```

Formatting, linting, strict mypy, and pytest with a 100% coverage floor, plus a test build of the image.
The pre-push hook and CI run exactly the same script.

## License

MIT. Have fun. 🎉
