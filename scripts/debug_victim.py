"""Debug victim selection and verify kill percents."""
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

        # Check what victim is set by default
        victim_default = await page.evaluate("""
            () => {
                const t1 = window.t && window.t.t1;
                return {
                    character: t1?.character,
                    victimName: document.getElementById('victim-char-name')?.textContent,
                };
            }
        """)
        print(f"\nDefault victim: {victim_default}")

        # Set up Fox vs Fox at 100%
        print("\nSetting up Fox usmash clean vs Fox at various %...")
        await page.click("#Fx")
        await asyncio.sleep(0.3)

        # Check if victim needs to be selected separately
        await page.click("#usmash")
        await asyncio.sleep(0.3)
        await page.click("#clean")
        await asyncio.sleep(0.3)

        for pct in [50, 60, 70, 75, 80, 85, 90]:
            await page.fill("#percentNumberEdit", str(pct))
            await page.keyboard.press("Enter")
            await asyncio.sleep(0.2)
            await page.click("#id0")
            await asyncio.sleep(0.3)

            result = await page.evaluate("""
                () => {
                    const t1 = window.t && window.t.t1;
                    return {
                        knockback: t1?.knockback,
                        killFrame: t1?.killFrame,
                        percent: t1?.percent,
                        character: t1?.character,
                    };
                }
            """)
            kills = result.get('killFrame', -1) > 1 or (result.get('killFrame') == 1 and result.get('knockback', 0) > 200)
            print(f"  {pct}%: kills={kills}, killFrame={result.get('killFrame')}, kb={result.get('knockback', 0):.1f}, victim={result.get('character')}")

        # Try selecting a different victim (Marth)
        print("\n\nNow testing Fox usmash clean vs MARTH...")
        # Click victim dropdown
        await page.click("#victim-char")
        await asyncio.sleep(0.3)

        # Find Marth in the dropdown
        items = await page.query_selector_all(".hbcharselect")
        for item in items:
            text = await item.text_content()
            if text and "Marth" in text:
                await item.click()
                await asyncio.sleep(0.3)
                break

        # Re-click id0 to update calculations
        await page.click("#id0")
        await asyncio.sleep(0.3)

        for pct in [60, 65, 70, 72, 75, 80, 85]:
            await page.fill("#percentNumberEdit", str(pct))
            await page.keyboard.press("Enter")
            await asyncio.sleep(0.2)
            await page.click("#id0")
            await asyncio.sleep(0.3)

            result = await page.evaluate("""
                () => {
                    const t1 = window.t && window.t.t1;
                    return {
                        knockback: t1?.knockback,
                        killFrame: t1?.killFrame,
                        percent: t1?.percent,
                        character: t1?.character,
                    };
                }
            """)
            kills = result.get('killFrame', -1) > 1 or (result.get('killFrame') == 1 and result.get('knockback', 0) > 200)
            print(f"  {pct}%: kills={kills}, killFrame={result.get('killFrame')}, kb={result.get('knockback', 0):.1f}, victim={result.get('character')}")

        await browser.close()


if __name__ == "__main__":
    asyncio.run(debug())
