"""Debug draw trajectory."""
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

        # Set everything up
        print("Setting up: Fox usmash clean vs Fox at 100%...")
        await page.click("#Fx")
        await asyncio.sleep(0.5)
        await page.click("#usmash")
        await asyncio.sleep(0.5)
        await page.click("#clean")
        await asyncio.sleep(0.5)
        await page.fill("#percentNumberEdit", "100")
        await page.keyboard.press("Enter")
        await asyncio.sleep(0.5)

        # Try calling drawTrajectory
        print("\n=== Trying to call drawTrajectory ===")
        result = await page.evaluate("""
            () => {
                try {
                    if (typeof drawTrajectory === 'function') {
                        drawTrajectory(0);  // 0 is trajectory index
                        return 'called drawTrajectory(0)';
                    }
                    return 'drawTrajectory not found';
                } catch(e) {
                    return 'error: ' + e.message;
                }
            }
        """)
        print(f"drawTrajectory result: {result}")

        await asyncio.sleep(0.5)

        traj = await page.evaluate("() => document.getElementById('trajLine1')?.getAttribute('d')")
        print(f"Trajectory after drawTrajectory: {traj}")

        # Check if storedTrajs[0] has data now
        stored = await page.evaluate("""
            () => {
                if (!window.storedTrajs) return 'storedTrajs undefined';
                if (typeof window.storedTrajs === 'number') {
                    return 'storedTrajs is a number: ' + window.storedTrajs;
                }
                if (!window.storedTrajs[0]) return 'storedTrajs[0] undefined';
                return JSON.stringify(window.storedTrajs[0], null, 2).slice(0, 500);
            }
        """)
        print(f"\nstoredTrajs: {stored}")

        # Check what aT contains (attack data?)
        at = await page.evaluate("""
            () => {
                if (typeof aT === 'undefined') return 'aT undefined';
                if (typeof aT === 'number') return 'aT is number: ' + aT;
                return JSON.stringify(aT, null, 2).slice(0, 500);
            }
        """)
        print(f"\naT: {at}")

        # Look at what the current attack selection provides
        print("\n=== Checking current attack data ===")
        attack_data = await page.evaluate("""
            () => {
                // The page uses 'aT' for attacker and stores trajectories
                const result = {};

                // Check what vars control the calculation
                result.aT = window.aT;
                result.charging = window.charging;
                result.activeStage = window.activeStage;

                // Check if there's attack-specific data
                result.currentAttack = document.querySelector('.subattackhighlight')?.id;
                result.currentChar = document.querySelector('.characterhighlight')?.id;

                return result;
            }
        """)
        print(f"Attack data: {attack_data}")

        # Try trajectoryClick to see if that triggers calculation
        print("\n=== Trying trajectoryClick ===")
        try:
            await page.evaluate("""
                () => {
                    if (typeof trajectoryClick === 'function') {
                        trajectoryClick({clientX: 600, clientY: 400});
                    }
                }
            """)
        except:
            pass

        await asyncio.sleep(0.5)
        traj = await page.evaluate("() => document.getElementById('trajLine1')?.getAttribute('d')")
        print(f"Trajectory after trajectoryClick: {traj}")

        # It seems the issue is that storedTrajs is just a number (count)
        # The actual trajectory data might be elsewhere
        print("\n=== Looking for trajectory data elsewhere ===")
        other = await page.evaluate("""
            () => {
                const result = {};
                for (const key of ['t', 'i', 'trajData', 'currentTraj', 'trajInfo']) {
                    if (window[key] !== undefined) {
                        const val = window[key];
                        result[key] = {
                            type: typeof val,
                            value: typeof val === 'object' ? JSON.stringify(val).slice(0, 100) : val
                        };
                    }
                }
                return result;
            }
        """)
        print(f"Other vars: {other}")

        await browser.close()


if __name__ == "__main__":
    asyncio.run(debug())
