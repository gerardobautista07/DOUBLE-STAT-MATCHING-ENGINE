"""Exact, directed number relations; no inferred probabilities or proximity."""
from bisect import bisect_left
from functools import lru_cache
from math import isqrt

MAX_NUMBER = 1_000_000
MAX_PRIME_INDEX = 78_498  # number of primes <= MAX_NUMBER


def _integer(value, maximum=MAX_NUMBER):
    if type(value) is not int or not 0 <= value <= maximum:
        raise ValueError(f"Expected integer in 0..{maximum}.")
    return value


@lru_cache(maxsize=1)
def _primes():
    flags = bytearray(b"\x01") * (MAX_NUMBER + 1)
    flags[0:2] = b"\x00\x00"
    for p in range(2, isqrt(MAX_NUMBER) + 1):
        if flags[p]:
            flags[p*p::p] = b"\x00" * ((MAX_NUMBER - p*p)//p + 1)
    return tuple(i for i, flag in enumerate(flags) if flag)


def prime_index(value):
    """1-based prime rank, None for non-primes."""
    value = _integer(value)
    primes = _primes()
    pos = bisect_left(primes, value)
    return pos + 1 if pos < len(primes) and primes[pos] == value else None


def is_prime(value):
    return prime_index(value) is not None


def nth_prime(index):
    index = _integer(index, MAX_PRIME_INDEX)
    if index == 0:
        raise ValueError("Prime indices start at 1.")
    return _primes()[index - 1]


def triangular_number(index):
    index = _integer(index)
    if index == 0:
        raise ValueError("Positive triangular indices start at 1.")
    return index * (index + 1) // 2


def triangular_index(value):
    """Positive 1-based triangular rank, None otherwise (including 0)."""
    value = _integer(value)
    root = isqrt(8 * value + 1)
    return (root - 1)//2 if value and root*root == 8*value+1 else None


@lru_cache(maxsize=1)
def _sequences():
    # F1=F2=1 is ambiguous for inverse lookup.
    fib=[0,1]
    while fib[-1]<=MAX_NUMBER:
        fib.append(fib[-1]+fib[-2])
    return fib,{n:i for i,n in enumerate(fib) if n>1},{i**3:i for i in range(1,101)}


def numeric_relations(value):
    """Each result is an explicitly labeled one-step directed relation.

    Outputs outside the research domain are omitted, not approximated.
    """
    value = _integer(value)
    fib,indices,cubes=_sequences()
    candidates = [
        ("SQUARE",value**2 if value else None),
        ("SQUARE_ROOT",isqrt(value) if value and isqrt(value)**2==value else None),
        ("CUBE",value**3 if value else None),
        ("CUBE_ROOT",cubes.get(value)),
        ("NTH_FIBONACCI",fib[value] if 0<value<len(fib) else None),
        ("FIBONACCI_INDEX",indices.get(value)),
        ("PRIME_INDEX", prime_index(value)),
        ("NTH_PRIME", nth_prime(value) if 1 <= value <= MAX_PRIME_INDEX else None),
        ("TRIANGULAR_INDEX", triangular_index(value)),
        ("NTH_TRIANGULAR", triangular_number(value) if value else None),
    ]
    return [{"input": value, "operation": op, "output": result}
            for op, result in candidates
            if result is not None and result != value and result <= MAX_NUMBER]


def numerical_paths(value):
    """Direct and one-step paths plus the predefined prime-index triangular chain.

    No arbitrary recursive expansion or inverse cycles.
    """
    value = _integer(value)
    yield {"operation":"EXACT_EQUALITY","output":value,"path":[]}
    for step in numeric_relations(value):
        yield {"operation":step["operation"],"output":step["output"],"path":[step]}
        if step["operation"] == "PRIME_INDEX":
            for second in numeric_relations(step["output"]):
                if second["operation"] == "NTH_TRIANGULAR" and second["output"] != value:
                    yield {"operation":"PRIME_INDEX_THEN_NTH_TRIANGULAR",
                           "output":second["output"],"path":[step,second]}
