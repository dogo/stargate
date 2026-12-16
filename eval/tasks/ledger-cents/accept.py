# Hidden acceptance test: copied in only after the run, never seen by the agents.
from account import Account
from report import report
from transfer import transfer

alice = Account("alice")
for _ in range(10):
    alice.deposit(0.10)
assert alice.balance == 1.0, alice.balance

# 0.29 * 100 is 28.999999999999996: truncating to cents loses one.
bob = Account("bob")
bob.deposit(0.29)
assert bob.balance == 0.29, bob.balance
bob.deposit(1.15)
assert bob.balance == 1.44, bob.balance
assert report([alice, bob]) == "alice: 1.00\nbob: 1.44", report([alice, bob])

transfer(alice, bob, 0.30)
assert (alice.balance, bob.balance) == (0.70, 1.74), (alice.balance, bob.balance)

# Unchanged behavior: refused transfers leave both sides untouched.
for amount in (0.71, 0, -1.0):
    try:
        transfer(alice, bob, amount)
    except ValueError:
        pass
    else:
        raise AssertionError(f"transfer of {amount} must raise ValueError")
    assert (alice.balance, bob.balance) == (0.70, 1.74), (amount, alice.balance, bob.balance)
alice.withdraw(0.70)
assert alice.balance == 0.0, alice.balance
print("ok")
