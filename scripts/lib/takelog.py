"""The video take's log: every line the live loop prints, stamped with the seconds since the take started.

The demo film replays these lines at the second they were printed (1x, no cuts), so the clock on screen is the
recording's own clock. Pure apart from the injected clock; no I/O.
"""

import time
from datetime import datetime, timezone


class TakeLog:
    def __init__(self, clock=time.time, echo=lambda s: print(s, flush=True)):
        self.clock, self.echo = clock, echo
        self.start = clock()
        self.lines = []

    def __call__(self, text):
        t = round(self.clock() - self.start, 3)
        self.lines.append({"t": t, "text": text.strip()})
        self.echo(f"[{t:6.2f}s] {text.strip()}")

    def record(self, command, loop_rec):
        """The take file: when it started (UTC), the command shown, every stamped line and the loop record."""
        started = datetime.fromtimestamp(self.start, tz=timezone.utc).isoformat(timespec="milliseconds")
        return {"started_utc": started.replace("+00:00", "Z"), "command": command,
                "lines": self.lines, "loop": loop_rec}
