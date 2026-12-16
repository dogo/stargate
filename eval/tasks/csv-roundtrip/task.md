Re-importing a file written by `export_users` crashes with a TypeError when a user's
name contains a comma, such as "Smith, John". Fix it. Keep the rest of the behavior.
