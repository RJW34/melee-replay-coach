"""Debug character data structure."""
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

        # Check characters object structure
        print("\nExploring characters object...")
        chars = await page.evaluate("""
            () => {
                if (typeof characters === 'undefined') return 'characters undefined';

                const result = {
                    keys: Object.keys(characters),
                };

                // Check Fox structure
                if (characters.Fox) {
                    result.Fox_keys = Object.keys(characters.Fox).slice(0, 20);
                    // Check if Fox has attacks
                    if (characters.Fox.attacks) {
                        result.Fox_attacks_keys = Object.keys(characters.Fox.attacks).slice(0, 20);
                    }
                    if (characters.Fox.moves) {
                        result.Fox_moves_keys = Object.keys(characters.Fox.moves).slice(0, 20);
                    }
                }

                return result;
            }
        """)
        print(f"characters: {chars}")

        # Check Fox attacks in detail
        print("\nFox attack data...")
        fox_attacks = await page.evaluate("""
            () => {
                if (!characters || !characters.Fox) return 'no Fox';

                const fox = characters.Fox;
                const result = {
                    topLevelKeys: Object.keys(fox),
                };

                // Find attacks/moves
                for (const key of Object.keys(fox)) {
                    const val = fox[key];
                    if (typeof val === 'object' && val !== null) {
                        // Check if this looks like attack data
                        if (val.usmash || val.Up || val.Usmash) {
                            result[key + '_sample'] = Object.keys(val).slice(0, 10);
                        }
                    }
                }

                return result;
            }
        """)
        print(f"Fox data: {fox_attacks}")

        # The page might use different structure - let's look at what's highlighted
        # when we click attacks
        print("\nSelecting Fox and checking active attack tracking...")
        await page.click("#Fx")
        await asyncio.sleep(0.5)

        # Check what global vars change
        pre_attack = await page.evaluate("""
            () => {
                const capture = {};
                // Capture relevant globals
                for (const key of ['currentChar', 'selectedChar', 'activeChar', 'curChar', 'charName',
                                   'currentAttack', 'selectedAttack', 'activeAttack', 'curAttack']) {
                    if (window[key] !== undefined) {
                        capture[key] = window[key];
                    }
                }
                return capture;
            }
        """)
        print(f"Globals after selecting Fox: {pre_attack}")

        await page.click("#usmash")
        await asyncio.sleep(0.5)

        post_attack = await page.evaluate("""
            () => {
                const capture = {};
                for (const key of ['currentChar', 'selectedChar', 'activeChar', 'curChar', 'charName',
                                   'currentAttack', 'selectedAttack', 'activeAttack', 'curAttack',
                                   'currentHitbox', 'selectedHitbox', 'activeHitbox', 'curHitbox']) {
                    if (window[key] !== undefined) {
                        capture[key] = window[key];
                    }
                }
                return capture;
            }
        """)
        print(f"Globals after usmash: {post_attack}")

        await page.click("#clean")
        await asyncio.sleep(0.5)

        post_clean = await page.evaluate("""
            () => {
                const capture = {};
                for (const key of ['currentChar', 'selectedChar', 'activeChar', 'curChar', 'charName',
                                   'currentAttack', 'selectedAttack', 'activeAttack', 'curAttack',
                                   'currentHitbox', 'selectedHitbox', 'activeHitbox', 'curHitbox']) {
                    if (window[key] !== undefined) {
                        capture[key] = typeof window[key] === 'object'
                            ? Object.keys(window[key]).slice(0, 10)
                            : window[key];
                    }
                }
                return capture;
            }
        """)
        print(f"Globals after clean: {post_clean}")

        # Check the highlighted elements to understand the page state
        print("\nChecking highlighted elements...")
        highlighted = await page.evaluate("""
            () => {
                const result = {};

                // Character highlight
                const charHighlight = document.querySelector('.characterhighlight');
                if (charHighlight) {
                    result.char = charHighlight.id || charHighlight.textContent.trim();
                }

                // Attack highlight
                const attackHighlight = document.querySelector('.attackhighlight');
                if (attackHighlight) {
                    result.attack = attackHighlight.id || attackHighlight.textContent.trim();
                }

                // Subattack highlight
                const subHighlight = document.querySelector('.subattackhighlight');
                if (subHighlight) {
                    result.subattack = subHighlight.id || subHighlight.textContent.trim();
                }

                return result;
            }
        """)
        print(f"Highlighted: {highlighted}")

        # Maybe the trajectory object itself has the attack data
        print("\nChecking trajectoryObject...")
        traj_obj = await page.evaluate("""
            () => {
                if (typeof trajectoryObject !== 'function') return 'not a function';

                // trajectoryObject might be a constructor
                // Check t.t1 more thoroughly for attack reference
                const t1 = t && t.t1;
                if (!t1) return 'no t1';

                const attackProps = {};
                for (const key of Object.keys(t1)) {
                    if (key.toLowerCase().includes('attack') ||
                        key.toLowerCase().includes('char') ||
                        key.toLowerCase().includes('move')) {
                        attackProps[key] = t1[key];
                    }
                }
                return attackProps;
            }
        """)
        print(f"Attack-related t1 props: {traj_obj}")

        await browser.close()


if __name__ == "__main__":
    asyncio.run(debug())
