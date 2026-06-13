"""Debug hitbox data population."""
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

        # Select Fox as attacker
        print("Selecting Fox...")
        await page.click("#Fx")
        await asyncio.sleep(0.5)

        # Click usmash
        print("Clicking usmash...")
        await page.click("#usmash")
        await asyncio.sleep(0.5)

        # Check curHitbox
        hitbox1 = await page.evaluate("""
            () => {
                const t1 = window.t && window.t.t1;
                if (!t1) return 'no t1';
                return {
                    curHitboxKeys: Object.keys(t1.curHitbox || {}),
                    curHitboxLen: Object.keys(t1.curHitbox || {}).length,
                };
            }
        """)
        print(f"After usmash click: {hitbox1}")

        # Click 'clean' subattack
        print("Clicking clean...")
        await page.click("#clean")
        await asyncio.sleep(0.5)

        hitbox2 = await page.evaluate("""
            () => {
                const t1 = window.t && window.t.t1;
                if (!t1) return 'no t1';
                const hb = t1.curHitbox || {};
                return {
                    curHitboxKeys: Object.keys(hb),
                    curHitboxLen: Object.keys(hb).length,
                    damage: hb.damage,
                    kbg: hb.kbg,
                    bkb: hb.bkb,
                    angle: hb.angle,
                };
            }
        """)
        print(f"After clean click: {hitbox2}")

        # Set percent
        print("Setting percent to 100...")
        await page.fill("#percentNumberEdit", "100")
        await page.keyboard.press("Enter")
        await asyncio.sleep(0.5)

        # Check knockback calculation
        kb_data = await page.evaluate("""
            () => {
                const t1 = window.t && window.t.t1;
                if (!t1) return 'no t1';
                return {
                    knockback: t1.knockback,
                    hitstun: t1.hitstun,
                    percent: t1.percent,
                    curHitboxLen: Object.keys(t1.curHitbox || {}).length,
                };
            }
        """)
        print(f"After percent set: {kb_data}")

        # The knockback might be calculated on-demand when we request it
        # Check if there's a calculate function
        calc_funcs = await page.evaluate("""
            () => {
                const funcs = [];
                for (const key of Object.keys(window)) {
                    if (typeof window[key] === 'function' &&
                        (key.toLowerCase().includes('calc') ||
                         key.toLowerCase().includes('knock') ||
                         key.toLowerCase().includes('traj'))) {
                        funcs.push(key);
                    }
                }
                return funcs;
            }
        """)
        print(f"\nRelevant functions: {calc_funcs}")

        # Check if there's updateTraj or similar
        print("\nLooking for trajectory update functions...")
        traj_funcs = await page.evaluate("""
            () => {
                const funcs = [];
                for (const key of Object.keys(window)) {
                    if (typeof window[key] === 'function' &&
                        key.toLowerCase().includes('traj')) {
                        funcs.push(key);
                    }
                }
                return funcs;
            }
        """)
        print(f"Trajectory functions: {traj_funcs}")

        # Try calling updateTraj if it exists
        print("\nTrying to call updateTraj(0)...")
        result = await page.evaluate("""
            () => {
                try {
                    if (typeof updateTraj === 'function') {
                        updateTraj(0);
                        const t1 = window.t && window.t.t1;
                        return {
                            called: 'updateTraj(0)',
                            knockback: t1 && t1.knockback,
                            hitstun: t1 && t1.hitstun,
                        };
                    }
                    return 'updateTraj not found';
                } catch(e) {
                    return 'error: ' + e.message;
                }
            }
        """)
        print(f"Result: {result}")

        # Check if there's a specific way KB is calculated
        print("\nLooking at t.t1 properties more carefully...")
        t1_props = await page.evaluate("""
            () => {
                const t1 = window.t && window.t.t1;
                if (!t1) return 'no t1';

                // Get all numeric and important props
                const result = {};
                for (const key of Object.keys(t1)) {
                    const val = t1[key];
                    if (typeof val === 'number' || typeof val === 'boolean') {
                        result[key] = val;
                    } else if (typeof val === 'string' && val.length < 50) {
                        result[key] = val;
                    }
                }
                return result;
            }
        """)
        print(f"t.t1 props: {t1_props}")

        await browser.close()


if __name__ == "__main__":
    asyncio.run(debug())
