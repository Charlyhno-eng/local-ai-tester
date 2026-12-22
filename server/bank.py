import random
from pathlib import Path

bank = {}
for line in Path("data/questions/quiz.txt").read_text().splitlines():
    if line.startswith("#") and "|" not in line:
        group = bank.setdefault(line[1:], [])
    else:
        group.append(line.split("|"))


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
