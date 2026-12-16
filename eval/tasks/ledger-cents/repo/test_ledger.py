import unittest

from account import Account
from report import report


class LedgerTest(unittest.TestCase):
    def test_deposit_shows_in_report(self):
        account = Account("alice")
        account.deposit(5.0)
        self.assertEqual(report([account]), "alice: 5.00")


if __name__ == "__main__":
    unittest.main()
