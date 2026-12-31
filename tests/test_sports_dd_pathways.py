import unittest
from sports_probability.dd_pathways import joint_pathways

class TestDDPathways(unittest.TestCase):
    def test_union(self):
        r=joint_pathways([(12,11,10),(12,11,0),(12,0,11),(0,11,11)]*5)
        self.assertAlmostEqual(r["dd"],1)
        self.assertAlmostEqual(r["dd"],r["pts_reb"]+r["pts_ast"]+r["reb_ast"]-2*r["all_three"])
        self.assertAlmostEqual(sum(r["states"].values()),1)
        self.assertEqual(r["status"],"EXPERIMENTAL")
    def test_recency(self):
        r=joint_pathways([(12,0,0),(12,11,0)],half_life=1)
        self.assertAlmostEqual(r["dd"],2/3)
        self.assertEqual(r["status"],"INSUFFICIENT_HISTORY")
    def test_empty(self):
        self.assertEqual(joint_pathways([])["status"],"INSUFFICIENT_HISTORY")
    def test_invalid(self):
        for row in [(12,-1,0),(12,1.5,0),(12,0,float("nan"))]:
            with self.assertRaises(ValueError):
                joint_pathways([row])
        with self.assertRaises(ValueError):
            joint_pathways([],half_life=0)
