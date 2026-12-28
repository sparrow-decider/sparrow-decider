"""python -m sparrow_decider: the same as the sparrow-decider command."""
import sys

from .cli import command

sys.exit(command())
