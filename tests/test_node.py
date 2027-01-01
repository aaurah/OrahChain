import sys, unittest
sys.path.insert(0, __file__.rsplit("/tests/", 1)[0])
from orahchain.node import NodeConfig, ContributionAccount

class TestNode(unittest.TestCase):
    def test_off_by_default(self):
        c = NodeConfig()
        self.assertEqual(c.mode, "off")
        self.assertFalse(c.can_run()[0])

    def test_caps_enforced_per_mode(self):
        with self.assertRaises(ValueError):
            NodeConfig(mode="light", cpu_percent=50).validate()
        with self.assertRaises(ValueError):
            NodeConfig(mode="full", ram_mb=99999).validate()
        NodeConfig(mode="full", cpu_percent=50, ram_mb=2048, storage_gb=100).validate()

    def test_set_mode_clamps_caps(self):
        c = NodeConfig(mode="full", cpu_percent=50, ram_mb=2048, storage_gb=100)
        c.set_mode("light")
        self.assertEqual((c.cpu_percent, c.ram_mb, c.storage_gb), (10, 256, 2))

    def test_battery_wifi_charging_gates(self):
        c = NodeConfig(mode="light", battery_floor_percent=30,
                       wifi_only=True, charging_only=True)
        self.assertFalse(c.can_run(battery_percent=20)[0])
        self.assertFalse(c.can_run(on_wifi=False)[0])
        self.assertFalse(c.can_run(charging=False)[0])
        self.assertTrue(c.can_run(battery_percent=80, on_wifi=True, charging=True)[0])

    def test_pause_and_off_anytime(self):
        c = NodeConfig(mode="full")
        c.pause(); self.assertFalse(c.can_run()[0])
        c.resume(); self.assertTrue(c.can_run()[0])
        c.turn_off(); self.assertFalse(c.can_run()[0])

    def test_rewards_simulated_and_storage_cap(self):
        a = ContributionAccount(NodeConfig(mode="full", storage_gb=1))
        r = a.record(hours=2, blocks=10, txs=100, storage_gb=0.5)
        self.assertTrue(r["accepted"]); self.assertEqual(r["reward_orah"], 2.0)
        r2 = a.record(hours=1, storage_gb=0.6)
        self.assertFalse(r2["accepted"])  # storage cap
        off = ContributionAccount()
        self.assertFalse(off.record(hours=10)["accepted"])
        self.assertEqual(off.rewards_orah, 0.0)

if __name__ == "__main__":
    unittest.main()
