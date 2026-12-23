# The box, and the app on Viam

This joins the app to a box through Viam, which is how a NjordLINK+ is reached from anywhere. If you haven't got a box yet, it builds a pretend one on your own computer first.

## What's real and what isn't

| Part | Pretend box | Real NjordLINK+ |
|---|---|---|
| The boat's wires and the figures on them | **Made up**, by `wires.py` | Your boat |
| The gateway chip, on `/dev/ttyAMA0` | **Played**, by `wires.py` | An iKonvert |
| The computer | Debian 12 in Docker | A Raspberry Pi |
| Viam's program, `viam-server` | Real | Real |
| Viam's boat reader, `viamboat` | Real, fetched by Viam | Real, fetched by Viam |
| Your Viam account | Real | Real |
| The app | Real | The same files |

The settings are Digital Yacht's own shared ones from 2025, less the part that sends to the boat's network. A box sold today may have different ones, and nobody here has compared them.

## What you need

- A computer with [Docker](https://docs.docker.com/get-started/get-docker/). On a Mac or Windows that's Docker Desktop, which is free for your own use. It's happiest with 8 GB of memory.
- A [Viam](https://app.viam.com) account. You open it yourself. The box needs an organisation and a location to live in, so if Viam hasn't made you one of each, add them there.
- The whole package, because this uses `app/web`.

Nothing else gets installed on your computer.

## If you haven't got a box

Open a terminal in this folder.

1. Sign in. It prints an address: open it, check the code matches, and say yes.

   ```
   docker compose run --rm tools login
   ```

2. Make the box in your account. It's called `pretend-njordlink`.

   ```
   docker compose run --rm tools setup
   ```

3. Start the box and the app.

   ```
   docker compose up -d --build box app
   ```

4. Check it. The first start takes a minute, because Viam sends the box its reader.

   ```
   docker compose run --rm tools check
   ```

5. Open http://127.0.0.1:8012/ on the same computer. The boat is called Storm Petrel, and the chip at the top says PRETEND BOAT.

You can also see the box on Viam's own site, at the address step 2 prints.

## If you have a box

You need to be able to see it in your own Viam account. Whether the maker gives you that is a question for them, and nobody here has done it with a shop-bought box.

1. Sign in, as above.
2. Find it, and point the app at it. This makes one key for the app. It changes no setting on the box.

   ```
   docker compose run --rm tools machines
   docker compose run --rm tools use "the name it has there"
   docker compose up -d --build app
   ```

3. Run the check. It says UNCONFIRMED, because only you can say whether the figures are right. Compare the app with the boat's own displays while you're aboard.

To go from the pretend box to a real one, do just this part, then `docker compose stop box`. The app doesn't change.

## On your phone

The app above is for the computer it runs on. For your phone, Viam can host it:

```
docker compose run --rm tools publish --namespace yours
```

It stops and tells you what that means before it does anything. Viam hosts an app only if its files are public, so anyone could download the app itself. Only people in your own Viam organisation can open it, and your key is never in it. You set your namespace once, in your organisation's settings on Viam's site.

## Stopping, and taking it away

`docker compose stop` stops it all, and `docker compose start` brings it back.

To take it away, cancel the app's key first, then clear up:

```
docker compose run --rm tools forget
docker compose down --volumes
```

Then delete `pretend-njordlink` on Viam's site, if you made one.

## What to know

- The app only reads, and has nothing in it that switches. Its key could do more: Viam has no read-only kind, so this asks for the lesser of the two, for that one machine. Look after it.
- Your keys stay in Docker's own store and never touch this folder. The app's key is in your browser too while it's open, as it is when Viam hosts the app, so use a browser that's yours.
- The app remembers history only while its page is open.
- Batteries numbered other than 0 and 1 aren't shown yet.
- Tried on 23 December 2026 on Linux, with an Intel-type processor and with an Arm one like a newer Mac's. **Docker Desktop on a Mac or Windows hasn't been tried**, nor has the `publish` step, nor signing in as a new customer.
- If port 8012 is taken, set `APP_PORT` to another number before you start the app.

`viam-app/vendor/viam-sdk.js` is Viam's own browser library, version 0.81.1, unchanged. Its licence is beside it.
