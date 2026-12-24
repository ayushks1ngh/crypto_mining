# Crypto Mining Assistant

A small web dashboard for running a CPU miner on a Raspberry Pi. Start and stop
`cpuminer`, and watch hash rate, accepted shares, CPU load, memory and temperature.

> CPU mining on a Raspberry Pi earns far less than the electricity it uses. Treat
> this as a learning project.

## Run it

You need Python 3.10+ and a miner: either
[cpuminer-multi](https://github.com/tpruvot/cpuminer-multi) (`cpuminer`) or
[cpuminer](https://github.com/pooler/cpuminer) (`minerd`), on your `PATH`.

```bash
git clone https://github.com/ayushks1ngh/crypto_mining.git
cd crypto_mining
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python src/app.py
```

Open https://localhost:5000. The certificate is self-signed, so your browser will
warn you. Log in as `admin` with the password printed on first run, then change it
under **Password**.

## Settings

All optional. Copy `.env.example` to `.env`, or use environment variables.

| Name | Purpose |
|---|---|
| `SECRET_KEY` | Signs login sessions. If unset, a random key is used and logins end on restart. |
| `ADMIN_PASSWORD` | Password for the `admin` user, used only when the user file is first created. |
| `DEFAULT_WALLET`, `DEFAULT_MINING_POOL`, `DEFAULT_THREADS` | Values pre-filled on the dashboard. |
| `TEMPERATURE_WARNING` | Temperature (°C) at which the reading turns red. |
| `MINER_PATH` | Path to the miner, if it is not on your `PATH`. |
| `HOST`, `PORT` | Where the dashboard listens. Default `0.0.0.0:5000`. |

## How it works

```
Browser -> Flask routes (login required) -> MiningManager -> cpuminer process
                                         -> SystemMonitor -> psutil
```

- `src/app.py` builds the app and creates one shared miner and monitor.
- `src/mining/miner.py` checks the settings, runs the miner and reads its output on a
  background thread. If the miner exits by itself, the dashboard shows why.
- `src/web/auth.py` keeps password hashes in `config/users.json`, which Git ignores.

It is built for one Pi on a home network: there is no login rate limit, so don't
expose it to the internet. Run it as a single process, because the miner's state
lives in memory.

## Tests

```bash
pip install -r requirements-dev.txt
pytest
```

The tests use a fake miner, so nothing is mined.
