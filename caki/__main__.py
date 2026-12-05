"""Entrypoint for `python -m caki`."""

from __future__ import annotations

import sys

from caki.app import run_app


def main() -> None:
    raise SystemExit(run_app(sys.argv[1:]))


if __name__ == "__main__":
    main()
