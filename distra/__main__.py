"""Entry point for `python3 -m distra`."""

import sys

from .shell import main

if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
