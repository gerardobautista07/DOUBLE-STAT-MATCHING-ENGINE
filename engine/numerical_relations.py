"""Exact mathematical relations for numerical DD scenarios."""
from functools import lru_cache
from math import isqrt

MAX_VALUE = 100000

@lru_cache(maxsize=1)
def prime_catalog():
    # Bound both input indices and inverse lookup values.
    primes=[]
    n=2
    while len(primes)<MAX_VALUE:
        if all(n%p for p in primes if p<=isqrt(n)):
            primes.append(n)
        n+=1
    return tuple(primes)

def relations(n, *, limit=10000):
    if type(n) is not int or n<1:
        raise ValueError("Expected positive integer")
    if type(limit) is not int or not 1<=limit<=MAX_VALUE:
        raise ValueError("Invalid bound")
    if n>limit:
        return []
    out=[]
    # Generate only the primes needed for the configured bound.
    primes=_primes(limit)
    out.append(("nth_prime",primes[n-1]))
    index=_indices(limit).get(n)
    if index is not None:
        out.append(("prime_index",index))
    out.append(("nth_triangular",n*(n+1)//2))
    root=isqrt(8*n+1)
    if root*root==8*n+1 and root%2:
        out.append(("triangular_index",(root-1)//2))
    return out

@lru_cache(maxsize=4)
def _primes(count):
    # 20*count+100 safely exceeds the nth prime for this bounded range.
    size=20*count+100
    sieve=bytearray(b"\x01")*(size+1)
    sieve[:2]=b"\x00\x00"
    for p in range(2,isqrt(size)+1):
        if sieve[p]:
            sieve[p*p::p]=b"\x00"*(((size-p*p)//p)+1)
    return tuple(i for i,v in enumerate(sieve) if v)[:count]

@lru_cache(maxsize=4)
def _indices(count):
    return {p:i for i,p in enumerate(_primes(count),1)}
