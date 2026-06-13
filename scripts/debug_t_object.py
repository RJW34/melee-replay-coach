"""Debug the 't' object which seems to hold trajectory data."""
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

        # Get the 't' object structure
        print("\n=== Exploring 't' object ===")
        t_obj = await page.evaluate("""
            () => {
                if (typeof t === 'undefined') return 't undefined';
                if (!t.t1) return 't.t1 undefined';

                const t1 = t.t1;
                const result = {
                    keys: Object.keys(t1),
                    values: {}
                };

                for (const key of Object.keys(t1).slice(0, 30)) {
                    const val = t1[key];
                    if (typeof val === 'object' && val !== null) {
                        result.values[key] = {type: 'object', keys: Object.keys(val).slice(0, 5)};
                    } else {
                        result.values[key] = val;
                    }
                }

                return result;
            }
        """)
        print(f"t.t1 structure: {t_obj}")

        # Get key values from t.t1
        print("\n=== Key t.t1 values ===")
        key_vals = await page.evaluate("""
            () => {
                const t1 = t?.t1;
                if (!t1) return null;
                return {
                    trajFrozen: t1.trajFrozen,
                    attackData: t1.attackData,
                    charData: t1.charData,
                    knockback: t1.knockback,
                    launchAngle: t1.launchAngle,
                    hitstun: t1.hitstun,
                    endX: t1.endX,
                    endY: t1.endY,
                    kills: t1.kills,
                    killFrame: t1.killFrame,
                    killDirection: t1.killDirection,
                };
            }
        """)
        print(f"Key values: {key_vals}")

        # Check if there's attack/hitbox data
        print("\n=== Attack data ===")
        attack_data = await page.evaluate("""
            () => {
                const t1 = t?.t1;
                if (!t1 || !t1.attackData) return 'no attack data';
                return {
                    type: typeof t1.attackData,
                    keys: Object.keys(t1.attackData).slice(0, 20),
                };
            }
        """)
        print(f"Attack data: {attack_data}")

        # The trajectory might need the character/victim to be set via t.t1
        print("\n=== Checking victim char ===")
        char_data = await page.evaluate("""
            () => {
                const t1 = t?.t1;
                if (!t1) return 'no t1';
                return {
                    victimCharName: t1.victimCharName,
                    attackerCharName: t1.attackerCharName,
                    char: t1.char,
                    victim: t1.victim,
                };
            }
        """)
        print(f"Char data: {char_data}")

        # The trajectory data might be calculated on-demand
        # Check what happens if we access trajectory-related properties
        print("\n=== Try triggering trajectory calculation ===")

        # The page might calculate trajectory when mouse moves over display
        display = await page.query_selector("#display")
        box = await display.bounding_box()

        if box:
            # Move mouse to center
            await page.mouse.move(box['x'] + box['width']/2, box['y'] + box['height']/2)
            await asyncio.sleep(0.3)

            # Now check t.t1 again
            after_mouse = await page.evaluate("""
                () => {
                    const t1 = t?.t1;
                    if (!t1) return null;
                    return {
                        endX: t1.endX,
                        endY: t1.endY,
                        trajFrozen: t1.trajFrozen,
                    };
                }
            """)
            print(f"After mouse move: {after_mouse}")

        # Try unfreezing trajectory
        print("\n=== Trying to unfreeze trajectory ===")
        await page.evaluate("""
            () => {
                if (t && t.t1) {
                    t.t1.trajFrozen = false;
                }
            }
        """)

        # Move mouse again
        if box:
            await page.mouse.move(box['x'] + box['width']/2, box['y'] + 50)
            await asyncio.sleep(0.5)

            traj = await page.evaluate("() => document.getElementById('trajLine1')?.getAttribute('d')")
            print(f"Trajectory after unfreeze + mouse move: {traj}")

        await browser.close()


if __name__ == "__main__":
    asyncio.run(debug())
