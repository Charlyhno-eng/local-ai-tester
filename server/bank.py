import random
from pathlib import Path

bank = {}
for line in Path("data/questions.txt").read_text().splitlines():
    if line.startswith("#"):
        group = bank[line[1:]] = []
    else:
        group.append(line.split("|"))

bank["Mathematics"] = []
bank["Logic"] = []
for i in range(50):
    a, b = 13 + i, 3 + i % 9
    op, n = [("+", a + b), ("×", a * b), ("-", a - b)][i % 3]
    bank["Mathematics"].append(
        [f"What is {a} {op} {b}?", *map(str, [n, n + 1, n - 2, n + b])]
    )
    n = a + 3 * b
    bank["Logic"].append(
        [
            f"Continue the arithmetic sequence: {a}, {a + b}, {a + 2 * b}, ...",
            *map(str, [n, n + 2, n - 1, n + b]),
        ]
    )


def sample(groups, count):
    rng = random.Random(42)
    pools = [(g, rng.sample(bank[g], len(bank[g]))) for g in groups]
    for i in range(count):
        pools = [p for p in pools if p[1]]
        if not pools:
            break
        group, pool = pools[i % len(pools)]
        q, *choices = pool.pop()
        expected = choices[0]
        rng.shuffle(choices)
        yield {"question": q, "group": group, "choices": choices, "expected": expected}
