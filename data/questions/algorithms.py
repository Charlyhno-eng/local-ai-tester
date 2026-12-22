"""Cross-language exercises. All answers are small integers or predicates."""

import re
from collections import Counter
from itertools import combinations, groupby, pairwise, permutations, product
from math import comb, factorial, gcd, isqrt, lcm, prod
from statistics import median_low

shared = []


def batch(group, domain, cases, items):
    for text, fn in items:
        expected = [fn(x) for x in cases]
        assert all(isinstance(y, int) and -(2**31) <= y < 2**31 for y in expected), text
        shared.append(
            {
                "group": group,
                "question": f"Given x, {domain}, return {text}.",
                "inputs": cases,
                "expected": expected,
            }
        )


def fib(n):
    a, b = 0, 1
    for _ in range(n):
        a, b = b, a + b
    return a


def prime(n):
    return n >= 2 and all(n % d for d in range(2, isqrt(n) + 1))


def divisors(n):
    return [d for d in range(1, n + 1) if n % d == 0]


def digits(n):
    return list(map(int, str(n)))


def collatz(n):
    steps = 0
    while n > 1:
        n = n // 2 if n % 2 == 0 else 3 * n + 1
        steps += 1
    return steps


def coins(n):
    table = [1] + [0] * n
    for c in (1, 2, 5, 10):
        for i in range(c, n + 1):
            table[i] += table[i - c]
    return table[n]


def partitions(n):
    counts = [1] + [0] * n
    for part in range(1, n + 1):
        for k in range(part, n + 1):
            counts[k] += counts[k - part]
    return counts[n]


