# Hidden acceptance test: copied in only after the run, never seen by the agents.
import contextlib
import io
import tempfile

from wordcount import main


def output(*argv):
    with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False) as handle:
        handle.write("The the THE cat\n")
    buffer = io.StringIO()
    with contextlib.redirect_stdout(buffer):
        main([*argv, handle.name])
    return buffer.getvalue().splitlines()


folded = output("--ignore-case")
assert folded == ["the 3", "cat 1"], folded
# The default must not change for existing users.
default = output()
assert default == ["THE 1", "The 1", "cat 1", "the 1"], default
print("ok")
