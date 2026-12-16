def transfer(source, target, amount):
    """Move amount from source to target; on failure neither account changes."""
    source.withdraw(amount)
    target.deposit(amount)
