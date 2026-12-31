"""Compatibility adapter; engine.numbers is the canonical implementation."""
from engine.numbers import numeric_relations, MAX_NUMBER

MAX_VALUE = 100000

def relations(n, *, limit=10000):
    if type(n) is not int or n<1:
        raise ValueError("Expected positive integer")
    if type(limit) is not int or not 1<=limit<=MAX_VALUE:
        raise ValueError("Invalid bound")
    if n>limit:
        return []
    return [(r["operation"].lower(),r["output"]) for r in numeric_relations(n)]
