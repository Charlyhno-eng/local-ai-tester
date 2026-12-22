"""C practice with calendar arithmetic, geometry and standard library parsing."""

import calendar
import datetime as dt
import math
import re

extra = []


def group(name, domain, cases, items):
    for text, fn in items:
        extra.append(
            {
                "group": name,
                "question": f"Given x, {domain}, return {text}.",
                "inputs": cases,
                "expected": [fn(x) for x in cases],
            }
        )


dates = [
    20240101,
    20000229,
    19000228,
    20230301,
    20230430,
    20231231,
    20240228,
    20241231,
    19991231,
    20220615,
    19700101,
    20250704,
    20191230,
    20211111,
    20240831,
    20240901,
    20231013,
    20240131,
    20240201,
]


def date(n):
    return dt.datetime.strptime(str(n), "%Y%m%d").date()


def quarter(d):
    return (d.month - 1) // 3 + 1


def end(d):
    return dt.date(d.year, 12, 31)


def serial(d):
    return int(d.strftime("%Y%m%d"))


def monthdays(d):
    return calendar.monthrange(d.year, d.month)[1]


def days(d):
    return [d.replace(day=k + 1) for k in range(monthdays(d))]


items = [
    ("whether the year is a leap year", lambda d: calendar.isleap(d.year)),
    ("the day of the year starting at 1", lambda d: d.timetuple().tm_yday),
    ("the weekday from Monday=1 to Sunday=7", lambda d: d.isoweekday()),
    ("the number of calendar days in this month", monthdays),
    ("the next date as YYYYMMDD", lambda d: serial(d + dt.timedelta(days=1))),
    (
        "the number of days since 1970-01-01, negative for earlier dates",
        lambda d: (d - dt.date(1970, 1, 1)).days,
    ),
    ("the quarter number from 1 through 4", quarter),
    (
        "the count of Sundays in the given month",
        lambda d: sum(v.weekday() == 6 for v in days(d)),
    ),
    (
        "the number of days remaining this year excluding today",
        lambda d: (end(d) - d).days,
    ),
    (
        "the ISO week number using the week containing January 4 as week 1",
        lambda d: d.isocalendar().week,
    ),
    (
        "the year containing the Thursday of this Monday-to-Sunday week",
        lambda d: d.isocalendar().year,
    ),
    (
        "the date one month earlier, clamping the day to that month's last day, as YYYYMMDD",
        lambda d: serial(previous(d)),
    ),
    (
        "the number of Monday-to-Friday days elapsed this month through today inclusive",
        lambda d: sum(v.weekday() < 5 for v in days(d)[: d.day]),
    ),
    (
        "the first Monday of this month as a day of month",
        lambda d: next(v.day for v in days(d) if v.weekday() == 0),
    ),
    ("whether the date is Friday the 13th", lambda d: d.day == 13 and d.weekday() == 4),
    (
        "the number of whole calendar months since January 1900, ignoring the day",
        lambda d: 12 * (d.year - 1900) + d.month - 1,
    ),
    (
        "the number of days since the start of the current quarter, starting at zero",
        lambda d: (d - d.replace(month=3 * quarter(d) - 2, day=1)).days,
    ),
    (
        "the date of the next strictly later weekday excluding Saturday and Sunday as YYYYMMDD",
        lambda d: serial(
            d + dt.timedelta(days=max(1, 7 - d.weekday()) if d.weekday() >= 4 else 1)
        ),
    ),
    (
        "how many leap years occurred from 1900 through the current year inclusive",
        lambda d: calendar.leapdays(1900, d.year + 1),
    ),
    (
        "the calendar century number with 1900 in century 19",
        lambda d: (d.year + 99) // 100,
    ),
]


def previous(d):
    last = d.replace(day=1) - dt.timedelta(days=1)
    return last.replace(day=min(d.day, last.day))


group(
    "Calendar",
    "a valid Gregorian date encoded as integer YYYYMMDD from 1900 through 2025",
    dates,
    [(s, lambda n, f=f: f(date(n))) for s, f in items],
)

