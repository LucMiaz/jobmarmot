"""Entry point of the packaged bridge, started by Firefox."""

import sys

from jobmarmot.native_host import main

if __name__ == "__main__":
    sys.exit(main())
