Check one saved GTIN, GSIN, or SSCC digit string with the GS1 check digit.

![Checks](https://github.com/bde-labs/gs1-check-digit/actions/workflows/checks.yml/badge.svg)
![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-blue)
![Zero dependencies](https://img.shields.io/badge/dependencies-zero-blue)
![MIT](https://img.shields.io/badge/license-MIT-blue)

## Quickstart

Run directly with uvx:

```sh
uvx --from git+https://github.com/bde-labs/gs1-check-digit gs1-check-digit samples/clean.txt
```

Or install with pipx:

```sh
pipx install git+https://github.com/bde-labs/gs1-check-digit
gs1-check-digit samples/clean.txt
```

From the project directory, use Python:

```sh
python3 -B -m gs1_check_digit samples/clean.txt
```

The clean sample prints:

```text
gs1 gtin-13 6291041500213
```

## What it checks

The tool checks one ASCII digit string and its GS1 check digit. Lengths 8, 12, 13, 14, 17, and 18 are reported as GTIN-8, GTIN-12, GTIN-13, GTIN-14, GSIN, and SSCC, respectively. The kind is only the length class.

## Scope and non-goals

The tool works offline. It does not look up a company prefix or a product, read a barcode image, or remove spaces or hyphens.

## Contributing

Issues, fixtures, and pull requests are welcome. Run `bash check` before submitting changes.