small = [
    0,
    1,
    2,
    3,
    4,
    5,
    6,
    7,
    8,
    9,
    10,
    11,
    12,
    15,
    16,
    18,
    19,
    20,
    23,
    24,
    25,
    27,
    28,
    30,
]
batch(
    "Discrete math",
    "an integer from 0 to 30",
    small,
    [
        ("Fibonacci number F(x), starting 0,1", fib),
        (
            "the number of unordered ways to make x cents using 1,2,5,10 cent coins",
            coins,
        ),
        ("the number of primes at most x", lambda n: sum(map(prime, range(n + 1)))),
        (
            "the smallest prime strictly greater than x",
            lambda n: next(i for i in range(n + 1, 60) if prime(i)),
        ),
        (
            "the sum of proper positive divisors, zero for x=0",
            lambda n: sum(divisors(n)[:-1]),
        ),
        (
            "whether x is a positive perfect number",
            lambda n: n > 0 and sum(divisors(n)) == 2 * n,
        ),
        (
            "the largest prime factor or zero for x below two",
            lambda n: max(filter(prime, divisors(n)), default=0),
        ),
        (
            "the count of positive integers at most x coprime to x",
            lambda n: sum(gcd(i, n) == 1 for i in range(1, n + 1)),
        ),
        (
            "the number of unordered pairs of nonnegative squares summing to x, allowing equal terms",
            lambda n: sum(i * i + j * j == n for i in range(6) for j in range(i, 6)),
        ),
        ("the number of Collatz steps to 1, using zero steps for x=0", collatz),
        (
            "the maximum binomial coefficient in row x of Pascal's triangle, starting at row zero",
            lambda n: comb(n, n // 2),
        ),
        (
            "the number of diagonals in an x-sided polygon, zero below three sides",
            lambda n: max(0, n * (n - 3) // 2),
        ),
        (
            "the last nonzero decimal digit of x factorial",
            lambda n: int(str(factorial(n)).rstrip("0")[-1]),
        ),
        ("the number of factors of two in x factorial", lambda n: n - n.bit_count()),
        (
            "whether x is triangular, including zero",
            lambda n: isqrt(8 * n + 1) ** 2 == 8 * n + 1,
        ),
        (
            "the smallest k such that 1+2+...+k is at least x, allowing k=0",
            lambda n: next(k for k in range(10) if k * (k + 1) // 2 >= n),
        ),
        (
            "the count of lattice points with integer coordinates in or on a disk of radius x centered at zero",
            lambda n: sum(
                a * a + b * b <= n * n for a, b in product(range(-n, n + 1), repeat=2)
            ),
        ),
        (
            "the number of distinct ways to climb x stairs using steps of 1,2 or 3, including the empty climb",
            lambda n: sum(
                comb(i + j + k, k) * comb(i + j, i)
                for i in range(n + 1)
                for j in range(n // 2 + 1)
                for k in range(n // 3 + 1)
                if i + 2 * j + 3 * k == n
            ),
        ),
        (
            "the number of ways to partition x into unordered positive integer parts, counting one empty partition for zero",
            partitions,
        ),
        (
            "the alternating sum 1-2+3-4 and so on through x, zero for x=0",
            lambda n: (n + 1) // 2 if n % 2 else -n // 2,
        ),
    ],
)
wide = [
    0,
    1,
    2,
    3,
    4,
    7,
    8,
    10,
    11,
    16,
    19,
    21,
    28,
    37,
    42,
    99,
    100,
    101,
    123,
    128,
    153,
    222,
    255,
    256,
    370,
    400,
    512,
    999,
    1023,
    1024,
    2024,
    4095,
    65535,
    65536,
    99999,
]
batch(
    "Representations",
    "an integer from 0 to 99999",
    wide,
    [
        ("the product of all decimal digits", lambda n: prod(digits(n))),
        (
            "the integer obtained by reversing decimal digits",
            lambda n: int(str(n)[::-1]),
        ),
        (
            "the digital root (repeat digit sums until one digit remains)",
            lambda n: (n - 1) % 9 + 1 if n else 0,
        ),
        ("the largest decimal digit", lambda n: max(digits(n))),
        ("whether no decimal digit repeats", lambda n: len(set(str(n))) == len(str(n))),
        (
            "the number of zeros inside the decimal representation, including the digit of zero",
            lambda n: str(n).count("0"),
        ),
        (
            "whether x equals the sum of its digits each raised to the total number of digits",
            lambda n: sum(d ** len(str(n)) for d in digits(n)) == n,
        ),
        (
            "the integer formed by moving the last decimal digit to the front",
            lambda n: int(str(n)[-1] + str(n)[:-1]),
        ),
        ("the first decimal digit minus the last", lambda n: digits(n)[0] - n % 10),
        (
            "whether the decimal digits are strictly increasing left to right",
            lambda n: all(a < b for a, b in zip(str(n), str(n)[1:])),
        ),
        (
            "the number of decimal digits that divide x, ignoring zero digits and counting repeats",
            lambda n: sum(n % d == 0 for d in digits(n) if d),
        ),
        (
            "the decimal number formed by sorting digits in descending order",
            lambda n: int("".join(sorted(str(n), reverse=True))),
        ),
        (
            "the number of bits needed to represent x with zero bits for zero",
            int.bit_length,
        ),
        ("the least significant set bit as a value, zero for zero", lambda n: n & -n),
        (
            "the smallest power of two greater than or equal to x, starting at 1",
            lambda n: 1 << max(0, n - 1).bit_length(),
        ),
        (
            "the result of clearing the lowest set bit, zero for zero",
            lambda n: n & (n - 1),
        ),
        (
            "the integer with the low eight bits reversed and all higher bits discarded",
            lambda n: int(f"{n & 255:08b}"[::-1], 2),
        ),
        (
            "the number of changes between consecutive binary digits without leading zeros",
            lambda n: sum(a != b for a, b in zip(bin(n)[2:], bin(n)[3:])),
        ),
        (
            "the length of the longest consecutive run of one bits",
            lambda n: max(map(len, bin(n)[2:].split("0"))),
        ),
        (
            "the parity bit of the number of set bits (1 for odd)",
            lambda n: n.bit_count() % 2,
        ),
        (
            "the sum of the digits in base three",
            lambda n: sum(n // 3**i % 3 for i in range(11)),
        ),
        (
            "the number of hexadecimal digits A through F in the hexadecimal representation",
            lambda n: sum(c.isalpha() for c in f"{n:x}"),
        ),
        (
            "the integer part of the cube root",
            lambda n: max(i for i in range(47) if i**3 <= n),
        ),
        (
            "the distance to the nearest perfect square",
            lambda n: min(n - isqrt(n) ** 2, (isqrt(n) + 1) ** 2 - n),
        ),
        ("the number of full weeks in x hours", lambda n: n // 168),
    ],
)
pairs = [
    [3, 4],
    [5, 12],
    [1, 1],
    [2, 3],
    [3, 2],
    [4, 4],
    [1, 8],
    [9, 6],
    [12, 4],
    [4, 12],
    [5, 7],
    [7, 10],
    [10, 5],
    [6, 9],
    [8, 8],
    [10, 12],
    [12, 11],
    [11, 1],
    [3, 5],
    [6, 2],
    [5, 4],
]


def euclid(a, b):
    steps = 0
    while b:
        a, b, steps = b, a % b, steps + 1
    return steps


def paired(group, domain, cases, items):
    batch(group, domain, cases, [(text, lambda x, op=op: op(*x)) for text, op in items])


paired(
    "Pairs",
    "an array [a,b] of integers from 1 to 12",
    pairs,
    [
        ("the greatest common divisor of a and b", gcd),
        ("the least common multiple of a and b", lcm),
        ("the ceiling of a divided by b", lambda a, b: (a + b - 1) // b),
        (
            "the remainder when a to the power b is divided by 1000",
            lambda a, b: pow(a, b, 1000),
        ),
        ("the numerator of a/b in reduced form", lambda a, b: a // gcd(a, b)),
        ("the count of multiples of b from 1 through a", lambda a, b: a // b),
        (
            "the number of unordered selections of b objects from a distinct objects, zero if b>a",
            comb,
        ),
        (
            "the number of shortest paths from (0,0) to (a,b) using right and up steps",
            lambda a, b: comb(a + b, a),
        ),
        (
            "the number of set bits in exactly one of a and b",
            lambda a, b: (a ^ b).bit_count(),
        ),
        (
            "the sum of all integers in the closed interval between a and b regardless of order",
            lambda a, b: sum(range(min(a, b), max(a, b) + 1)),
        ),
        (
            "the count of primes strictly between a and b",
            lambda a, b: sum(prime(i) for i in range(min(a, b) + 1, max(a, b))),
        ),
        ("the perimeter of a rectangle with sides a and b", lambda a, b: 2 * (a + b)),
        (
            "the floor of the Euclidean distance from the origin to (a,b)",
            lambda a, b: isqrt(a * a + b * b),
        ),
        (
            "the number of unit cells crossed through their interiors by the diagonal of an a by b grid",
            lambda a, b: a + b - gcd(a, b),
        ),
        (
            "the number of axis-aligned rectangles in a grid of a by b cells",
            lambda a, b: comb(a + 1, 2) * comb(b + 1, 2),
        ),
        (
            "whether a and b can be the legs of a right triangle with an integer hypotenuse",
            lambda a, b: isqrt(a * a + b * b) ** 2 == a * a + b * b,
        ),
        (
            "the fewest unit increments or decrements to make a equal to b",
            lambda a, b: abs(a - b),
        ),
        (
            "the difference between a squared and b squared in that order",
            lambda a, b: a * a - b * b,
        ),
        (
            "the sum of all positive common divisors",
            lambda a, b: sum(divisors(gcd(a, b))),
        ),
        (
            "the number of Euclidean remainder operations until b becomes zero",
            lambda a, b: euclid(a, b),
        ),
        (
            "the largest multiple of b strictly less than a",
            lambda a, b: (a - 1) // b * b,
        ),
        (
            "the smaller angular distance in degrees between the hour marks a and b on a clock",
            lambda a, b: 30 * min(abs(a - b), 12 - abs(a - b)),
        ),
        (
            "the integer obtained by appending the decimal digits of b to a",
            lambda a, b: int(str(a) + str(b)),
        ),
        (
            "the count of digit 1 in the product of a and b written in decimal",
            lambda a, b: str(a * b).count("1"),
        ),
        (
            "the number of base-b digits needed for a, or -1 if b=1",
            lambda a, b: -1 if b == 1 else next(i for i in range(1, 6) if b**i > a),
        ),
        (
            "the largest power of b that divides a as its exponent, zero for b=1",
            lambda a, b: 0 if b == 1 else max(i for i in range(5) if a % b**i == 0),
        ),
        (
            "the number of ways to roll a total of a on two distinguishable dice with b faces numbered from 1",
            lambda a, b: sum(1 <= a - i <= b for i in range(1, b + 1)),
        ),
        (
            "the value of the b-th term of the arithmetic sequence starting at a with common difference a-1",
            lambda a, b: a + (a - 1) * (b - 1),
        ),
        (
            "the index starting at zero of the first differing bit from the right, or -1 if identical",
            lambda a, b: ((a ^ b) & -(a ^ b)).bit_length() - 1,
        ),
        (
            "the number of nonnegative integer pairs (i,j) satisfying i*a+j*b=24",
            lambda a, b: sum((24 - i * a) % b == 0 for i in range(24 // a + 1)),
        ),
        (
            "whether the two integers share a decimal digit",
            lambda a, b: bool(set(str(a)) & set(str(b))),
        ),
        ("the smaller of a raised to b and 10000", lambda a, b: min(10000, a**b)),
        (
            "the number of carry operations in decimal addition of a and b",
            lambda a, b: int(a % 10 + b % 10 >= 10),
        ),
        (
            "the count of integers from 1 through 100 divisible by exactly one of a and b",
            lambda a, b: sum((i % a == 0) != (i % b == 0) for i in range(1, 101)),
        ),
        (
            "the number of whole b-minute blocks fitting in a hours",
            lambda a, b: 60 * a // b,
        ),
        (
            "the remainder of the decimal reversal of a divided by b",
            lambda a, b: int(str(a)[::-1]) % b,
        ),
        (
            "the maximum number of nonoverlapping 2 by 1 dominoes on an a by b board",
            lambda a, b: a * b // 2,
        ),
        (
            "the ending hour on a 12-hour clock b hours after hour a, using 12 instead of zero",
            lambda a, b: (a + b - 1) % 12 + 1,
        ),
        (
            "the floor of the harmonic mean of a and b",
            lambda a, b: 2 * a * b // (a + b),
        ),
        (
            "the number of decimal digits in a factorial plus b factorial, after adding them",
            lambda a, b: len(str(factorial(a) + factorial(b))),
        ),
    ],
)
vectors = [
    [0],
    [1],
    [-5],
    [1, 2],
    [3, 1, 2],
    [0, 0, 0],
    [1, -1, 1, -1],
    [2, 2, 2, 1],
    [-1, -3, -2, -6],
    [2, 3, 4, 5],
    [5, 4, 3, 2, 1],
    [0, 1, 0, 1, 0],
    [7, 2, 5, 2, 7],
    [-2, 1, -3, 4, -1, 2, 1, -5, 4],
    [1, 3, 2, 4, 5, 6],
    [1, 0, -1, 2, 0, -2],
    [3, 1, 4, 1, 5, 9, 2, 6],
    [2, 1, 2, 1, 2],
    [9, 9, 8, 7, 9],
    [3, 0, 2, 0, 4],
    [-3, 0, 3],
    [1, 2, 3, 4, 5, 6, 7, 8, 9],
]


def chunks(x):
    return [x[i:j] for i in range(len(x)) for j in range(i + 1, len(x) + 1)]


def adjacent(x):
    return pairwise(x)


def rising(x):
    return all(a < b for a, b in adjacent(x))


def lis(x):
    return max(
        len(c) for n in range(len(x) + 1) for c in combinations(x, n) if rising(c)
    )


batch(
    "Sequences",
    "a nonempty integer array of length at most 9 with entries from -9 to 9",
    vectors,
    [
        (
            "the maximum sum of a nonempty contiguous segment",
            lambda x: max(map(sum, chunks(x))),
        ),
        (
            "the largest product of two elements at distinct indices, zero if length one",
            lambda x: max((a * b for a, b in combinations(x, 2)), default=0),
        ),
        (
            "the length of the longest strictly increasing subsequence, possibly noncontiguous",
            lis,
        ),
        (
            "the number of inversions (i<j with x[i]>x[j])",
            lambda x: sum(a > b for a, b in combinations(x, 2)),
        ),
        (
            "the smallest positive integer absent from the array",
            lambda x: next(n for n in range(1, 11) if n not in x),
        ),
        ("the lower median after sorting", median_low),
        (
            "the smallest value among the most frequent elements",
            lambda x: min(x, key=lambda v: (-x.count(v), v)),
        ),
        (
            "the length of the longest run of identical consecutive elements",
            lambda x: max(len(list(g)) for _, g in groupby(x)),
        ),
        (
            "the number of nonempty contiguous segments summing to zero",
            lambda x: sum(sum(c) == 0 for c in chunks(x)),
        ),
        (
            "the longest length of a contiguous segment containing only distinct values",
            lambda x: max(len(c) for c in chunks(x) if len(set(c)) == len(c)),
        ),
        (
            "the maximum positive gain by buying then selling once in this price history, or zero",
            lambda x: max([0] + [b - a for a, b in combinations(x, 2)]),
        ),
        (
            "the number of strict local maxima excluding endpoints",
            lambda x: sum(a < b > c for a, b, c in zip(x, x[1:], x[2:])),
        ),
        (
            "the first zero-based index whose left and right sums are equal, or -1",
            lambda x: next(
                (i for i in range(len(x)) if sum(x[:i]) == sum(x[i + 1 :])), -1
            ),
        ),
        (
            "the number of distinct unordered value pairs summing to 4, using different positions",
            lambda x: len(
                {tuple(sorted(c)) for c in combinations(x, 2) if sum(c) == 4}
            ),
        ),
        (
            "the product of all nonzero elements, using 1 for an empty product",
            lambda x: prod(v for v in x if v),
        ),
        (
            "the sum of squared deviations from the first value",
            lambda x: sum((v - x[0]) ** 2 for v in x),
        ),
        (
            "the greatest common divisor of all magnitudes, zero if all zero",
            lambda x: gcd(*x),
        ),
        (
            "the largest sum of two adjacent elements or zero if length one",
            lambda x: max((a + b for a, b in adjacent(x)), default=0),
        ),
        (
            "the total distance traveled on a number line following these positions",
            lambda x: sum(abs(a - b) for a, b in adjacent(x)),
        ),
        (
            "the last zero-based index of the smallest value",
            lambda x: len(x) - 1 - x[::-1].index(min(x)),
        ),
        (
            "the number of elements strictly above the arithmetic mean",
            lambda x: sum(v * len(x) > sum(x) for v in x),
        ),
        ("the count of distinct absolute values", lambda x: len(set(map(abs, x)))),
        (
            "the minimum absolute difference between any two positions' values, zero if length one",
            lambda x: min((abs(a - b) for a, b in combinations(x, 2)), default=0),
        ),
        (
            "the minimum number of deletions required to leave only equal elements",
            lambda x: len(x) - max(Counter(x).values()),
        ),
        (
            "the maximum sum of nonadjacent selected elements, allowing an empty selection",
            lambda x: max(
                sum(x[i] for i in range(len(x)) if mask >> i & 1)
                for mask in range(1 << len(x))
                if not mask & (mask >> 1)
            ),
        ),
        (
            "the length of the longest contiguous palindrome",
            lambda x: max(len(c) for c in chunks(x) if c == c[::-1]),
        ),
        (
            "the count of index triples i<j<k with values summing to zero",
            lambda x: sum(sum(c) == 0 for c in combinations(x, 3)),
        ),
        (
            "the length of the shortest contiguous segment with sum at least five, zero if none",
            lambda x: min((len(c) for c in chunks(x) if sum(c) >= 5), default=0),
        ),
        (
            "the count of new strict highs encountered left to right, including the first element",
            lambda x: sum(i == 0 or v > max(x[:i]) for i, v in enumerate(x)),
        ),
        (
            "the smallest number of increments by one needed to make all values equal",
            lambda x: len(x) * max(x) - sum(x),
        ),
        (
            "the longest streak of consecutive integer values present, ignoring order and duplicates",
            lambda x: max(
                k for v in x for k in range(1, 10) if all(v + i in x for i in range(k))
            ),
        ),
        (
            "the number of distinct contiguous nonempty subarrays by value",
            lambda x: len(set(map(tuple, chunks(x)))),
        ),
        (
            "the minimum initial balance needed to avoid a negative balance after each transaction, with nonnegative start",
            lambda x: max(-sum(x[:i]) for i in range(len(x) + 1)),
        ),
        (
            "the number of ways to split into two nonempty contiguous pieces of equal sum",
            lambda x: sum(2 * sum(x[:i]) == sum(x) for i in range(1, len(x))),
        ),
        (
            "the sum of the second and next-to-last elements, counting twice if same position, zero for length one",
            lambda x: x[1] + x[-2] if len(x) > 1 else 0,
        ),
        (
            "the length of the longest contiguous segment of alternating parity",
            lambda x: max(
                len(c) for c in chunks(x) if all((a - b) % 2 for a, b in adjacent(c))
            ),
        ),
        (
            "the count of nonzero values with opposite sign to their immediate predecessor",
            lambda x: sum(a * b < 0 for a, b in adjacent(x)),
        ),
        (
            "the largest absolute value of any prefix sum",
            lambda x: max(abs(sum(x[: i + 1])) for i in range(len(x))),
        ),
        (
            "the sum of the three greatest entries including repetitions or all if fewer than three",
            lambda x: sum(sorted(x)[-3:]),
        ),
        (
            "the number of positive primes including repetitions",
            lambda x: sum(map(prime, x)),
        ),
        (
            "the sum of values at indices divisible by three, starting at index zero",
            lambda x: sum(x[::3]),
        ),
        (
            "whether the values are a permutation of 1 through the array length",
            lambda x: sorted(x) == list(range(1, len(x) + 1)),
        ),
        (
            "the number of pairs of indices with equal values, counting each pair once",
            lambda x: sum(comb(v, 2) for v in Counter(x).values()),
        ),
        (
            "the minimum number of unit changes to make the array a palindrome",
            lambda x: sum(abs(a - b) for a, b in zip(x, x[::-1])) // 2,
        ),
        (
            "the amount of water trapped between unit-width bars of these heights relative to any common baseline",
            lambda x: sum(
                min(max(x[: i + 1]), max(x[i:])) - v for i, v in enumerate(x)
            ),
        ),
    ],
)
strings = [
    "",
    "a",
    "A",
    "aAa",
    "abba",
    "ababa",
    "abcabc",
    "banana",
    "Apple pie",
    "a b  c",
    "abc_123",
    "123",
    "00120",
    "a1B2c3",
    "(a(b)c)",
    "(()",
    "a)b(",
    "Hi, Bob!",
    "  hi ",
    "a\tb\nc",
    "xxXYZZ",
    "0x1f",
    "zZ.!?",
    "Mississippi",
    "192.0.2.1",
    "a-b-c",
    "one two one",
    "a@b.org",
    "abcDEF",
    "catcat",
    "AAAA",
    "aba_a",
    "a/b.txt",
    "99 bottles",
]


def balanced(s):
    k = 0
    for ch in s:
        k += (ch == "(") - (ch == ")")
        if k < 0:
            return False
    return k == 0


batch(
    "Text analysis",
    "an ASCII string up to 16 characters, case sensitive unless stated",
    strings,
    [
        (
            "the number of distinct characters occurring exactly once",
            lambda s: sum(v == 1 for v in Counter(s).values()),
        ),
        (
            "the first zero-based position of a nonrepeating character, or -1",
            lambda s: next((i for i, c in enumerate(s) if s.count(c) == 1), -1),
        ),
        (
            "the longest whitespace-separated word length, zero if none",
            lambda s: max(map(len, s.split()), default=0),
        ),
        ("the number of nonempty distinct substrings", lambda s: len(set(chunks(s)))),
        (
            "the length of the longest proper prefix also occurring as a suffix",
            lambda s: max([0] + [i for i in range(1, len(s)) if s[:i] == s[-i:]]),
        ),
        (
            "the shortest block length whose exact repetitions form x, zero for empty",
            lambda s: next(
                (i for i in range(1, len(s) + 1) if s[:i] * (len(s) // i) == s), 0
            ),
        ),
        (
            "whether parentheses balance and nest correctly ignoring other characters",
            balanced,
        ),
        (
            "the sum of maximal runs of decimal digits parsed as base-ten numbers",
            lambda s: sum(map(int, re.findall("[0-9]+", s))),
        ),
        (
            "whether x is a nonempty ASCII identifier beginning with a letter or underscore and continuing with letters, digits or underscores",
            str.isidentifier,
        ),
        (
            "the number of punctuation characters (printable nonalphanumeric nonspace)",
            lambda s: sum(not c.isspace() and not c.isalnum() for c in s),
        ),
        (
            "the number of case-insensitive occurrences of aba including overlaps",
            lambda s: sum(s.lower().startswith("aba", i) for i in range(len(s))),
        ),
        (
            "the ASCII code of the most frequent character breaking ties by smallest code, or -1 if empty",
            lambda s: ord(min(s, key=lambda c: (-s.count(c), c))) if s else -1,
        ),
        (
            "the number of lines, defined as newline count plus one for nonempty input and zero for empty",
            lambda s: s.count("\n") + bool(s),
        ),
        (
            "the length after expanding tabs to the next multiple of four columns, resetting column at newline",
            lambda s: len(s.expandtabs(4)),
        ),
        (
            "the number of uppercase-to-lowercase adjacent transitions",
            lambda s: sum(a.isupper() and b.islower() for a, b in adjacent(s)),
        ),
        (
            "the count of distinct whitespace-separated words ignoring case",
            lambda s: len(set(s.lower().split())),
        ),
        (
            "the length of the initial run of letters",
            lambda s: len(re.match("[a-zA-Z]*", s)[0]),
        ),
        (
            "the number of characters strictly between the first and last lowercase a, zero if fewer than two",
            lambda s: max(0, s.rfind("a") - s.find("a") - 1),
        ),
        (
            "the number of different vowels present ignoring case, using aeiou",
            lambda s: len(set(s.lower()) & set("aeiou")),
        ),
        (
            "the sum of letter positions in the alphabet ignoring case and nonletters, with a=1",
            lambda s: sum(ord(c) - 96 for c in s.lower() if c.isalpha()),
        ),
        (
            "whether the string is nonempty and contains only hexadecimal digits without a prefix",
            lambda s: bool(re.fullmatch("[a-fA-F0-9]+", s)),
        ),
        (
            "the count of maximal contiguous runs of digits",
            lambda s: len(re.findall("[0-9]+", s)),
        ),
        (
            "the number of characters before the last period, or -1 if absent",
            lambda s: s.rfind("."),
        ),
        (
            "the number of leading whitespace characters",
            lambda s: len(s) - len(s.lstrip()),
        ),
        (
            "the number of nonempty palindromic substrings counting each position separately",
            lambda s: sum(c == c[::-1] for c in chunks(s)),
        ),
        (
            "whether a permutation of the characters could form a palindrome",
            lambda s: sum(v % 2 for v in Counter(s).values()) <= 1,
        ),
        (
            "the length of the longest substring with equal numbers of letters and digits, ignoring other characters in the counts, zero if none",
            lambda s: max(
                (
                    len(c)
                    for c in chunks(s)
                    if sum(map(str.isalpha, c)) == sum(map(str.isdigit, c))
                ),
                default=0,
            ),
        ),
        (
            "the number of characters in the last whitespace-separated word, or zero",
            lambda s: len(s.split()[-1]) if s.split() else 0,
        ),
        (
            "the length after collapsing each consecutive run of equal characters to one character",
            lambda s: sum(1 for _ in groupby(s)),
        ),
        (
            "the number of nonempty fields when split on the literal period, without trimming",
            lambda s: sum(bool(t) for t in s.split(".")),
        ),
        (
            "the zero-based index of the first character outside lowercase a through z, or -1 if none",
            lambda s: next((i for i, c in enumerate(s) if not c.islower()), -1),
        ),
        (
            "the maximum length of a run of consonants ignoring case, treating y as a consonant and nonletters as breaks",
            lambda s: max(
                map(len, re.findall("[b-df-hj-np-tv-z]+", s.lower())), default=0
            ),
        ),
        (
            "the number of pairs i<j where character i is lowercase a and character j is lowercase b",
            lambda s: sum(a == "a" and b == "b" for a, b in combinations(s, 2)),
        ),
        (
            "the minimum number of deletions to leave only letters, digits and underscores",
            lambda s: sum(not (c.isalnum() or c == "_") for c in s),
        ),
        (
            "the sum of absolute ASCII differences between neighboring characters",
            lambda s: sum(abs(ord(a) - ord(b)) for a, b in adjacent(s)),
        ),
    ],
)
grids = [
    [0] * 9,
    [1] * 9,
    list(range(1, 10)),
    [1, 0, 0, 0, 1, 0, 0, 0, 1],
    [1, 2, 1, 2, 1, 2, 1, 2, 1],
    [8, 1, 6, 3, 5, 7, 4, 9, 2],
    [0, 2, 1, 3, 0, 4, 5, 6, 0],
    [1, 2, 3, 0, 4, 5, 0, 0, 6],
    [9, 9, 9, 0, 0, 0, 1, 2, 3],
    [2, 4, 6, 1, 5, 2, 9, 4, 0],
    [2, 3, 4, 4, 5, 6, 2, 3, 4],
    [1, 2, 3, 1, 2, 3, 1, 2, 3],
    [5, 4, 3, 8, 7, 6, 2, 1, 0],
    [1, 1, 1, 1, 1, 1, 1, 1, 0],
    [0, 1, 0, 1, 0, 1, 0, 1, 0],
]


def rows(x):
    return [x[i : i + 3] for i in (0, 3, 6)]


def cols(x):
    return list(zip(*rows(x)))


def det(x):
    a, b, c, d, e, f, g, h, i = x
    return a * (e * i - f * h) - b * (d * i - f * g) + c * (d * h - e * g)


def paths(x):
    return [
        x[0] + x[8] + x[a] + x[b] + x[c]
        for a, b, c in [
            (1, 2, 5),
            (1, 4, 5),
            (1, 4, 7),
            (3, 4, 5),
            (3, 4, 7),
            (3, 6, 7),
        ]
    ]


def neighbors(i):
    return [j for j in range(9) if abs(i // 3 - j // 3) + abs(i % 3 - j % 3) == 1]


batch(
    "Grids",
    "a 3 by 3 matrix of digits stored as a flat array in row-major order",
    grids,
    [
        ("its determinant", det),
        (
            "the sum on the anti-diagonal from top right to bottom left",
            lambda x: sum(x[2:7:2]),
        ),
        ("the largest column sum", lambda x: max(map(sum, cols(x)))),
        (
            "the index of the first row with smallest sum, counting from zero",
            lambda x: min(range(3), key=lambda i: sum(rows(x)[i])),
        ),
        (
            "the number of zero entries on the boundary",
            lambda x: x.count(0) - (x[4] == 0),
        ),
        (
            "whether the matrix is symmetric across its main diagonal",
            lambda x: rows(x) == list(map(list, cols(x))),
        ),
        (
            "whether all entries strictly below the main diagonal are zero",
            lambda x: not (x[3] or x[6] or x[7]),
        ),
        (
            "the sum of entries strictly above the main diagonal",
            lambda x: x[1] + x[2] + x[5],
        ),
        (
            "the number of rows with all entries equal",
            lambda x: sum(len(set(r)) == 1 for r in rows(x)),
        ),
        ("the product of the four corner entries", lambda x: x[0] * x[2] * x[6] * x[8]),
        (
            "the maximum sum of a contiguous 2 by 2 block",
            lambda x: max(x[i] + x[i + 1] + x[i + 3] + x[i + 4] for i in (0, 1, 3, 4)),
        ),
        (
            "the number of pairs of horizontally or vertically adjacent cells with equal values, counted once",
            lambda x: sum(
                x[i] == x[j] for i in range(9) for j in neighbors(i) if i < j
            ),
        ),
        (
            "the minimum path sum from top left to bottom right moving down or right, including endpoints",
            lambda x: min(paths(x)),
        ),
        (
            "the number of paths from top left to bottom right using down or right steps that avoid all zero cells including endpoints",
            lambda x: sum(v == 5 for v in paths([int(bool(a)) for a in x])),
        ),
        (
            "the number of cells strictly greater than all their orthogonal neighbors",
            lambda x: sum(all(v > x[j] for j in neighbors(i)) for i, v in enumerate(x)),
        ),
        (
            "the sum of absolute differences across all horizontal neighboring pairs",
            lambda x: sum(abs(a - b) for r in rows(x) for a, b in adjacent(r)),
        ),
        ("the number of distinct rows", lambda x: len(set(map(tuple, rows(x))))),
        (
            "whether rotating by 180 degrees leaves the grid unchanged",
            lambda x: x == x[::-1],
        ),
        (
            "whether all three row sums, three column sums and two diagonal sums coincide",
            lambda x: len(set(map(sum, rows(x) + cols(x) + [x[::4], x[2:7:2]]))) == 1,
        ),
        (
            "the count of columns with strictly increasing values from top to bottom",
            lambda x: sum(map(rising, cols(x))),
        ),
        (
            "the largest absolute difference of entries reflected across the main diagonal",
            lambda x: max(abs(x[i] - x[3 * (i % 3) + i // 3]) for i in range(9)),
        ),
        (
            "the trace of the matrix multiplied by itself using matrix multiplication",
            lambda x: sum(x[i] * x[3 * (i % 3) + i // 3] for i in range(9)),
        ),
        (
            "the center entry of the matrix squared by matrix multiplication",
            lambda x: x[3] * x[1] + x[4] ** 2 + x[5] * x[7],
        ),
        (
            "the determinant of the upper left 2 by 2 submatrix",
            lambda x: x[0] * x[4] - x[1] * x[3],
        ),
        (
            "the number of cells equaling both their row minimum and column maximum",
            lambda x: sum(
                min(rows(x)[i // 3]) == v == max(cols(x)[i % 3])
                for i, v in enumerate(x)
            ),
        ),
        (
            "the least possible sum choosing one element from each row and each column",
            lambda x: min(
                sum(x[3 * i + j] for i, j in enumerate(p))
                for p in permutations(range(3))
            ),
        ),
        (
            "the number of distinct values in the middle row or middle column combined",
            lambda x: len({x[i] for i in (1, 3, 4, 5, 7)}),
        ),
        (
            "the count of rows whose sum equals their corresponding column sum",
            lambda x: sum(sum(a) == sum(b) for a, b in zip(rows(x), cols(x))),
        ),
        (
            "the median of the four corners, using the lower middle",
            lambda x: median_low([x[i] for i in (0, 2, 6, 8)]),
        ),
        (
            "the largest value appearing in every row, or -1 if none",
            lambda x: max(set.intersection(*map(set, rows(x))), default=-1),
        ),
        (
            "the sum of squared entries (squared Frobenius norm)",
            lambda x: sum(v * v for v in x),
        ),
        (
            "the number of cells at Manhattan distance one from the center with value greater than the center",
            lambda x: sum(x[i] > x[4] for i in neighbors(4)),
        ),
        (
            "the difference between the largest and smallest row sums",
            lambda x: max(map(sum, rows(x))) - min(map(sum, rows(x))),
        ),
        (
            "the maximum length of a contiguous horizontal run of nonzero entries in one row",
            lambda x: max([0] + [len(c) for r in rows(x) for c in chunks(r) if all(c)]),
        ),
        (
            "the smallest number of entries to modify to make the matrix diagonal",
            lambda x: sum(bool(v) for i, v in enumerate(x) if i % 4),
        ),
    ],
)
