"""Deterministic functional exercises. Reference functions never see model output."""

from itertools import accumulate, groupby, pairwise
from math import factorial, isqrt

tasks = []


def add(category, domain, inputs, exercises):
    for instruction, reference in exercises:
        tasks.append(
            {
                "group": category,
                "question": f"Given x, {domain}, return {instruction}.",
                "inputs": inputs,
                "expected": [reference(x) for x in inputs],
            }
        )


add(
    "Integers",
    "a nonnegative integer",
    [0, 1, 2, 3, 4, 5, 7, 9, 10, 12, 16, 19, 21, 25, 30],
    [
        ("the sum of integers from 1 through x", lambda x: x * (x + 1) // 2),
        (
            "the sum of the squares from 1 through x",
            lambda x: x * (x + 1) * (2 * x + 1) // 6,
        ),
        ("the factorial of x", factorial),
        ("the number of set bits in x", int.bit_count),
        (
            "the binary representation as a string without a prefix",
            lambda x: bin(x)[2:],
        ),
        ("whether x is a positive power of two", lambda x: x > 0 and x & (x - 1) == 0),
        (
            "whether x is prime",
            lambda x: x > 1 and all(x % d for d in range(2, isqrt(x) + 1)),
        ),
        (
            "a list of all primes up to x inclusive in ascending order",
            lambda x: [
                i for i in range(2, x + 1) if all(i % d for d in range(2, isqrt(i) + 1))
            ],
        ),
        ("the floor of the square root as an integer", isqrt),
        ("whether x is a perfect square", lambda x: isqrt(x) ** 2 == x),
        ("the sum of its decimal digits", lambda x: sum(map(int, str(x)))),
        ("its decimal digits reversed as an integer", lambda x: int(str(x)[::-1])),
        (
            "whether its decimal representation is a palindrome",
            lambda x: str(x) == str(x)[::-1],
        ),
        ("the number of decimal digits", lambda x: len(str(x))),
        (
            "the number of multiples of 3 or 5 from 1 to x inclusive",
            lambda x: x // 3 + x // 5 - x // 15,
        ),
        (
            "a list of the squares of all even numbers in [0,x]",
            lambda x: [i * i for i in range(0, x + 1, 2)],
        ),
        (
            "the smallest multiple of 7 greater than or equal to x",
            lambda x: (x + 6) // 7 * 7,
        ),
        (
            "the number of positive divisors of x, or 0 for zero",
            lambda x: sum(x % i == 0 for i in range(1, x + 1)),
        ),
        (
            "a list of all positive proper divisors in increasing order, empty for zero",
            lambda x: [i for i in range(1, x) if x % i == 0],
        ),
        (
            "the number of trailing zeros in the decimal representation of x factorial",
            lambda x: x // 5 + x // 25,
        ),
    ],
)

numbers = [
    [],
    [0],
    [1],
    [-3],
    [2, 2],
    [4, -1, 2, 4, 0, -1],
    [5, 4, 3, 2, 1],
    [-7, -1, -3],
    [1, 2, 3, 4],
    [0, 0, 1, 0],
    [3, 1, 3, 2, 3],
    [8, -8, 8, 7, 7, -4, 9],
    [9, 9, 9],
]
add(
    "Lists",
    "a possibly empty integer list",
    numbers,
    [
        ("the sum of its even elements", lambda x: sum(i for i in x if i % 2 == 0)),
        ("the sum of absolute values", lambda x: sum(map(abs, x))),
        (
            "a list of its positive elements in input order",
            lambda x: [i for i in x if i > 0],
        ),
        ("a list of squares in input order", lambda x: [i * i for i in x]),
        (
            "a list with duplicates removed, preserving first occurrences",
            lambda x: list(dict.fromkeys(x)),
        ),
        ("a sorted list of distinct elements", lambda x: sorted(set(x))),
        (
            "a list of elements that occur exactly once, in input order",
            lambda x: [i for i in x if x.count(i) == 1],
        ),
        ("the number of distinct elements", lambda x: len(set(x))),
        (
            "the maximum minus the minimum, or 0 for an empty list",
            lambda x: max(x) - min(x) if x else 0,
        ),
        (
            "the second largest distinct element or None if absent",
            lambda x: sorted(set(x))[-2] if len(set(x)) > 1 else None,
        ),
        (
            "the first repeated value encountered scanning left to right or None",
            lambda x: next((v for i, v in enumerate(x) if v in x[:i]), None),
        ),
        (
            "the first index of the maximum value or -1 if empty",
            lambda x: x.index(max(x)) if x else -1,
        ),
        ("whether all elements are unique", lambda x: len(x) == len(set(x))),
        ("whether x is nondecreasing", lambda x: sorted(x) == x),
        ("whether x is strictly increasing", lambda x: sorted(set(x)) == x),
        (
            "whether there are two different indices whose values sum to zero",
            lambda x: any(-v in x[i + 1 :] for i, v in enumerate(x)),
        ),
        (
            "the number of adjacent equal pairs",
            lambda x: sum(a == b for a, b in pairwise(x)),
        ),
        ("the number of negative values", lambda x: sum(v < 0 for v in x)),
        ("the sum at zero-based even indices", lambda x: sum(x[::2])),
        (
            "the lower median or None if empty",
            lambda x: sorted(x)[(len(x) - 1) // 2] if x else None,
        ),
        ("a list of inclusive prefix sums", lambda x: list(accumulate(x))),
        (
            "a list of suffix sums in original index order",
            lambda x: [sum(x[i:]) for i in range(len(x))],
        ),
        (
            "a list of successive differences (next minus current)",
            lambda x: [b - a for a, b in pairwise(x)],
        ),
        (
            "a list of sums of consecutive windows of three elements",
            lambda x: [sum(x[i : i + 3]) for i in range(len(x) - 2)],
        ),
        ("a copy rotated one position left", lambda x: x[1:] + x[:1]),
        (
            "a copy rotated two positions right, wrapping even for short lists",
            lambda x: (x[-2:] + x[:-2]) if len(x) > 1 else x,
        ),
        (
            "a list with all zeros moved to the end and other values kept in order",
            lambda x: sorted(x, key=lambda v: v == 0),
        ),
        (
            "a list sorted by absolute value, preserving input order for ties",
            lambda x: sorted(x, key=abs),
        ),
        (
            "a list with consecutive equal runs collapsed to one element each",
            lambda x: [v for v, _ in groupby(x)],
        ),
        (
            "a list of chunks of size two, retaining any shorter final chunk",
            lambda x: [x[i : i + 2] for i in range(0, len(x), 2)],
        ),
    ],
)

texts = [
    "",
    "a",
    "Aa",
    "abba",
    "Race car",
    "  a b  cc ",
    "Hi, Bob!",
    "101 22",
    "aAaaBBa",
    "Python_3.12",
    "x-y-z",
    "BANANA",
    "a\tb\nc",
    "!!!",
    "bookkeeper",
]
add(
    "Strings",
    "a possibly empty ASCII string",
    texts,
    [
        ("its reverse", lambda x: x[::-1]),
        ("a lowercase copy", str.lower),
        ("a copy with uppercase and lowercase swapped", str.swapcase),
        ("a copy with all whitespace removed", lambda x: "".join(x.split())),
        (
            "the words joined by single spaces with no surrounding whitespace",
            lambda x: " ".join(x.split()),
        ),
        (
            "the whitespace-separated words in reverse order joined by single spaces",
            lambda x: " ".join(x.split()[::-1]),
        ),
        (
            "a string with each word reversed, keeping all whitespace unchanged",
            lambda x: "".join(
                "".join(g)[::-1] if not k else "".join(g)
                for k, g in groupby(x, str.isspace)
            ),
        ),
        ("the number of whitespace-separated words", lambda x: len(x.split())),
        (
            "the first longest whitespace-separated word or an empty string",
            lambda x: max(x.split(), key=len, default=""),
        ),
        (
            "a string of the first characters of whitespace-separated words in order",
            lambda x: "".join(w[0] for w in x.split()),
        ),
        (
            "the number of vowels (aeiou, case insensitive)",
            lambda x: sum(c in "aeiou" for c in x.lower()),
        ),
        (
            "a copy with vowels removed (aeiou, case insensitive)",
            lambda x: "".join(c for c in x if c.lower() not in "aeiou"),
        ),
        ("the number of uppercase letters", lambda x: sum(map(str.isupper, x))),
        (
            "only its letters as a string in input order",
            lambda x: "".join(filter(str.isalpha, x)),
        ),
        (
            "only its digits as a string in input order",
            lambda x: "".join(filter(str.isdigit, x)),
        ),
        (
            "the sum of its individual digits",
            lambda x: sum(int(c) for c in x if c.isdigit()),
        ),
        (
            "a copy with every digit replaced by #",
            lambda x: "".join("#" if c.isdigit() else c for c in x),
        ),
        ("whether it is a case-sensitive palindrome", lambda x: x == x[::-1]),
        (
            "whether it is a palindrome ignoring case and non-alphanumeric characters",
            lambda x: (s := "".join(filter(str.isalnum, x.lower()))) == s[::-1],
        ),
        (
            "the number of distinct characters ignoring case, including whitespace",
            lambda x: len(set(x.lower())),
        ),
        (
            "a string of unique characters preserving first occurrences, case sensitive",
            lambda x: "".join(dict.fromkeys(x)),
        ),
        (
            "the first character occurring exactly once or None, case sensitive",
            lambda x: next((c for c in x if x.count(c) == 1), None),
        ),
        (
            "a string with consecutive identical characters collapsed, case sensitive",
            lambda x: "".join(k for k, _ in groupby(x)),
        ),
        ("a list of character code points", lambda x: list(map(ord, x))),
        (
            "a list of adjacent two-character substrings including overlaps",
            lambda x: [x[i : i + 2] for i in range(len(x) - 1)],
        ),
        (
            "a string containing the characters at odd zero-based indices",
            lambda x: x[1::2],
        ),
        ("a string sorted by character code", lambda x: "".join(sorted(x))),
        ("a copy rotated right by one character", lambda x: x[-1:] + x[:-1]),
        (
            "the length of the longest run of identical characters, or zero",
            lambda x: max((len(list(g)) for _, g in groupby(x)), default=0),
        ),
        (
            "a list of [character, count] pairs for consecutive runs in order",
            lambda x: [[c, len(list(g))] for c, g in groupby(x)],
        ),
    ],
)

matrices = [
    [[0]],
    [[-1, 2, 0]],
    [[1], [2], [-3]],
    [[1, 2], [3, 4]],
    [[2, -1, 2], [5, 0, -2]],
    [[1, 1], [0, 1], [3, 2]],
    [[-4, -3], [-1, -5]],
    [[2, 0, 1], [0, 3, 1], [4, 2, 5]],
]
add(
    "Matrices",
    "a nonempty rectangular integer matrix with at least one column",
    matrices,
    [
        ("the transpose as lists of lists", lambda x: list(map(list, zip(*x)))),
        ("a flat list in row-major order", lambda x: [v for row in x for v in row]),
        (
            "a flat list in column-major order",
            lambda x: [v for col in zip(*x) for v in col],
        ),
        ("a list of row sums", lambda x: list(map(sum, x))),
        ("a list of column sums", lambda x: list(map(sum, zip(*x)))),
        ("a list of row maxima", lambda x: list(map(max, x))),
        ("a list of column minima", lambda x: list(map(min, zip(*x)))),
        ("the sum of all elements", lambda x: sum(map(sum, x))),
        ("the number of zeros", lambda x: sum(row.count(0) for row in x)),
        (
            "the sum of the main diagonal up to the shorter dimension",
            lambda x: sum(x[i][i] for i in range(min(len(x), len(x[0])))),
        ),
        (
            "the matrix rotated clockwise by 90 degrees",
            lambda x: list(map(list, zip(*x[::-1]))),
        ),
        (
            "the matrix rotated counterclockwise by 90 degrees",
            lambda x: list(map(list, zip(*x)))[::-1],
        ),
        ("the matrix rotated by 180 degrees", lambda x: [row[::-1] for row in x[::-1]]),
        ("the matrix with each row sorted ascending", lambda x: list(map(sorted, x))),
        (
            "the rows sorted by ascending sum with ties in original order",
            lambda x: sorted(x, key=sum),
        ),
        (
            "the matrix with negative values replaced by zero",
            lambda x: [[max(v, 0) for v in row] for row in x],
        ),
        ("the maximum row sum", lambda x: max(map(sum, x))),
        (
            "the zero-based index of the first row with minimum sum",
            lambda x: min(range(len(x)), key=lambda i: sum(x[i])),
        ),
        ("a list of the first element in each row", lambda x: [row[0] for row in x]),
        (
            "a flat list in snake order, reading even-indexed rows left to right and odd ones right to left",
            lambda x: [
                v for i, row in enumerate(x) for v in (row if i % 2 == 0 else row[::-1])
            ],
        ),
    ],
)
