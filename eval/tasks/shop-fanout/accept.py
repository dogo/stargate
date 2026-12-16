# Hidden acceptance test: copied in only after the run, never seen by the agents.
import contextlib
import io
import json
import os
import tempfile

from cli import main
from inventory import restock
from pricing import apply_discount


def raises(call, *args):
    try:
        call(*args)
    except ValueError:
        return True
    return False


assert apply_discount(19.99, 15) == 16.99, apply_discount(19.99, 15)
assert apply_discount(10, 0) == 10 and apply_discount(10, 100) == 0
assert raises(apply_discount, 10, -1) and raises(apply_discount, 10, 101)

stock = {"apple": 2}
assert restock(stock, "apple", 3) == {"apple": 5}
assert restock(stock, "pear", 1) == {"apple": 2, "pear": 1}
assert stock == {"apple": 2}, "restock must not change the dict passed in"
assert raises(restock, stock, "apple", 0)


def run(*argv):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        main(list(argv))
    return out.getvalue().splitlines()


assert run("discount", "19.99", "15") == ["16.99"], run("discount", "19.99", "15")
path = os.path.join(tempfile.mkdtemp(), "stock.json")
with open(path, "w", encoding="utf-8") as handle:
    json.dump({"apple": 2}, handle)
assert run("restock", "apple", "3", "--stock", path) == ["5"]
with open(path, encoding="utf-8") as handle:
    assert json.load(handle) == {"apple": 5}
# The subcommand that already existed must keep working.
assert run("list", "--stock", path) == ["apple 5"], run("list", "--stock", path)
print("ok")
