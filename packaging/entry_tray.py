import sys

from miniclaude.cli import main

sys.exit(main(sys.argv[1:] or ["tray"]))
