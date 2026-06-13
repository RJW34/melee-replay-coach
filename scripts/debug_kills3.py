"""Debug kill detection - proper fresh page each time."""
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from playwright.async_api import async_playwright


async def test_single_percent(p, pct):
    """Test a single percent with a fresh page."""
    browser = await p.chromium.launch(headless=True)
    page = await browser.new_page()

    await page.goto("https://ikneedata.com/calculator.html")
    await page.wait_for_load_state("networkidle")
    await asyncio.sleep(2)

    # Select Fox
    await page.click("#Fx")
    await asyncio.sleep(0.3)

    # Set percent FIRST
    await page.fill("#percentNumberEdit", str(pct))
    await page.keyboard.press("Enter")
    await asyncio.sleep(0.3)

    # Then click usmash
    await page.click("#usmash")
    await asyncio.sleep(0.3)

    # Then clean
    await page.click("#clean")
    await asyncio.sleep(0.3)

    # Then id0
    await page.click("#id0")
    await asyncio.sleep(0.3)

    # Now trigger trajectory
    await page.evaluate("""
        () => {
            if (window.t && window.t.t1) {
                window.t.t1.trajFrozen = false;
            }
        }
    """)

    display = await page.query_selector("#display")
    if display:
        box = await display.bounding_box()
        if box:
            await page.mouse.move(
                box['x'] + box['width'] / 2,
                box['y'] + box['height'] / 3
            )
            await asyncio.sleep(0.3)
            await page.evaluate("""
                () => {
                    if (window.t && window.t.t1) {
                        window.t.t1.trajFrozen = true;
                    }
                }
            """)

    # Get result
    kill_info = await page.evaluate("""
        () => {
            const t1 = window.t && window.t.t1;
            if (!t1) return {error: 'no t1'};
            return {
                knockback: t1.knockback,
                killFrame: t1.killFrame,
                percent: t1.percent,
            };
        }
    """)

    await browser.close()
    return kill_info


async def debug():
    async with async_playwright() as p:
        print("Testing Fox usmash clean vs Fox at various percents...")
        print("(Each test uses a fresh browser page)")
        print()

        for pct in [30, 50, 70, 80, 90, 100, 120]:
            result = await test_single_percent(p, pct)
            kills = result.get('killFrame', -1) >= 0
            print(f"  {pct}%: kills={kills}, killFrame={result.get('killFrame')}, kb={result.get('knockback', 0):.1f}")


if __name__ == "__main__":
    asyncio.run(debug())