points = [
    [0, 0, 0, 0],
    [1, 2, 3, 4],
    [3, 4, 0, 0],
    [-1, 0, 1, 0],
    [2, 2, 2, -3],
    [-1, -2, 2, 4],
    [1, 1, 3, 3],
    [1, 0, 0, 1],
    [0, 2, 3, 2],
    [4, -3, -5, 2],
    [-2, 5, 3, -4],
    [2, 3, 4, 5],
    [-5, 1, -1, 3],
    [2, -1, 1, 2],
    [0, 0, 4, 2],
    [1, 1, 2, 3],
    [3, 4, 6, 8],
]
items = [
    (
        "the Manhattan distance between A and B",
        lambda a, b, c, d: abs(a - c) + abs(b - d),
    ),
    (
        "the Chebyshev distance between A and B",
        lambda a, b, c, d: max(abs(a - c), abs(b - d)),
    ),
    (
        "the dot product of vectors OA and OB with origin O",
        lambda a, b, c, d: a * c + b * d,
    ),
    (
        "twice the unsigned area of triangle OAB with origin O",
        lambda a, b, c, d: abs(a * d - b * c),
    ),
    (
        "whether A and B lie strictly inside the same Cartesian quadrant",
        lambda a, b, c, d: a * c > 0 and b * d > 0,
    ),
    (
        "the area of the axis-aligned rectangle with opposite corners A and B",
        lambda a, b, c, d: abs((a - c) * (b - d)),
    ),
    (
        "the number of lattice points on segment AB including distinct endpoints, one for identical points",
        lambda a, b, c, d: math.gcd(a - c, b - d) + 1,
    ),
    (
        "whether segment AB has a midpoint with two integer coordinates",
        lambda a, b, c, d: (a + c) % 2 == 0 and (b + d) % 2 == 0,
    ),
    (
        "the square of the Euclidean distance between A and B",
        lambda a, b, c, d: (a - c) ** 2 + (b - d) ** 2,
    ),
    (
        "the orientation of O,A,B with origin O as 1 for counterclockwise, -1 for clockwise or 0 for collinear",
        lambda a, b, c, d: (a * d > b * c) - (a * d < b * c),
    ),
    (
        "whether the closed axis-aligned bounding box of A and B includes the origin",
        lambda a, b, c, d: a * c <= 0 and b * d <= 0,
    ),
    (
        "the greatest absolute coordinate among both points",
        lambda a, b, c, d: max(map(abs, [a, b, c, d])),
    ),
    (
        "the signed difference of the squared distances of A then B from the origin",
        lambda a, b, c, d: a * a + b * b - c * c - d * d,
    ),
    (
        "whether A can move to B in one chess knight move on an infinite board",
        lambda a, b, c, d: sorted([abs(a - c), abs(b - d)]) == [1, 2],
    ),
    (
        "the least number of rook moves on an empty infinite chessboard from A to B",
        lambda a, b, c, d: (a != c) + (b != d),
    ),
    (
        "the minimum squared distance of the origin to the filled axis-aligned rectangle with corners A and B",
        lambda a, b, c, d: (
            (min(a * a, c * c) if a * c > 0 else 0)
            + (min(b * b, d * d) if b * d > 0 else 0)
        ),
    ),
    (
        "the number of integer points strictly inside the axis-aligned rectangle with opposite corners A and B",
        lambda a, b, c, d: max(0, abs(a - c) - 1) * max(0, abs(b - d) - 1),
    ),
    (
        "the number of shortest unit horizontal or vertical paths between the points",
        lambda a, b, c, d: math.comb(abs(a - c) + abs(b - d), abs(a - c)),
    ),
    (
        "the floor of the length of vector OA plus OB with origin O",
        lambda a, b, c, d: math.isqrt((a + c) ** 2 + (b + d) ** 2),
    ),
    (
        "whether the points coincide after rotating A ninety degrees counterclockwise about the origin",
        lambda a, b, c, d: (-b, a) == (c, d),
    ),
]
group(
    "Geometry",
    "an integer array [a,b,c,d] with points A=(a,b), B=(c,d), coordinates from -8 to 8",
    points,
    [(s, lambda x, f=f: f(*x)) for s, f in items],
)

lines = [
    "",
    "0",
    "0012",
    "-123",
    "+42",
    "  8",
    "99x",
    "ab.cd",
    "0x1A",
    "10:45",
    "23:59",
    "24:60",
    "a,b,,c",
    "/usr/bin/a.c",
    "a.txt",
    "1.25",
    "ABCdef",
    "  a b  ",
    "42%",
    "0b101",
    "a@b.c",
    "a_b-9",
    "yes",
    "YES",
    "No",
    "x=42",
    "-2,3,8",
    "a\tb\nc",
    "a/b/",
    "1,1,2",
    "1.2.3.4",
    "12:03",
    "## hello",
    "-3.5",
    "10101",
    "a::b",
    'a="1"',
    "a\\b",
    "aaabaaa",
    "file.C",
    "077",
    "hello WORLD",
    "ff00aa",
    "2020-03-01",
]


