import random

from data.questions import load

bank = load("quiz.json")
for topic, rows in bank.items():
    for index, row in enumerate(rows, 1):
        choices = [row["expected"], *row["distractors"]]
        if len(choices) != 4 or len(set(choices)) != 4:
            raise ValueError(
                f"Expected four distinct choices in quiz.json {topic} #{index}"
            )


def sample(groups, count):
    rng = random.Random(42)
    pools = [(g, rng.sample(bank[g], len(bank[g]))) for g in groups]
    for i in range(count):
        pools = [p for p in pools if p[1]]
        if not pools:
            break
        group, pool = pools[i % len(pools)]
        row = pool.pop()
        expected = row["expected"]
        choices = [expected, *row["distractors"]]
        rng.shuffle(choices)
        yield {
            "question": row["question"],
            "group": group,
            "choices": choices,
            "expected": expected,
        }
