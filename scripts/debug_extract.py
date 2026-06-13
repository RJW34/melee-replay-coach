"""Debug result extraction."""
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

        # Setup
        print("\n1. Setting up Fox usmash clean vs Fox at 100%...")
        await page.click("#Fx")
        await asyncio.sleep(0.5)
        await page.click("#usmash")
        await asyncio.sleep(0.5)
        await page.click("#clean")
        await asyncio.sleep(0.5)
        await page.fill("#percentNumberEdit", "100")
        await page.keyboard.press("Enter")
        await asyncio.sleep(0.5)

        # Check initial state of t.t1
        print("\n2. Initial t.t1 state:")
        t1_before = await page.evaluate("""
            () => {
                if (!window.t || !window.t.t1) return 'no t.t1';
                const t1 = window.t.t1;
                return {
                    trajFrozen: t1.trajFrozen,
                    knockback: t1.knockback,
                    hitstun: t1.hitstun,
                    killFrame: t1.killFrame,
                    grounded: t1.grounded,
                };
            }
        """)
        print(f"   {t1_before}")

        # Unfreeze trajectory
        print("\n3. Unfreezing trajectory...")
        await page.evaluate("""
            () => {
                if (window.t && window.t.t1) {
                    window.t.t1.trajFrozen = false;
                }
            }
        """)

        # Move mouse to trigger calculation
        print("4. Moving mouse to trigger calculation...")
        display = await page.query_selector("#display")
        box = await display.bounding_box()
        if box:
            await page.mouse.move(box['x'] + box['width']/2, box['y'] + box['height']/3)
            await asyncio.sleep(0.5)

        # Check state after mouse move
        print("\n5. t.t1 after mouse move:")
        t1_after = await page.evaluate("""
            () => {
                if (!window.t || !window.t.t1) return 'no t.t1';
                const t1 = window.t.t1;
                return {
                    trajFrozen: t1.trajFrozen,
                    knockback: t1.knockback,
                    hitstun: t1.hitstun,
                    killFrame: t1.killFrame,
                    grounded: t1.grounded,
                    percent: t1.percent,
                    character: t1.character,
                    curHitbox: Object.keys(t1.curHitbox || {}).length,
                };
            }
        """)
        print(f"   {t1_after}")

        # Check trajectory path
        traj = await page.evaluate("() => document.getElementById('trajLine1')?.getAttribute('d')")
        print(f"\n6. Trajectory path: {traj}")

        # Maybe we need to look at the actual position data
        print("\n7. Looking at trajectory end position...")
        pos = await page.evaluate("""
            () => {
                const t1 = window.t?.t1;
                if (!t1) return 'no t1';

                // Get all trajectory-related position data
                return {
                    mouseXMelee: t1.mouseXMelee,
                    mouseYMelee: t1.mouseYMelee,
                    mouseXMeleeF: t1.mouseXMeleeF,
                    mouseYMeleeF: t1.mouseYMeleeF,
                    tFrames: t1.tFrames,
                    lastDisplay: t1.lastDisplay,
                };
            }
        """)
        print(f"   {pos}")

        # It might be that the calculation happens but killFrame needs the actual position
        # Let's try clicking the display to freeze the trajectory at maximum point
        print("\n8. Trying to find the trajectory end point...")

        # Click to freeze at current position
        if box:
            # Move to various positions to find the trajectory end
            for offset_y in [0.2, 0.3, 0.4, 0.1]:
                await page.evaluate("() => { if(t.t1) t.t1.trajFrozen = false; }")
                await page.mouse.move(box['x'] + box['width']/2, box['y'] + box['height']*offset_y)
                await asyncio.sleep(0.2)

                state = await page.evaluate("""
                    () => {
                        const t1 = window.t?.t1;
                        return {
                            mouseY: t1?.mouseYMelee,
                            killFrame: t1?.killFrame,
                        };
                    }
                """)
                print(f"   offset_y={offset_y}: {state}")

        await browser.close()


if __name__ == "__main__":
    asyncio.run(debug())
