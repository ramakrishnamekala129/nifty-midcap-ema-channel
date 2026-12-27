"""Configuration dataclasses for strategy, costs, and data loading."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = PROJECT_ROOT / "data"
CACHE_DIR = DATA_DIR / "cache"
OUTPUT_DIR = PROJECT_ROOT / "output"
FALLBACK_UNIVERSE_CSV = DATA_DIR / "nifty_midcap_100.csv"

NSE_MIDCAP_100_URL = (
    "https://www.niftyindices.com/IndexConstituent/ind_niftymidcap100list.csv"
)
UPSTOX_API_BASE = "https://api.upstox.com"
UPSTOX_TOKEN_ENV = "UPSTOX_ACCESS_TOKEN"
COMMANDCODE_API_BASE = "https://api.commandcode.ai/provider/v1"
COMMANDCODE_TOKEN_ENV = "COMMANDCODE_API_KEY"
COMMANDCODE_DEFAULT_MODEL = "deepseek/deepseek-v4.1-flash"
IST_TZ = "Asia/Kolkata"


@dataclass(frozen=True)
class StrategyConfig:
    """Parameters defining the MTF EMA High/Low Channel swing strategy."""

    ema_length: int = 9  # Typically 9 or 13
    entry_tf: str = "either"  # "1h", "2h", or "either"
    exit_tf: str = "1d"  # "1d", "2h", "1h", or "entry"
    stop_loss_type: str = "atr"  # "none", "pct", or "atr"
    stop_loss_pct: float = 5.0  # Used when stop_loss_type == "pct"
    atr_length: int = 14
    atr_multiplier: float = 2.0  # Used when stop_loss_type == "atr"
    trailing_stop: bool = False  # If True, trail SL using highest high - k*ATR
    max_hold_days: int | None = None
    watchlist_pct: float = 1.5  # Near-breakout threshold (%) below EMA_High
    extended_pct: float = 3.0  # Above EMA_High (%) considered overextended

    def __post_init__(self) -> None:
        if self.ema_length < 2:
            raise ValueError("ema_length must be >= 2")
        if self.entry_tf not in {"1h", "2h", "either"}:
            raise ValueError("entry_tf must be one of: '1h', '2h', 'either'")
        if self.exit_tf not in {"1d", "2h", "1h", "entry"}:
            raise ValueError("exit_tf must be one of: '1d', '2h', '1h', 'entry'")
        if self.stop_loss_type not in {"none", "pct", "atr"}:
            raise ValueError("stop_loss_type must be one of: 'none', 'pct', 'atr'")
        if self.stop_loss_pct <= 0:
            raise ValueError("stop_loss_pct must be > 0")
        if self.atr_length < 2:
            raise ValueError("atr_length must be >= 2")
        if self.atr_multiplier <= 0:
            raise ValueError("atr_multiplier must be > 0")


@dataclass(frozen=True)
class CostConfig:
    """Realistic NSE delivery equity transaction costs and slippage."""

    slippage_pct: float = 0.05  # Per side (%)
    round_trip_fee_pct: float = 0.25  # Approx STT + stamp + exchange + GST (%)


@dataclass(frozen=True)
class DataConfig:
    """Market data download and caching parameters."""

    source: str = "upstox"  # "upstox" or "yfinance"
    daily_period: str = "2y"
    hourly_period: str = "730d"  # ~2 years of 1h bars (chunked for Upstox V3)
    cache_ttl_daily_minutes: int = 360
    cache_ttl_hourly_minutes: int = 15
    use_cache: bool = True
    cache_dir: Path = CACHE_DIR
    upstox_access_token: str | None = None  # Falls back to UPSTOX_ACCESS_TOKEN env var
    upstox_request_delay_s: float = 0.05  # Gentle pacing well under 50 req/s
    upstox_chunk_days_hourly: int = 85  # Safely under V3 1-quarter cap per request

    def __post_init__(self) -> None:
        if self.source not in {"upstox", "yfinance"}:
            raise ValueError("source must be one of: 'upstox', 'yfinance'")
        if self.upstox_chunk_days_hourly < 1 or self.upstox_chunk_days_hourly > 90:
            raise ValueError("upstox_chunk_days_hourly must be between 1 and 90")
