import re


def slugify(text):
    text = text.lower().strip()
    return re.sub(r"[^a-z0-9]", "-", text)
