"""Debug trajectory calculation."""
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
        await asyncio.sleep(2)

        # Select Fox as attacker
        print("1. Selecting Fox as attacker...")
        await page.click("#Fx")
        await asyncio.sleep(0.5)

        # Select usmash
        print("2. Selecting usmash...")
        await page.click("#usmash")
        await asyncio.sleep(0.5)

        # Check trajectory
        traj = await page.evaluate("() => document.getElementById('trajLine1')?.getAttribute('d')")
        print(f"   Trajectory after usmash: {traj[:50]}...")

        # Select victim via dropdown
        print("3. Opening victim dropdown and selecting Marth...")
        await page.click("#victim-char")
        await asyncio.sleep(0.3)
        await page.click(".hbcharselect:has-text('Marth')")
        await asyncio.sleep(0.5)

        traj = await page.evaluate("() => document.getElementById('trajLine1')?.getAttribute('d')")
        print(f"   Trajectory after victim: {traj[:50]}...")

        # Set percent
        print("4. Setting percent to 100...")
        await page.fill("#percentNumberEdit", "100")
        await page.keyboard.press("Enter")
        await asyncio.sleep(0.5)

        traj = await page.evaluate("() => document.getElementById('trajLine1')?.getAttribute('d')")
        print(f"   Trajectory after percent: {traj[:50]}...")

        # Maybe we need to click on the canvas/display to trigger calculation?
        print("5. Clicking on display area...")
        await page.click("#trajCanvas")
        await asyncio.sleep(0.5)

        traj = await page.evaluate("() => document.getElementById('trajLine1')?.getAttribute('d')")
        print(f"   Trajectory after canvas click: {traj[:100]}...")

        # Check currentTrajs
        current = await page.evaluate("() => JSON.stringify(window.currentTrajs)")
        print(f"   currentTrajs: {current}")

        # Try moving the mouse over the canvas
        print("6. Moving mouse over canvas...")
        canvas = await page.query_selector("#trajCanvas")
        if canvas:
            box = await canvas.bounding_box()
            if box:
                await page.mouse.move(box['x'] + box['width']/2, box['y'] + box['height']/2)
                await asyncio.sleep(0.3)

        traj = await page.evaluate("() => document.getElementById('trajLine1')?.getAttribute('d')")
        print(f"   Trajectory after mouse move: {traj}")

        # Get storedTrajs
        stored = await page.evaluate("""
            () => {
                if (!window.storedTrajs || !window.storedTrajs[0]) return null;
                const t = window.storedTrajs[0];
                return {
                    keys: Object.keys(t),
                    frozen: t.frozen,
                    endX: t.endX,
                    endY: t.endY,
                };
            }
        """)
        print(f"   storedTrajs[0]: {stored}")

        # Check if there are ANY trajectory calculations
        print("\n=== Checking for trajectory calculations ===")
        calc_check = await page.evaluate("""
            () => {
                const result = {};

                // Check all trajectory-related globals
                result.storedTrajsType = typeof window.storedTrajs;
                result.storedTrajsIsArray = Array.isArray(window.storedTrajs);
                result.storedTrajsLength = window.storedTrajs?.length;

                // Check first traj
                if (window.storedTrajs && window.storedTrajs[0]) {
                    const t = window.storedTrajs[0];
                    result.firstTraj = {
                        allKeys: Object.keys(t),
                    };
                }

                // Check trajectory SVG paths
                const paths = document.querySelectorAll('#trajGroup1 path');
                result.pathCount = paths.length;

                return result;
            }
        """)
        print(f"Calculation check: {calc_check}")

        await browser.close()


if __name__ == "__main__":
    asyncio.run(debug())
