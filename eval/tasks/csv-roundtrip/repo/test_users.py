import os
import tempfile
import unittest

from exporter import export_users
from importer import import_users
from users import User


class RoundTripTest(unittest.TestCase):
    def test_round_trip(self):
        users = [User("Ada", "ada@example.com", "core")]
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "users.csv")
            export_users(users, path)
            self.assertEqual(import_users(path), users)


if __name__ == "__main__":
    unittest.main()
