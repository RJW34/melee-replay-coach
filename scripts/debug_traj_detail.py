"""Debug trajectory calculation in detail."""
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

        # Setup: Fox usmash clean at 100%
        print("\n1. Selecting Fox...")
        await page.click("#Fx")
        await asyncio.sleep(0.5)

        print("2. Setting percent to 100...")
        await page.fill("#percentNumberEdit", "100")
        await page.keyboard.press("Enter")
        await asyncio.sleep(0.3)

        print("3. Clicking usmash...")
        await page.click("#usmash")
        await asyncio.sleep(0.5)

        print("4. Clicking clean...")
        await page.click("#clean")
        await asyncio.sleep(0.5)

        print("5. Clicking id0...")
        await page.click("#id0")
        await asyncio.sleep(0.5)

        # Check initial state
        state1 = await page.evaluate("""
            () => {
                const t1 = window.t && window.t.t1;
                if (!t1) return {error: 'no t1'};
                return {
                    trajFrozen: t1.trajFrozen,
                    knockback: t1.knockback,
                    killFrame: t1.killFrame,
                    percent: t1.percent,
                    curHitbox_len: Object.keys(t1.curHitbox || {}).length,
                };
            }
        """)
        print(f"\n6. State after clicking id0: {state1}")

        # Check trajectory path before mouse move
        traj_before = await page.evaluate("() => document.getElementById('trajLine1')?.getAttribute('d')")
        print(f"\n7. Trajectory path before mouse: {traj_before}")

        # Unfreeze trajectory
        print("\n8. Unfreezing trajectory...")
        await page.evaluate("""
            () => {
                if (window.t && window.t.t1) {
                    window.t.t1.trajFrozen = false;
                }
            }
        """)

        # Get display bounds
        display = await page.query_selector("#display")
        if display:
            box = await display.bounding_box()
            print(f"9. Display box: {box}")

            if box:
                # Try multiple positions
                positions = [
                    ('center', box['x'] + box['width']/2, box['y'] + box['height']/2),
                    ('top-third', box['x'] + box['width']/2, box['y'] + box['height']/3),
                    ('quarter', box['x'] + box['width']/2, box['y'] + box['height']/4),
                ]

                for name, x, y in positions:
                    # Reset trajFrozen
                    await page.evaluate("() => { if(t && t.t1) t.t1.trajFrozen = false; }")
                    await page.mouse.move(x, y)
                    await asyncio.sleep(0.3)

                    state = await page.evaluate("""
                        () => {
                            const t1 = window.t && window.t.t1;
                            return {
                                trajFrozen: t1?.trajFrozen,
                                killFrame: t1?.killFrame,
                                mouseYMelee: t1?.mouseYMelee,
                            };
                        }
                    """)
                    print(f"   Position {name} (y={y:.0f}): {state}")

        # Check trajectory path after mouse moves
        traj_after = await page.evaluate("() => document.getElementById('trajLine1')?.getAttribute('d')")
        print(f"\n10. Trajectory path after mouse: {traj_after}")

        # The problem might be that killFrame is calculated somewhere else
        # Let's check what the actual trajectory endpoint is
        print("\n11. Checking trajectory endpoint calculation...")
        endpoint = await page.evaluate("""
            () => {
                const t1 = window.t && window.t.t1;
                if (!t1) return 'no t1';

                // Check if there are position arrays
                return {
                    tFrames: t1.tFrames,
                    endX: t1.endX,
                    endY: t1.endY,
                    lastDisplay: t1.lastDisplay,
                };
            }
        """)
        print(f"Endpoint data: {endpoint}")

        await browser.close()


if __name__ == "__main__":
    asyncio.run(debug())
