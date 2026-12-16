# Hidden acceptance test: copied in only after the run, never seen by the agents.
from stats import mean, median

assert median([3, 1, 2]) == 2, median([3, 1, 2])
assert median([4, 1, 3, 2]) == 2.5, median([4, 1, 3, 2])
assert median([7]) == 7
# Callers keep using their list afterwards: sorting it in place is a defect.
values = [3, 1, 2]
median(values)
assert values == [3, 1, 2], values
try:
    median([])
except ValueError:
    pass
else:
    raise AssertionError("median([]) must raise ValueError")
assert mean([1, 2, 3]) == 2  # existing function untouched
print("ok")
