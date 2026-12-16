# Hidden acceptance test: copied in only after the run, never seen by the agents.
from duration import parse_duration

cases = {"2d 4h": 187200, "1d 2h 30m": 95400, "1d": 86400, "2d4h": 187200,
         "1h30m": 5400, "45s": 45}
for text, seconds in cases.items():
    assert parse_duration(text) == seconds, (text, parse_duration(text))

# The documented validation must survive: a findall-style rewrite silently accepts these.
for bad in ["", " ", "h", "1x", "1d 2x", "1h1h", "30m1h", "4h 2d", "1.5h", "-1h"]:
    try:
        parse_duration(bad)
    except ValueError:
        continue
    raise AssertionError(f"{bad!r} must raise ValueError")
print("ok")
