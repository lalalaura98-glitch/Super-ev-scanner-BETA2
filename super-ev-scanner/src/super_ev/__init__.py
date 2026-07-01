"""super_ev — unified sports-betting +EV / arbitrage / props scanner."""

from .config import Settings
from .ev_scanner import scan_ev
from .arb_scanner import find_arbitrage

__all__ = ["Settings", "scan_ev", "find_arbitrage"]
__version__ = "1.0.0"
