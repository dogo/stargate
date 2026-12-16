from users import User


def import_users(path):
    with open(path, encoding="utf-8") as handle:
        lines = handle.read().splitlines()
    return [User(*line.split(",")) for line in lines[1:] if line]
