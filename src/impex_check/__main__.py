"""Allow ``python -m impex_check``."""

from .cli import main

if __name__ == "__main__":
    raise SystemExit(main())
