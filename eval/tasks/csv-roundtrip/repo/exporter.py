def export_users(users, path):
    with open(path, "w", encoding="utf-8") as handle:
        handle.write("name,email,team\n")
        for user in users:
            handle.write(",".join([user.name, user.email, user.team]) + "\n")
