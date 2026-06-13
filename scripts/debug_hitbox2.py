"""Debug how hitbox data gets loaded."""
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

        # Check what global variables hold hitbox data
        print("\nLooking for hitbox-related globals...")
        hitbox_globals = await page.evaluate("""
            () => {
                const found = {};
                for (const key of Object.keys(window)) {
                    const lkey = key.toLowerCase();
                    if (lkey.includes('hitbox') || lkey.includes('attack') ||
                        lkey === 'a' || lkey === 'at' || lkey === 'hb') {
                        const val = window[key];
                        if (typeof val === 'object' && val !== null) {
                            found[key] = Object.keys(val).slice(0, 10);
                        } else if (typeof val !== 'function') {
                            found[key] = typeof val + ': ' + String(val).slice(0, 50);
                        }
                    }
                }
                return found;
            }
        """)
        print(f"Hitbox globals: {hitbox_globals}")

        # Select Fox
        print("\nSelecting Fox...")
        await page.click("#Fx")
        await asyncio.sleep(0.5)

        # Check what 'a' variable looks like (might be attacks)
        a_var = await page.evaluate("""
            () => {
                if (typeof a === 'undefined') return 'a undefined';
                if (typeof a !== 'object') return 'a is ' + typeof a;
                return {
                    type: 'object',
                    keys: Object.keys(a).slice(0, 20),
                    usmash: a.usmash ? Object.keys(a.usmash).slice(0, 10) : 'no usmash'
                };
            }
        """)
        print(f"'a' variable after selecting Fox: {a_var}")

        # Click usmash attack
        print("\nClicking usmash...")
        await page.click("#usmash")
        await asyncio.sleep(0.5)

        # Check what happens to 'a' and related
        post_attack = await page.evaluate("""
            () => {
                const result = {};

                // Check 'a' variable
                if (typeof a !== 'undefined' && a.usmash) {
                    result.a_usmash_keys = Object.keys(a.usmash);
                    // Check clean hitbox
                    if (a.usmash.clean) {
                        result.clean_keys = Object.keys(a.usmash.clean);
                        result.clean_data = {
                            damage: a.usmash.clean.damage,
                            kbg: a.usmash.clean.kbg,
                            bkb: a.usmash.clean.bkb,
                            angle: a.usmash.clean.angle,
                        };
                    }
                }

                // Check curAttack or similar
                for (const key of ['curAttack', 'currentAttack', 'selectedAttack', 'attack']) {
                    if (window[key] !== undefined) {
                        result[key] = typeof window[key] === 'object'
                            ? Object.keys(window[key]).slice(0, 5)
                            : window[key];
                    }
                }

                return result;
            }
        """)
        print(f"After clicking usmash: {post_attack}")

        # Click clean subattack
        print("\nClicking clean subattack...")
        await page.click("#clean")
        await asyncio.sleep(0.5)

        # Check t.t1.curHitbox and the 'a' var
        post_clean = await page.evaluate("""
            () => {
                const t1 = window.t && window.t.t1;
                const result = {
                    t1_curHitbox: t1 ? Object.keys(t1.curHitbox || {}) : 'no t1',
                };

                // Maybe hitbox is stored differently
                if (t1 && t1.attackerAttack) {
                    result.attackerAttack = t1.attackerAttack;
                }
                if (t1 && t1.attackerSubattack) {
                    result.attackerSubattack = t1.attackerSubattack;
                }

                // Check if hitbox data is in 'a' variable
                if (typeof a !== 'undefined' && a.usmash && a.usmash.clean) {
                    result.a_usmash_clean = {
                        damage: a.usmash.clean.damage,
                        kbg: a.usmash.clean.kbg,
                        bkb: a.usmash.clean.bkb,
                        angle: a.usmash.clean.angle,
                    };
                }

                return result;
            }
        """)
        print(f"After clicking clean: {post_clean}")

        # The hitbox data might be loaded asynchronously
        # Let's check if drawTrajectory populates it
        print("\nCalling drawTrajectory(0)...")
        await page.evaluate("() => { if(typeof drawTrajectory === 'function') drawTrajectory(0); }")
        await asyncio.sleep(0.5)

        post_draw = await page.evaluate("""
            () => {
                const t1 = window.t && window.t.t1;
                return {
                    curHitbox: t1 ? Object.keys(t1.curHitbox || {}) : 'no t1',
                    knockback: t1 ? t1.knockback : 0,
                    hitstun: t1 ? t1.hitstun : 0,
                };
            }
        """)
        print(f"After drawTrajectory(0): {post_draw}")

        # Check storedTrajs
        print("\nChecking storedTrajs...")
        stored = await page.evaluate("""
            () => {
                if (typeof storedTrajs === 'undefined') return 'storedTrajs undefined';
                if (typeof storedTrajs === 'number') return 'storedTrajs is number: ' + storedTrajs;
                if (!storedTrajs[0]) return 'storedTrajs[0] undefined';
                return {
                    keys: Object.keys(storedTrajs[0]).slice(0, 20),
                    hitbox: storedTrajs[0].hitbox ? Object.keys(storedTrajs[0].hitbox) : 'no hitbox',
                };
            }
        """)
        print(f"storedTrajs: {stored}")

        await browser.close()


if __name__ == "__main__":
    asyncio.run(debug())
