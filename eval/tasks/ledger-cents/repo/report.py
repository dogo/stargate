def report(accounts):
    return "\n".join(f"{account.name}: {account.balance:.2f}" for account in accounts)
