"""Debug sub-attack/hitbox selection."""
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

        # Click on usmash to expand
        print("2. Clicking usmash to expand...")
        await page.click("#usmash")
        await asyncio.sleep(0.5)

        # Check subattacks
        subattacks = await page.evaluate("""
            () => {
                const subs = document.querySelectorAll('.subattack.usmash');
                return Array.from(subs).map(s => ({
                    id: s.id,
                    className: s.className,
                    text: s.textContent,
                    visible: s.style.display !== 'none',
                }));
            }
        """)
        print(f"Subattacks for usmash: {subattacks}")

        # Click on 'clean' subattack
        print("\n3. Clicking 'clean' subattack...")
        await page.click("#clean")
        await asyncio.sleep(0.5)

        # Check trajectory now
        traj = await page.evaluate("() => document.getElementById('trajLine1')?.getAttribute('d')")
        print(f"Trajectory after clean: {traj}")

        # Check storedTrajs
        stored = await page.evaluate("""
            () => {
                if (!window.storedTrajs || !window.storedTrajs[0]) return null;
                const t = window.storedTrajs[0];
                return {
                    frozen: t.frozen,
                    trajPoints: t.trajPoints,
                    endX: t.endX,
                    endY: t.endY,
                };
            }
        """)
        print(f"storedTrajs[0]: {stored}")

        # Set percent to 100
        print("\n4. Setting percent to 100...")
        await page.fill("#percentNumberEdit", "100")
        await page.keyboard.press("Enter")
        await asyncio.sleep(0.5)

        traj = await page.evaluate("() => document.getElementById('trajLine1')?.getAttribute('d')")
        print(f"Trajectory at 100%: {traj[:200] if len(traj) > 200 else traj}")

        # Check blastzones vs trajectory endpoint
        bz = await page.evaluate("""
            () => ({
                top: window.bzTop,
                bottom: window.bzBottom,
                left: window.bzLeft,
                right: window.bzRight,
            })
        """)
        print(f"Blastzones: {bz}")

        # Parse trajectory endpoint
        if traj and len(traj) > 20:
            parts = traj.replace("M", "").replace("L", " ").split()
            coords = []
            for i in range(0, len(parts) - 1, 2):
                try:
                    x = float(parts[i])
                    y = float(parts[i + 1])
                    coords.append((x, y))
                except:
                    pass

            if coords:
                print(f"Trajectory has {len(coords)} points")
                print(f"  Start: {coords[0]}")
                print(f"  End: {coords[-1]}")

                # SVG center is 2290, 2050
                # Y decreases upward, so if endY < ~some value, it's a kill
                final_x, final_y = coords[-1]
                svg_center_y = 2050

                # The SVG seems to map game coordinates
                # Top blastzone is 200, which in SVG Y would be around 2050 - 200*scale
                # Let's estimate: if final_y is significantly above start, likely a kill

                print(f"\n  Delta from center: x={final_x - 2290:.1f}, y={svg_center_y - final_y:.1f}")

        await browser.close()


if __name__ == "__main__":
    asyncio.run(debug())
