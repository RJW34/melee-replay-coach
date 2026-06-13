"""Debug kill detection - fresh selection each time."""
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from playwright.async_api import async_playwright


async def debug():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        page = await browser.new_page()

        print("Loading calculator...")
        await page.goto("https://ikneedata.com/calculator.html")
        await page.wait_for_load_state("networkidle")
        await asyncio.sleep(3)

        # Test at various percents with FRESH selection each time
        for pct in [30, 50, 70, 80, 90, 100, 120]:
            # FRESH selection for each percent
            await page.click("#Fx")
            await asyncio.sleep(0.3)
            await page.click("#usmash")
            await asyncio.sleep(0.3)
            await page.click("#clean")
            await asyncio.sleep(0.3)

            # Set percent BEFORE clicking hitbox ID
            await page.fill("#percentNumberEdit", str(pct))
            await page.keyboard.press("Enter")
            await asyncio.sleep(0.3)

            # Now click hitbox ID
            await page.click("#id0")
            await asyncio.sleep(0.3)

            # Trigger trajectory calculation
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

                    # Freeze
                    await page.evaluate("""
                        () => {
                            if (window.t && window.t.t1) {
                                window.t.t1.trajFrozen = true;
                            }
                        }
                    """)

            # Get kill info
            kill_info = await page.evaluate("""
                () => {
                    const t1 = window.t && window.t.t1;
                    if (!t1) return 'no t1';

                    return {
                        knockback: t1.knockback,
                        killFrame: t1.killFrame,
                        percent: t1.percent,
                    };
                }
            """)
            kills = kill_info.get('killFrame', -1) >= 0
            print(f"  {pct}%: kills={kills}, killFrame={kill_info.get('killFrame')}, kb={kill_info.get('knockback'):.1f}")

        await browser.close()


if __name__ == "__main__":
    asyncio.run(debug())
