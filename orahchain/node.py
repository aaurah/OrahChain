"""Wallet-as-node contribution: user-controlled, OFF by default.

Modes: off (wallet only, no contribution), light (relay + verify headers,
small caps), full (validate + store chain + relay, larger caps).
User sets CPU %, RAM MB, storage GB caps, battery floor, WiFi-only,
charging-only; can pause/off anytime. This prototype does SIMULATED
resource accounting + reward estimation only — it does not actually
consume the device beyond the local testnet process, and rewards are
testnet accounting, not real coins/money.
"""
from dataclasses import dataclass, field

MODES = ("off", "light", "full")
# mode -> (max cpu %, max ram MB, max storage GB) hard ceilings per mode
CEILINGS = {"off": (0, 0, 0), "light": (10, 256, 2), "full": (50, 2048, 100)}
# testnet reward rates per hour at full utilisation of the user's caps
REWARD_PER_HOUR = {"off": 0.0, "light": 0.1, "full": 1.0}  # ORAH, simulated

@dataclass
class NodeConfig:
    mode: str = "off"               # OFF by default, user must opt in
    cpu_percent: int = 5            # user cap, % of device CPU
    ram_mb: int = 128               # user cap
    storage_gb: float = 1.0         # user cap
    battery_floor_percent: int = 30 # pause below this battery level
    wifi_only: bool = True
    charging_only: bool = False
    paused: bool = False

    def validate(self):
        if self.mode not in MODES: raise ValueError(f"mode must be {MODES}")
        cpu_c, ram_c, sto_c = CEILINGS[self.mode]
        if not (0 <= self.cpu_percent <= cpu_c):
            raise ValueError(f"cpu_percent exceeds {self.mode} ceiling {cpu_c}%")
        if not (0 <= self.ram_mb <= ram_c):
            raise ValueError(f"ram_mb exceeds {self.mode} ceiling {ram_c} MB")
        if not (0 <= self.storage_gb <= sto_c):
            raise ValueError(f"storage_gb exceeds {self.mode} ceiling {sto_c} GB")
        if not (0 <= self.battery_floor_percent <= 100):
            raise ValueError("battery_floor_percent 0-100")
        return self

    def set_mode(self, mode):
        self.mode = mode
        cpu_c, ram_c, sto_c = CEILINGS[mode]
        self.cpu_percent = min(self.cpu_percent, cpu_c)
        self.ram_mb = min(self.ram_mb, ram_c)
        self.storage_gb = min(self.storage_gb, sto_c)
        return self.validate()

    def can_run(self, battery_percent=100, on_wifi=True, charging=True):
        """Gate checks before contributing. Off/paused always wins."""
        if self.mode == "off" or self.paused: return False, "off/paused by user"
        if battery_percent < self.battery_floor_percent:
            return False, f"battery {battery_percent}% below floor {self.battery_floor_percent}%"
        if self.wifi_only and not on_wifi: return False, "wifi-only, not on WiFi"
        if self.charging_only and not charging: return False, "charging-only, not charging"
        return True, "ok"

    def pause(self): self.paused = True; return self
    def resume(self): self.paused = False; return self
    def turn_off(self): return self.set_mode("off")

@dataclass
class ContributionAccount:
    """Simulated accounting of contributed resources + testnet rewards."""
    config: NodeConfig = field(default_factory=NodeConfig)
    hours_contributed: float = 0.0
    blocks_validated: int = 0
    txs_relayed: int = 0
    storage_used_gb: float = 0.0
    rewards_orah: float = 0.0       # simulated testnet accounting only

    def record(self, hours, blocks=0, txs=0, storage_gb=0.0,
               battery_percent=100, on_wifi=True, charging=True, utilisation=1.0):
        ok, reason = self.config.can_run(battery_percent, on_wifi, charging)
        if not ok: return {"accepted": False, "reason": reason, "reward_orah": 0.0}
        if self.storage_used_gb + storage_gb > self.config.storage_gb:
            return {"accepted": False, "reason": "storage cap reached", "reward_orah": 0.0}
        utilisation = max(0.0, min(1.0, utilisation))
        reward = REWARD_PER_HOUR[self.config.mode] * hours * utilisation
        self.hours_contributed += hours
        self.blocks_validated += blocks
        self.txs_relayed += txs
        self.storage_used_gb += storage_gb
        self.rewards_orah += reward
        return {"accepted": True, "reason": "ok", "reward_orah": reward}

    def status(self):
        return {"mode": self.config.mode, "paused": self.config.paused,
                "caps": {"cpu_percent": self.config.cpu_percent,
                         "ram_mb": self.config.ram_mb,
                         "storage_gb": self.config.storage_gb},
                "hours_contributed": self.hours_contributed,
                "blocks_validated": self.blocks_validated,
                "txs_relayed": self.txs_relayed,
                "storage_used_gb": self.storage_used_gb,
                "rewards_orah_simulated": self.rewards_orah}
