"""Debug script to test a single query and see results."""
import asyncio
import sys
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.browser_calculator import BrowserCalculator, CalculatorQuery


async def debug():
    async with BrowserCalculator(headless=True, cache_enabled=False, request_delay_ms=400) as calc:
        print("Testing Fox usmash vs Fox at various percents...\n")

        # Test at different percents to find kill threshold
        for pct in [50, 60, 70, 75, 80, 85, 90, 100, 120]:
            r = await calc.query(CalculatorQuery(
                attacker="fox",
                victim="fox",
                move="usmash",
                percent=pct,
                stage="bf",
            ))
            if r:
                print(f"  {pct}%: kills={r.kills}, kb={r.knockback_units}, hitstun={r.hitstun_frames}")
            else:
                print(f"  {pct}%: FAILED")


if __name__ == "__main__":
    asyncio.run(debug())