def match(s, p):
    return bool(re.fullmatch(p, s))


group(
    "Parsing",
    "an ASCII string no longer than 16 characters, with numeric runs of at most five digits",
    lines,
    [
        (
            "the signed decimal prefix as parsed by atoi, zero if absent",
            lambda s: int(m[0]) if (m := re.match(r"\s*[+-]?\d+", s)) else 0,
        ),
        (
            "whether the entire string is a signed or unsigned decimal integer with optional single leading sign and no whitespace",
            lambda s: match(s, r"[+-]?\d+"),
        ),
        (
            "the value of a valid entire binary string without prefix, or -1 if invalid or empty",
            lambda s: int(s, 2) if match(s, "[01]+") else -1,
        ),
        (
            "the number of seconds since midnight for valid HH:MM 24-hour time, -1 otherwise",
            lambda s: (
                int(s[:2]) * 3600 + int(s[3:]) * 60
                if match(s, "([01][0-9]|2[0-3]):[0-5][0-9]")
                else -1
            ),
        ),
        (
            "the length of the portion after the last slash, using the whole string if no slash",
            lambda s: len(s.split("/")[-1]),
        ),
        (
            "whether the file name ends with .c ignoring case",
            lambda s: s.lower().endswith(".c"),
        ),
        (
            "the number of comma-separated fields including empty ones, one for empty input",
            lambda s: s.count(",") + 1,
        ),
        (
            "the sum of signed integers in a valid comma-separated integer list with optional signs but no spaces, or zero for invalid input",
            lambda s: (
                sum(map(int, s.split(","))) if match(s, r"[+-]?\d+(,[+-]?\d+)*") else 0
            ),
        ),
        (
            "the number of bytes needed for a C copy including its terminating null",
            lambda s: len(s) + 1,
        ),
        (
            "the sign of strcmp against the literal abc as -1, 0 or 1",
            lambda s: (s > "abc") - (s < "abc"),
        ),
        (
            "the length excluding leading and trailing whitespace",
            lambda s: len(s.strip()),
        ),
        (
            "the zero-based index of the first colon or the length when absent",
            lambda s: len(s.split(":")[0]),
        ),
        (
            "the length of the longest initial span containing only characters in 01234567",
            lambda s: len(re.match("[0-7]*", s)[0]),
        ),
        (
            "whether the string contains exactly one @ and a period later than the @",
            lambda s: s.count("@") == 1 and s.rfind(".") > s.find("@"),
        ),
        (
            "the number of distinct case-insensitive ASCII letters",
            lambda s: len({c.lower() for c in s if c.isalpha()}),
        ),
        (
            "the ASCII code of the last non-whitespace character, or -1 for none",
            lambda s: ord(s.rstrip()[-1]) if s.strip() else -1,
        ),
        (
            "the length after escaping each double quote and backslash with one extra backslash",
            lambda s: len(s) + s.count('"') + s.count(chr(92)),
        ),
        (
            "the number of characters strictly inside the first pair of double quotes, or -1 if no pair",
            lambda s: len(s.split('"')[1]) if s.count('"') >= 2 else -1,
        ),
        (
            "the count of ASCII control characters with code below 32",
            lambda s: sum(ord(c) < 32 for c in s),
        ),
        (
            "whether x represents a six-digit RGB color as exactly six hexadecimal digits",
            lambda s: match(s, "[a-fA-F0-9]{6}"),
        ),
        ("the index of the last lowercase a, or -1 if absent", lambda s: s.rfind("a")),
        (
            "the length of the first word delimited only by spaces or tabs, skipping leading spaces and tabs",
            lambda s: len(re.split("[ \t]", s.lstrip(" \t"))[0]),
        ),
        (
            "the value 1 for yes, -1 for no, ignoring case, and zero otherwise",
            lambda s: int(s.lower() == "yes") - int(s.lower() == "no"),
        ),
        (
            "the number of uppercase letters that immediately follow whitespace or start the string",
            lambda s: sum(
                c.isupper() and (i == 0 or s[i - 1].isspace()) for i, c in enumerate(s)
            ),
        ),
        (
            "the first decimal digit following an equals sign as an integer, or -1 if no digit immediately follows any equals sign",
            lambda s: int(m[1]) if (m := re.search("=([0-9])", s)) else -1,
        ),
    ],
)
