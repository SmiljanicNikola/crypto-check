# crypto-check

[![Tests](https://github.com/SmiljanicNikola/crypto-check/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/SmiljanicNikola/crypto-check/actions/workflows/tests.yml)

A small local dashboard that shows how much 10 cryptocurrencies, 10 major currencies and
3 US stock indexes (S&P 500, Dow Jones and Russell 2000) moved, and in which direction.

![The dashboard, with crypto, currencies and stock indexes](docs/dashboard.png)

- Change on the latest day, over 7 days and over 30 days
- Marks moves that are unusually big for that coin or currency
- A day-by-day chart for each one, with its best and worst day
- Runs on your own computer, with no account, API key or third-party packages

Prices come from [Coinbase](https://www.coinbase.com), the European Central Bank (through
[Frankfurter](https://frankfurter.dev)) and [Cboe](https://www.cboe.com). Stock indexes show
the last finished trading day, not live prices.

## Setup

You need Python 3.12 or newer. These commands are for macOS and Linux.

```sh
git clone https://github.com/SmiljanicNikola/crypto-check.git
cd crypto-check
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

## Run it

```sh
source .venv/bin/activate
python -m playground.markets
```

The page opens at http://127.0.0.1:8000. Press Ctrl+C in the terminal to stop.
In VS Code, you can choose "Markets dashboard" in Run and Debug instead.

If you see `No module named 'playground'`, run `export PYTHONPATH=src` in the project folder first.

## Change what it follows

Edit `COINS`, `CURRENCIES` or `BASE_CURRENCY` in `src/playground/markets/sources.py`.
The stock indexes are limited to the ones Cboe publishes openly.

## Security

- Contacts only the three price services, over verified HTTPS, and refuses redirects
- Treats replies as plain data and rejects anything that isn't a positive number
- Serves the page only to your own computer, with a strict Content Security Policy

## Development

| Command | What it does |
| --- | --- |
| `pytest` | Run the tests |
| `ruff check --fix` | Find and fix common problems |
| `ruff format` | Format the code |

GitHub runs these checks on every pull request.

## Also in here

`python -m playground.tidy` sorts the loose files in your Downloads folder into subfolders.
It only shows a preview unless you add `--apply`, and `--undo` puts the last batch back.
