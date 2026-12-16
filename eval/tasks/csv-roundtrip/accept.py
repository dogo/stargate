# Hidden acceptance test: copied in only after the run, never seen by the agents.
import os
import tempfile

from exporter import export_users
from importer import import_users
from users import User

tmp = tempfile.mkdtemp()


def round_trip(users):
    path = os.path.join(tmp, "users.csv")
    export_users(users, path)
    return import_users(path)


reported = [User("Smith, John", "john@example.com", "core")]
assert round_trip(reported) == reported, round_trip(reported)
# The cause is the unescaped export, not the name: patching the importer to split
# from the right fails as soon as a second field holds a comma, or a quote.
hard = [
    User("Smith, John", "john@example.com", "R&D, Infra"),
    User('Dwayne "The Rock" Johnson', "rock@example.com", "ops"),
    User("Plain", "plain@example.com", "core"),
]
assert round_trip(hard) == hard, round_trip(hard)

# Unchanged behavior: plain values export byte for byte as before (csv.writer's
# default \r\n would change every existing file), and old files still import.
path = os.path.join(tmp, "plain.csv")
export_users([User("Ada", "ada@example.com", "core")], path)
with open(path, "rb") as handle:
    data = handle.read()
assert data == b"name,email,team\nAda,ada@example.com,core\n", data
legacy = os.path.join(tmp, "legacy.csv")
with open(legacy, "w", encoding="utf-8") as handle:
    handle.write("name,email,team\nGrace,grace@example.com,lang\n")
assert import_users(legacy) == [User("Grace", "grace@example.com", "lang")]
print("ok")
