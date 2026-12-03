# Run: .venv/bin/python tests/test_chunker.py
import sys; sys.path.insert(0, ".")
from pipeline.chunker import chunk

assert chunk(list(range(6)), 4) == [[0, 1, 2, 3], [4, 5]]
assert chunk(list(range(10)), 4) == [[0, 1, 2, 3], [4, 5, 6, 7], [8, 9]]
assert chunk(list(range(4)), 4) == [[0, 1, 2, 3]]
assert chunk([], 4) == []
print("ok")
