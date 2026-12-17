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

## tado° thermostats too 🌡️

Got a tado° heating system SmartThings can't see (hello, first generation)? The relay can read it
straight from tado°'s cloud and send its thermostats' temperature and humidity along with everything
else.

1. Set `TADO_ENABLED=true` in `.env` and restart: `docker compose up -d`.
2. Sign in once:

   ```bash
   docker compose run --rm relay python -m smartthings_relay.tado.login
   ```

   It prints a link. Open it, sign in to tado° and approve. That's it. 🎉

Each thermostat shows up labelled `TADO_LABEL`, in the room named after its tado° room. The sign-in lives
on a Docker volume, so rebuilds don't lose it, and the relay renews it on every poll.

tado° caps API calls per day, and the cap depends on your account (tado° sends it back in the
`RateLimit-Policy` header). Each poll is one call for every room at once; renewing the sign-in doesn't
count. The relay asks every 30 minutes by default (`TADO_POLL_SECONDS`), which suits even the smallest
cap. If yours is bigger, go as low as 300: readings only leave the relay every five minutes anyway. If the
sign-in ever lapses, the logs say so and tell you to run the sign-in again.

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
