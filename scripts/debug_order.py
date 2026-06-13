"""Debug the correct order of operations for getting killFrame."""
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

        print("\n=== Order Test 1: Percent BEFORE id0 ===")
        print("Select Fox, set 100%, click usmash, click clean, click id0")

        await page.click("#Fx")
        await asyncio.sleep(0.3)
        await page.fill("#percentNumberEdit", "100")
        await page.keyboard.press("Enter")
        await asyncio.sleep(0.3)
        await page.click("#usmash")
        await asyncio.sleep(0.3)
        await page.click("#clean")
        await asyncio.sleep(0.3)
        await page.click("#id0")
        await asyncio.sleep(0.3)

        result1 = await page.evaluate("""
            () => {
                const t1 = window.t && window.t.t1;
                return {knockback: t1?.knockback, killFrame: t1?.killFrame, percent: t1?.percent};
            }
        """)
        print(f"Result: {result1}")

        print("\n=== Order Test 2: Percent AFTER id0 ===")
        print("Reload page, Select Fox, click usmash, click clean, click id0, THEN set 100%")

        await page.reload()
        await page.wait_for_load_state("networkidle")
        await asyncio.sleep(2)

        await page.click("#Fx")
        await asyncio.sleep(0.3)
        await page.click("#usmash")
        await asyncio.sleep(0.3)
        await page.click("#clean")
        await asyncio.sleep(0.3)
        await page.click("#id0")
        await asyncio.sleep(0.3)

        result2a = await page.evaluate("""
            () => {
                const t1 = window.t && window.t.t1;
                return {knockback: t1?.knockback, killFrame: t1?.killFrame, percent: t1?.percent};
            }
        """)
        print(f"Before setting percent: {result2a}")

        await page.fill("#percentNumberEdit", "100")
        await page.keyboard.press("Enter")
        await asyncio.sleep(0.3)

        result2b = await page.evaluate("""
            () => {
                const t1 = window.t && window.t.t1;
                return {knockback: t1?.knockback, killFrame: t1?.killFrame, percent: t1?.percent};
            }
        """)
        print(f"After setting 100%: {result2b}")

        print("\n=== Order Test 3: Re-click id0 after percent change ===")
        print("After setting percent, click id0 again")

        await page.click("#id0")
        await asyncio.sleep(0.3)

        result3 = await page.evaluate("""
            () => {
                const t1 = window.t && window.t.t1;
                return {knockback: t1?.knockback, killFrame: t1?.killFrame, percent: t1?.percent};
            }
        """)
        print(f"After re-clicking id0: {result3}")

        print("\n=== Order Test 4: Different percents ===")
        for pct in [50, 70, 80]:
            await page.fill("#percentNumberEdit", str(pct))
            await page.keyboard.press("Enter")
            await asyncio.sleep(0.2)
            await page.click("#id0")
            await asyncio.sleep(0.3)

            result = await page.evaluate("""
                () => {
                    const t1 = window.t && window.t.t1;
                    return {knockback: t1?.knockback, killFrame: t1?.killFrame, percent: t1?.percent};
                }
            """)
            kills = result.get('killFrame', -1) > 1
            print(f"  {pct}%: kills={kills}, killFrame={result.get('killFrame')}, kb={result.get('knockback', 0):.1f}")

        await browser.close()


if __name__ == "__main__":
    asyncio.run(debug())
