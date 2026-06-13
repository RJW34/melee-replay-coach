"""Debug how trajectories are stored and created."""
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

        # Check initial state of storedTrajs
        initial = await page.evaluate("""
            () => {
                return {
                    storedTrajs_type: typeof storedTrajs,
                    storedTrajs_value: storedTrajs,
                    aT: typeof aT !== 'undefined' ? aT : 'undefined',
                    t_type: typeof t,
                };
            }
        """)
        print(f"Initial state: {initial}")

        # Select Fox
        print("\nSelecting Fox...")
        await page.click("#Fx")
        await asyncio.sleep(0.5)

        # Click usmash
        print("Clicking usmash...")
        await page.click("#usmash")
        await asyncio.sleep(0.5)

        # Click clean - this might trigger trajectory storage
        print("Clicking clean...")
        await page.click("#clean")
        await asyncio.sleep(0.5)

        after_clean = await page.evaluate("""
            () => {
                return {
                    storedTrajs: storedTrajs,
                    aT: aT,
                    t_t1_exists: !!(t && t.t1),
                };
            }
        """)
        print(f"After clean: {after_clean}")

        # The problem might be that we need to add a trajectory first
        # Look for addTrajectory or similar functions
        print("\nLooking for trajectory creation functions...")
        funcs = await page.evaluate("""
            () => {
                const funcs = [];
                for (const key of Object.keys(window)) {
                    const lkey = key.toLowerCase();
                    if (typeof window[key] === 'function' &&
                        (lkey.includes('add') || lkey.includes('new') || lkey.includes('create') || lkey.includes('store'))) {
                        funcs.push(key);
                    }
                }
                return funcs;
            }
        """)
        print(f"Found functions: {funcs}")

        # Look at trajectoryClick - it might create/update trajectories
        print("\nSimulating click on display area...")
        display = await page.query_selector("#display")
        if display:
            box = await display.bounding_box()
            if box:
                # First unfreeze
                await page.evaluate("() => { if(t && t.t1) t.t1.trajFrozen = false; }")
                # Move mouse
                await page.mouse.move(box['x'] + box['width']/2, box['y'] + box['height']/3)
                await asyncio.sleep(0.3)
                # Click to freeze/store
                await page.mouse.click(box['x'] + box['width']/2, box['y'] + box['height']/3)
                await asyncio.sleep(0.3)

        after_click = await page.evaluate("""
            () => {
                return {
                    storedTrajs: storedTrajs,
                    aT: aT,
                    t_t1_trajFrozen: t && t.t1 && t.t1.trajFrozen,
                    t_t1_knockback: t && t.t1 && t.t1.knockback,
                    t_t1_killFrame: t && t.t1 && t.t1.killFrame,
                };
            }
        """)
        print(f"After click on display: {after_click}")

        # Maybe the hitbox needs to be populated differently
        # Check if there's attack data in a different location
        print("\nSearching for attack/hitbox data storage...")
        attack_search = await page.evaluate("""
            () => {
                const result = {};

                // Check common patterns for character data
                for (const key of ['foxData', 'characterData', 'charData', 'attackData', 'moveData', 'hitboxData']) {
                    if (window[key] !== undefined) {
                        result[key] = typeof window[key];
                    }
                }

                // Check if character data is nested under characters
                if (window.characters) {
                    result.characters_type = typeof window.characters;
                    if (typeof window.characters === 'object') {
                        result.characters_keys = Object.keys(window.characters).slice(0, 10);
                    }
                }

                // Check 'c' variable (common for character)
                if (typeof c !== 'undefined') {
                    result.c = typeof c === 'object' ? Object.keys(c).slice(0, 10) : typeof c;
                }

                // Check 'h' variable (hitbox?)
                if (typeof h !== 'undefined') {
                    result.h = typeof h === 'object' ? Object.keys(h).slice(0, 10) : typeof h;
                }

                return result;
            }
        """)
        print(f"Attack search: {attack_search}")

        # Check if clicking clean directly sets some global
        print("\nLooking at what 'clean' click does...")
        await page.click("#clean")
        await asyncio.sleep(0.3)

        # Check if curHitbox is set via a different path
        hitbox_check = await page.evaluate("""
            () => {
                const t1 = t && t.t1;
                if (!t1) return 'no t1';

                // Check all properties that might hold hitbox data
                const hitboxRelated = {};
                for (const key of Object.keys(t1)) {
                    if (key.toLowerCase().includes('hitbox') ||
                        key.toLowerCase().includes('attack') ||
                        key.toLowerCase().includes('damage') ||
                        key.toLowerCase().includes('kb')) {
                        hitboxRelated[key] = t1[key];
                    }
                }
                return hitboxRelated;
            }
        """)
        print(f"Hitbox-related t1 props: {hitbox_check}")

        await browser.close()


if __name__ == "__main__":
    asyncio.run(debug())
