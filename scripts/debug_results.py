"""Debug script to understand result extraction."""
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
        print("Selecting Fox...")
        await page.click("#Fx")
        await asyncio.sleep(0.5)

        # Select usmash
        print("Selecting usmash...")
        await page.click("#usmash")
        await asyncio.sleep(0.5)

        # Click on victim-char to open dropdown
        print("Selecting Marth as victim...")
        await page.click("#victim-char")
        await asyncio.sleep(0.3)

        # Find Marth in dropdown
        await page.click(".hbcharselect:has-text('Marth')")
        await asyncio.sleep(0.5)

        # Set percent to 100
        print("Setting percent to 100...")
        await page.fill("#percentNumberEdit", "100")
        await page.press("#percentNumberEdit", "Enter")
        await asyncio.sleep(0.5)

        # Now examine the trajectory data
        print("\n=== Examining page state ===")

        # Get trajectory path
        traj_path = await page.evaluate("""
            () => {
                const trajLine = document.getElementById('trajLine1');
                return trajLine ? trajLine.getAttribute('d') : 'not found';
            }
        """)
        print(f"Trajectory path: {traj_path}")

        # Check for storedTrajs
        stored_trajs = await page.evaluate("""
            () => {
                if (!window.storedTrajs || !window.storedTrajs[0]) return null;
                return JSON.stringify(window.storedTrajs[0], null, 2);
            }
        """)
        print(f"\nstoredTrajs[0]: {stored_trajs}")

        # Get blastzones
        bz = await page.evaluate("""
            () => ({
                top: window.bzTop,
                bottom: window.bzBottom,
                left: window.bzLeft,
                right: window.bzRight,
                activeStage: window.activeStage,
            })
        """)
        print(f"\nBlastzones: {bz}")

        # Check visibility of knockdown/grounded boxes
        boxes = await page.evaluate("""
            () => ({
                knockdown: document.getElementById('knockdownBox')?.style.display,
                grounded: document.getElementById('groundedBox')?.style.display,
            })
        """)
        print(f"\nBoxes visibility: {boxes}")

        # Parse the trajectory to understand coordinates
        if traj_path and traj_path != "not found":
            parts = traj_path.replace("M", "").replace("L", " ").split()
            coords = []
            for i in range(0, len(parts) - 1, 2):
                try:
                    x = float(parts[i])
                    y = float(parts[i + 1])
                    coords.append((x, y))
                except:
                    pass

            print(f"\nTrajectory has {len(coords)} points")
            if coords:
                print(f"  Start: {coords[0]}")
                print(f"  End: {coords[-1]}")

                # Check if trajectory exceeds blastzones
                # SVG coordinates: center at ~(2290, 2050)
                # Need to understand the scale
                final_x, final_y = coords[-1]
                svg_center_x = 2290
                svg_center_y = 2050

                # The SVG is 4580x3188
                # Top blastzone is 200, bottom is -108.8
                # Let's figure out the scale

                # Look at the SVG viewBox
                svg_info = await page.evaluate("""
                    () => {
                        const svg = document.getElementById('trajectory');
                        return {
                            viewBox: svg?.getAttribute('viewBox'),
                            width: svg?.getAttribute('width'),
                            height: svg?.getAttribute('height'),
                        };
                    }
                """)
                print(f"\nSVG info: {svg_info}")

        # Try at even higher percent
        print("\n=== Testing at 150% ===")
        await page.fill("#percentNumberEdit", "150")
        await page.press("#percentNumberEdit", "Enter")
        await asyncio.sleep(0.5)

        traj_path_150 = await page.evaluate("""
            () => {
                const trajLine = document.getElementById('trajLine1');
                return trajLine ? trajLine.getAttribute('d') : 'not found';
            }
        """)
        print(f"Trajectory at 150%: {traj_path_150[:200]}...")

        boxes_150 = await page.evaluate("""
            () => ({
                knockdown: document.getElementById('knockdownBox')?.style.display,
                grounded: document.getElementById('groundedBox')?.style.display,
            })
        """)
        print(f"Boxes at 150%: {boxes_150}")

        await browser.close()


if __name__ == "__main__":
    asyncio.run(debug())
