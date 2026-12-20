import math, os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import link_budget as lb


class T(unittest.TestCase):
    def test_fspl_1km_868(self): self.assertAlmostEqual(lb.fspl_db(1, 868), 91.2, delta=0.1)
    def test_sensitivity_sf12_125(self): self.assertAlmostEqual(lb.sensitivity_dbm(12, 125, 6), -137.0, delta=0.1)
    def test_airtime_sf7_30B(self): self.assertAlmostEqual(lb.airtime_s(30, 7, 125), 0.0720, delta=0.002)
    def test_airtime_grows_with_sf(self):
        a = [lb.airtime_s(30, sf, 125) for sf in range(7, 13)]
        self.assertEqual(a, sorted(a))
    def test_knife_edge_grazing_6dB(self): self.assertAlmostEqual(lb.knife_edge_db(0.0), 6.0, delta=0.1)
    def test_knife_edge_clear_zero(self): self.assertEqual(lb.knife_edge_db(-1.0), 0.0)
    def test_fresnel_5km(self): self.assertAlmostEqual(lb.fresnel_r1_m(5), 20.8, delta=0.2)
    def test_horizon(self): self.assertAlmostEqual(lb.horizon_km(2, 100), 4.12 * (math.sqrt(2) + 10), delta=0.01)
    def test_range_inverts_fspl(self):
        d = lb.max_range_km(15, 0, -130, margin_db=0)
        self.assertAlmostEqual(15 + 0 - lb.fspl_db(d), -130, delta=0.01)


if __name__ == "__main__":
    unittest.main()
