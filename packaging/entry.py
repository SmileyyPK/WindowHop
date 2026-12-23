"""Start of the packaged app (PyInstaller)."""
import os
import sys

if os.environ.get("SMOKE_TEST"):  # build.py checks the packaged app this way
    from windowhop.selftest import selftest

    sys.exit(selftest())

from windowhop.app import main

sys.exit(main())
