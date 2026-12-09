"""Graded problems. Math answers are computed here by brute force; code is checked by tests."""
from functools import lru_cache
from itertools import combinations, permutations
from math import isqrt


def m1():
    return sum(all(p[i] != i + 1 for i in range(8)) and all(p[i + 1] != p[i] + 1 for i in range(7))
               for p in permutations(range(1, 9)))


def m2():
    n = 0
    for a in range(1, 101):
        for b in range(a, 101):
            for c in range(b, min(a + b, 101)):
                x = (a + b + c) * (-a + b + c) * (a - b + c) * (a + b - c)
                if x % 16 == 0 and isqrt(x // 16) ** 2 == x // 16:
                    n += 1
    return n


def m3():
    @lru_cache(None)
    def f(pos, mask, mono):
        if pos == 32:
            return mono == 6
        if mask & 1:
            return f(pos + 1, mask >> 1, mono)
        total = f(pos + 1, mask >> 1, mono + 1) if mono < 6 else 0
        if pos % 4 < 3 and not mask & 2:
            total += f(pos + 2, mask >> 2, mono)
        if pos < 28:
            total += f(pos + 1, (mask >> 1) | 8, mono)
        return total
    return f(0, 0, 0)


def m4():
    return sum(pow(k, k, 1000) for k in range(1, 2027)) % 1000


def m5():
    @lru_cache(None)
    def f(i, last):
        if i > 30:
            return 1
        total = f(i + 1, (last << 1) & 31)
        if not (last & 0b100 or last & 0b10000):
            total += f(i + 1, ((last << 1) | 1) & 31)
        return total
    return f(1, 0)


def m6():
    return sum(sum(map(int, str(n))) == sum(map(int, str(3 * n))) for n in range(1, 10001))


def m7():
    return sum(1 for c in combinations(range(1, 26), 4) if sum(x * x for x in c) % 7 == 0)


def m8():
    return sum(n for n in range(1, 5001) if (n * n + n + 41) % 43 == 0 and isqrt(2 * n + 1) ** 2 == 2 * n + 1)


MATH = [
    (m1, "How many permutations p of {1,...,8} satisfy both: p(i) != i for every i, and no position i has p(i+1) = p(i) + 1?"),
    (m2, "Count triples of integers 1 <= a <= b <= c <= 100 that form a non-degenerate triangle whose area is an integer."),
    (m3, "In how many ways can a board with 4 columns and 8 rows be tiled with dominoes and unit squares using exactly 6 unit squares?"),
    (m4, "What is the sum of k^k for k = 1 to 2026, taken modulo 1000?"),
    (m5, "How many subsets of {1,...,30} (including the empty set) contain no two elements whose difference is 3 or 5?"),
    (m6, "How many integers n with 1 <= n <= 10000 have the same decimal digit sum as 3n?"),
    (m7, "How many 4-element subsets of {1,...,25} have a sum of squares divisible by 7?"),
    (m8, "Find the sum of all n with 1 <= n <= 5000 such that 43 divides n^2+n+41 and 2n+1 is a perfect square. If there are none, answer 0."),
]

CODE = [
    ("Write `is_match(s: str, p: str) -> bool`: full-string regular expression matching where '.' matches any one "
     "character and 'x*' matches zero or more of the preceding element. Do not use the re module.",
     """
import re, random
random.seed(1)
for _ in range(3000):
    s = ''.join(random.choice('ab') for _ in range(random.randint(0, 7)))
    p = ''.join(random.choice(['a','b','.','a*','b*','.*']) for _ in range(random.randint(0, 5)))
    assert is_match(s, p) == bool(re.fullmatch(p, s)), (s, p)
assert is_match('a'*30, 'a*'*12 + 'b') is False
"""),
    ("Write `trap(height_map: list[list[int]]) -> int`: units of rain water trapped by a 2D elevation map "
     "(water flows between 4-neighbours and off the border).",
     """
import random
def brute(g):
    R, C = len(g), len(g[0]); hi = max(map(max, g)); total = 0
    for h in range(1, hi + 1):
        low = {(r, c) for r in range(R) for c in range(C) if g[r][c] < h}
        st = [(r, c) for r, c in low if r in (0, R-1) or c in (0, C-1)]; seen = set(st)
        while st:
            r, c = st.pop()
            for n in ((r+1,c),(r-1,c),(r,c+1),(r,c-1)):
                if n in low and n not in seen: seen.add(n); st.append(n)
        total += len(low - seen)
    return total
random.seed(2)
for _ in range(600):
    R, C = random.randint(1, 6), random.randint(1, 6)
    g = [[random.randint(0, 6) for _ in range(C)] for _ in range(R)]
    assert trap([row[:] for row in g]) == brute(g), g
"""),
    ("Write `smallest_topo_order(n: int, edges: list[tuple[int,int]]) -> list[int]`: the lexicographically smallest "
     "topological order of nodes 0..n-1 where (u, v) means u before v; return [] if there is a cycle.",
     """
import random, itertools
random.seed(3)
for _ in range(800):
    n = random.randint(1, 6)
    e = [(random.randrange(n), random.randrange(n)) for _ in range(random.randint(0, 7))]
    want = next((list(p) for p in itertools.permutations(range(n)) if all(p.index(u) < p.index(v) for u, v in e)), [])
    assert smallest_topo_order(n, e) == want, (n, e)
"""),
    ("Write a class `TTLCache(capacity: int)` with `put(key, value, ttl, now)` and `get(key, now)` (returns None if "
     "absent or expired; an item expires when now >= put_time + ttl). When inserting a new key into a full cache, first "
     "drop expired items; if it is still full, evict the least recently used. Both get and put count as use. "
     "`now` never decreases.",
     """
c = TTLCache(2)
c.put('a', 1, 10, 0); c.put('b', 2, 3, 0)
assert c.get('a', 1) == 1
c.put('c', 3, 10, 5)          # b expired, so a stays
assert c.get('a', 5) == 1 and c.get('b', 5) is None and c.get('c', 5) == 3
c.put('d', 4, 10, 6)          # a is least recently used
assert c.get('a', 6) is None and c.get('c', 6) == 3 and c.get('d', 6) == 4
c.put('c', 30, 1, 7)
assert c.get('c', 7) == 30 and c.get('c', 8) is None and c.get('d', 15) == 4 and c.get('d', 16) is None
"""),
    ("Write `count_range_sum(nums: list[int], lower: int, upper: int) -> int`: the number of contiguous subarrays whose "
     "sum lies in [lower, upper]. It must be O(n log n); n can be 100000.",
     """
import random
random.seed(4)
for _ in range(600):
    a = [random.randint(-6, 6) for _ in range(random.randint(0, 12))]
    lo = random.randint(-10, 5); hi = lo + random.randint(0, 10)
    want = sum(lo <= sum(a[i:j]) <= hi for i in range(len(a)) for j in range(i+1, len(a)+1))
    assert count_range_sum(a, lo, hi) == want, (a, lo, hi)
big = [random.randint(-100, 100) for _ in range(100000)]
count_range_sum(big, -50, 50)
"""),
    ("Write `min_cut_palindromes(s: str) -> int`: the minimum number of cuts to split s into palindromes. "
     "len(s) can be 3000.",
     """
import random, functools
random.seed(5)
for _ in range(800):
    s = ''.join(random.choice('ab') for _ in range(random.randint(1, 10)))
    @functools.lru_cache(None)
    def f(i):
        if i == len(s): return -1
        return min(1 + f(j) for j in range(i+1, len(s)+1) if s[i:j] == s[i:j][::-1])
    assert min_cut_palindromes(s) == f(0), s
assert min_cut_palindromes('a'*3000) == 0
"""),
]

TOOLS = [
    {"type": "function", "function": {"name": "get_weather", "description": "Current weather for a city",
        "parameters": {"type": "object", "properties": {"city": {"type": "string"}, "unit": {"type": "string", "enum": ["c", "f"]}}, "required": ["city"]}}},
    {"type": "function", "function": {"name": "create_event", "description": "Create a calendar event",
        "parameters": {"type": "object", "properties": {"title": {"type": "string"}, "date": {"type": "string", "description": "YYYY-MM-DD"},
            "start": {"type": "string", "description": "HH:MM, 24h"}, "minutes": {"type": "integer"}}, "required": ["title", "date", "start", "minutes"]}}},
    {"type": "function", "function": {"name": "search_files", "description": "Search files by name pattern in a folder",
        "parameters": {"type": "object", "properties": {"pattern": {"type": "string"}, "folder": {"type": "string"}}, "required": ["pattern", "folder"]}}},
]

# (prompt, expected function name or None, check on the arguments)
TOOL_CASES = [
    ("What's the weather in Munich in Celsius?", "get_weather", lambda a: "munich" in a["city"].lower() and a.get("unit", "c") == "c"),
    ("把周五（2026-12-11）下午三点半的牙医预约加到日历里，时长45分钟。", "create_event", lambda a: a["date"] == "2026-12-11" and a["start"] == "15:30" and a["minutes"] == 45),
    ("Find all PDF files in ~/Documents/tax.", "search_files", lambda a: "pdf" in a["pattern"].lower() and "tax" in a["folder"]),
    ("东京现在天气怎么样？用华氏度。", "get_weather", lambda a: a.get("unit") == "f" and ("东京" in a["city"] or "tokyo" in a["city"].lower())),
    ("What is 12 times 12?", None, None),
    ("Book a 1.5 hour project review on 2027-01-04 at 9am.", "create_event", lambda a: a["date"] == "2027-01-04" and a["start"] == "09:00" and a["minutes"] == 90),
]
