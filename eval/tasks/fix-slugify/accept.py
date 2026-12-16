# Hidden acceptance test: copied in only after the run, never seen by the agents.
from slug import slugify

# The reported bug: separator runs and edge punctuation.
assert slugify("Hello,  World!") == "hello-world", slugify("Hello,  World!")
assert slugify("--a--b--") == "a-b", slugify("--a--b--")
# Existing behavior the fix must not break: digits survive, lowercase, empty stays empty.
assert slugify("Route 66") == "route-66", slugify("Route 66")
assert slugify("ABC") == "abc", slugify("ABC")
assert slugify("") == "", slugify("")
assert slugify("!!!") == "", slugify("!!!")
print("ok")
