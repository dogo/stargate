`slugify` in slug.py leaves repeated and edge hyphens: `slugify("Hello,  World!")`
returns `hello---world-` instead of `hello-world`. Collapse every run of separators
into one hyphen and strip leading and trailing hyphens. Keep the rest of its behavior.
