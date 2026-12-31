import unittest
from engine.numbers import (
    is_prime, nth_prime, prime_index, triangular_number,
    triangular_index, numeric_relations, MAX_NUMBER,
)


class NumberTests(unittest.TestCase):
    def test_requested_primes(self):
        for index, prime in [(17,59),(18,61),(35,149),(36,151),(51,233),(201,1229)]:
            self.assertEqual(nth_prime(index), prime)
            self.assertEqual(prime_index(prime), index)
            self.assertTrue(is_prime(prime))

    def test_triangular(self):
        self.assertEqual(triangular_number(36), 666)
        self.assertEqual(triangular_index(666), 36)
        self.assertIsNone(triangular_index(667))
        self.assertIsNone(triangular_index(0))

    def test_zero_and_validation(self):
        for value in (0,1,4,118):
            self.assertFalse(is_prime(value))
        self.assertEqual(numeric_relations(0), [])
        for value in (-1, True, 2.5, MAX_NUMBER+1):
            with self.assertRaises(ValueError):
                numeric_relations(value)
        for function in (nth_prime, triangular_number):
            with self.assertRaises(ValueError):
                function(0)

    def test_explicit_chain(self):
        self.assertIn({"input":151,"operation":"PRIME_INDEX","output":36}, numeric_relations(151))
        self.assertIn({"input":36,"operation":"NTH_TRIANGULAR","output":666}, numeric_relations(36))
        self.assertTrue(all(r["output"] <= MAX_NUMBER for r in numeric_relations(MAX_NUMBER)))
