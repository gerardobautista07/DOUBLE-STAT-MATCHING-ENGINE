import unittest
from sports_probability.logistic import LogisticDD, evaluate


class TestSportsLogistic(unittest.TestCase):
    def setUp(self):
        self.examples = [{"features":{"x":i,"missing":None},"label":int(i>=10)}
                         for i in range(20)]

    def test_learning(self):
        model = LogisticDD().fit(self.examples)
        self.assertLess(model.predict({"x":2}),model.predict({"x":18}))
        self.assertLess(evaluate(model,self.examples)["brier"],0.25)

    def test_preprocessing(self):
        model = LogisticDD().fit(self.examples)
        before = dict(model.scaling)
        self.assertTrue(0<=model.predict({"x":1000})<=1)
        self.assertEqual(model.scaling,before)

    def test_missing(self):
        model = LogisticDD().fit(self.examples)
        self.assertTrue(0<=model.predict({})<=1)

    def test_insufficient(self):
        with self.assertRaises(ValueError):
            LogisticDD().fit(self.examples[:5])
