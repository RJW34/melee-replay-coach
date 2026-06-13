"""Debug the full calculation flow."""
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

        # Check initial state
        print("\n=== Initial state ===")
        initial = await page.evaluate("""
            () => ({
                victim: document.getElementById('victimcharname')?.textContent,
                attacker: 'none selected',
                storedTrajs: typeof window.storedTrajs,
                trajLine: document.getElementById('trajLine1')?.getAttribute('d'),
            })
        """)
        print(f"Initial: {initial}")

        # 1. Select Fox as attacker
        print("\n=== Step 1: Select Fox as attacker ===")
        await page.click("#Fx")
        await asyncio.sleep(1)

        state1 = await page.evaluate("""
            () => ({
                foxClass: document.getElementById('Fx')?.className,
                trajLine: document.getElementById('trajLine1')?.getAttribute('d'),
            })
        """)
        print(f"After Fox selection: {state1}")

        # 2. Select usmash and then 'clean' hitbox
        print("\n=== Step 2: Select usmash -> clean ===")
        await page.click("#usmash")
        await asyncio.sleep(0.5)
        await page.click("#clean")
        await asyncio.sleep(1)

        state2 = await page.evaluate("""
            () => ({
                usmashClass: document.getElementById('usmash')?.className,
                cleanClass: document.getElementById('clean')?.className,
                trajLine: document.getElementById('trajLine1')?.getAttribute('d'),
                damage: document.getElementById('newDamageEdit')?.textContent,
            })
        """)
        print(f"After clean selection: {state2}")

        # 3. Verify victim is Fox (default)
        print("\n=== Step 3: Check victim ===")
        victim = await page.evaluate("""
            () => document.getElementById('victimcharname')?.textContent
        """)
        print(f"Current victim: {victim}")

        # 4. Now see if we need to trigger calculation
        # The storedTrajs might need to be populated by mouse interaction
        print("\n=== Step 4: Check if mouse interaction needed ===")

        # Get display bounds
        display = await page.query_selector("#display")
        box = await display.bounding_box()
        print(f"Display bounding box: {box}")

        # Move mouse to center of display
        if box:
            center_x = box['x'] + box['width'] / 2
            center_y = box['y'] + box['height'] / 2
            print(f"Moving mouse to: ({center_x}, {center_y})")
            await page.mouse.move(center_x, center_y)
            await asyncio.sleep(0.5)

        state4 = await page.evaluate("""
            () => ({
                trajLine: document.getElementById('trajLine1')?.getAttribute('d'),
                storedTrajs0: window.storedTrajs?.[0] ? 'has data' : 'empty',
            })
        """)
        print(f"After mouse move: {state4}")

        # 5. Try clicking on display to trigger calculation
        print("\n=== Step 5: Force click on trajectory SVG ===")
        try:
            await page.click("#trajectory", timeout=5000, force=True)
            await asyncio.sleep(0.5)
        except:
            print("Click failed, trying evaluate")

        # Try triggering calculation via JS
        print("\n=== Step 6: Try triggering calculation via JS ===")
        await page.evaluate("""
            () => {
                // Check if there's a recalculate function
                if (typeof calculateTrajectory === 'function') {
                    calculateTrajectory();
                    return 'called calculateTrajectory';
                }
                if (typeof recalculate === 'function') {
                    recalculate();
                    return 'called recalculate';
                }
                return 'no calc function found';
            }
        """)

        # Check global functions
        funcs = await page.evaluate("""
            () => {
                const calcFuncs = [];
                for (const key of Object.keys(window)) {
                    if (typeof window[key] === 'function' &&
                        (key.toLowerCase().includes('calc') ||
                         key.toLowerCase().includes('traj') ||
                         key.toLowerCase().includes('update'))) {
                        calcFuncs.push(key);
                    }
                }
                return calcFuncs;
            }
        """)
        print(f"Calculation-related functions: {funcs}")

        # Final check
        print("\n=== Final state ===")
        final = await page.evaluate("""
            () => {
                const trajLine = document.getElementById('trajLine1');
                const path = trajLine?.getAttribute('d') || '';
                return {
                    trajPath: path,
                    trajPathLength: path.length,
                    storedTrajs: window.storedTrajs ? JSON.stringify(window.storedTrajs).slice(0, 200) : 'undefined',
                };
            }
        """)
        print(f"Final: {final}")

        await browser.close()


if __name__ == "__main__":
    asyncio.run(debug())
