"""
Full discovery of iKneeData calculator - understand how attacks work.
"""
import asyncio
import json
from pathlib import Path
from playwright.async_api import async_playwright


async def discover():
    output_dir = Path(__file__).parent.parent / "output"
    output_dir.mkdir(exist_ok=True)

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        page = await browser.new_page()

        print("Loading calculator...")
        await page.goto("https://ikneedata.com/calculator.html")
        await page.wait_for_load_state("networkidle")
        await asyncio.sleep(2)

        # Click on Fox to select
        print("\n=== Selecting Fox as attacker ===")
        await page.click("#Fx")
        await asyncio.sleep(0.5)

        # Get all elements in attackscroll after selecting Fox
        print("\n=== Getting attack list structure ===")
        attack_structure = await page.evaluate("""
            () => {
                const scroll = document.getElementById('attackscroll');
                if (!scroll) return 'attackscroll not found';

                const children = scroll.children;
                const result = [];
                for (let i = 0; i < children.length; i++) {
                    const child = children[i];
                    result.push({
                        index: i,
                        id: child.id,
                        className: child.className,
                        tagName: child.tagName,
                        text: child.textContent.trim().slice(0, 50),
                    });
                }
                return result;
            }
        """)
        print(f"Attack scroll structure ({len(attack_structure)} elements):")
        for item in attack_structure[:60]:
            if 'character' not in item.get('className', '') and item.get('id'):
                print(f"  {item['id']}: {item['text'][:40]} ({item['className']})")

        # Get the attacks that appear after Fox
        print("\n=== Getting Fox's attacks ===")
        fox_attacks = await page.evaluate("""
            () => {
                const scroll = document.getElementById('attackscroll');
                const children = Array.from(scroll.children);

                // Find Fox
                const foxIdx = children.findIndex(c => c.id === 'Fx');
                if (foxIdx === -1) return 'Fox not found';

                // Find the next character (to know where Fox's attacks end)
                let nextCharIdx = children.length;
                for (let i = foxIdx + 1; i < children.length; i++) {
                    if (children[i].classList.contains('character')) {
                        nextCharIdx = i;
                        break;
                    }
                }

                // Get all attacks between Fox and next character
                const attacks = [];
                for (let i = foxIdx + 1; i < nextCharIdx; i++) {
                    const child = children[i];
                    attacks.push({
                        id: child.id,
                        className: child.className,
                        text: child.textContent.trim(),
                        isAttack: child.classList.contains('attack'),
                        isHitbox: child.classList.contains('hitbox'),
                    });
                }
                return attacks;
            }
        """)
        print(f"Fox attacks: {len(fox_attacks)} items")
        for atk in fox_attacks[:30]:
            print(f"  {atk['id']}: '{atk['text']}' class={atk['className']}")

        # Now let's click on an attack and see what happens
        print("\n=== Clicking on first attack ===")
        # Find first attack element
        first_attack = await page.evaluate("""
            () => {
                const scroll = document.getElementById('attackscroll');
                const attacks = scroll.querySelectorAll('.attack');
                if (attacks.length === 0) return null;
                return {
                    id: attacks[0].id,
                    text: attacks[0].textContent.trim(),
                };
            }
        """)
        print(f"First attack: {first_attack}")

        if first_attack:
            await page.click(f"#{first_attack['id']}")
            await asyncio.sleep(0.5)

            # Check what data appears after clicking an attack
            result_data = await page.evaluate("""
                () => {
                    return {
                        damage: document.getElementById('newDamageEdit')?.textContent,
                        percent: document.getElementById('percentNumberEdit')?.value,
                        victimChar: document.getElementById('victimcharname')?.textContent,
                        knockdown: document.getElementById('knockdownBox')?.style.display,
                        grounded: document.getElementById('groundedBox')?.style.display,
                    };
                }
            """)
            print(f"Result data after attack click: {result_data}")

        # Get the chars mapping (2-letter codes to names)
        print("\n=== Getting character code mapping ===")
        char_codes = await page.evaluate("""
            () => {
                if (typeof chars === 'undefined') return {};
                const result = {};
                for (const code of Object.keys(chars)) {
                    result[code] = chars[code]?.name || code;
                }
                return result;
            }
        """)
        print(f"Character codes: {json.dumps(char_codes, indent=2)}")

        # Get stage info
        print("\n=== Getting stage info ===")
        stage_info = await page.evaluate("""
            () => {
                return {
                    activeStage: window.activeStage,
                    bzTop: window.bzTop,
                    bzBottom: window.bzBottom,
                    bzLeft: window.bzLeft,
                    bzRight: window.bzRight,
                };
            }
        """)
        print(f"Stage info: {stage_info}")

        # Get all attack IDs for Fox
        print("\n=== Getting all Fox attack IDs ===")
        all_fox_attacks = await page.evaluate("""
            () => {
                const scroll = document.getElementById('attackscroll');
                const children = Array.from(scroll.children);
                const foxIdx = children.findIndex(c => c.id === 'Fx');

                const attacks = [];
                for (let i = foxIdx + 1; i < children.length; i++) {
                    const child = children[i];
                    if (child.classList.contains('character')) break;
                    if (child.classList.contains('attack')) {
                        attacks.push({
                            id: child.id,
                            text: child.textContent.trim(),
                        });
                    }
                }
                return attacks;
            }
        """)

        with open(output_dir / "fox_attacks.json", "w") as f:
            json.dump(all_fox_attacks, f, indent=2)
        print(f"Saved {len(all_fox_attacks)} Fox attacks to fox_attacks.json")
        for atk in all_fox_attacks:
            print(f"  {atk['id']}: {atk['text']}")

        # Now check how to read calculation results
        print("\n=== Finding calculation result elements ===")

        # Click on Fox's up-smash if available
        upsmash = next((a for a in all_fox_attacks if 'Smash' in a['text'] and 'Up' in a['text']), None)
        if upsmash:
            print(f"Clicking Up Smash: {upsmash['id']}")
            await page.click(f"#{upsmash['id']}")
            await asyncio.sleep(0.5)

        # Look at trajectory data
        traj_data = await page.evaluate("""
            () => {
                return {
                    storedTrajs: window.storedTrajs,
                    currentTrajs: typeof currentTrajs !== 'undefined' ? currentTrajs : null,
                    percent: window.percent,
                    trajectory: window.trajectory,
                };
            }
        """)
        print(f"Trajectory data: {json.dumps(traj_data, indent=2, default=str)}")

        # Check for any aT (attacker) object
        at_data = await page.evaluate("""
            () => {
                if (typeof aT === 'undefined') return null;
                return {
                    type: typeof aT,
                    isArray: Array.isArray(aT),
                    keys: Array.isArray(aT) ? null : Object.keys(aT || {}),
                    sample: Array.isArray(aT) ? aT.slice(0, 3) : null,
                };
            }
        """)
        print(f"aT (attacker?) data: {at_data}")

        # Let's set percent to 80 and see what we can read
        print("\n=== Setting percent and reading results ===")
        await page.fill("#percentNumberEdit", "80")
        await page.keyboard.press("Enter")
        await asyncio.sleep(0.5)

        # Try to find knockback values
        kb_data = await page.evaluate("""
            () => {
                // Look for elements that might contain knockback info
                const result = {
                    percentInput: document.getElementById('percentNumberEdit')?.value,
                    damage: document.getElementById('newDamageEdit')?.textContent,
                    knockdownVisible: document.getElementById('knockdownBox')?.style.display !== 'none',
                    groundedVisible: document.getElementById('groundedBox')?.style.display !== 'none',
                };

                // Check trajectory path data
                const trajLine = document.getElementById('trajLine1');
                if (trajLine) {
                    result.trajPath = trajLine.getAttribute('d');
                }

                return result;
            }
        """)
        print(f"KB data: {json.dumps(kb_data, indent=2)}")

        # Check the percent and trajectory objects
        print("\n=== Checking window.percent and window.trajectory ===")
        global_data = await page.evaluate("""
            () => {
                const result = {};

                if (typeof percent !== 'undefined') {
                    result.percent = {
                        type: typeof percent,
                        keys: typeof percent === 'object' ? Object.keys(percent) : null,
                        value: percent,
                    };
                }

                if (typeof trajectory !== 'undefined') {
                    result.trajectory = {
                        type: typeof trajectory,
                        keys: typeof trajectory === 'object' ? Object.keys(trajectory) : null,
                    };
                }

                // Check for other useful globals
                for (const name of ['sakurai', 'storedTrajs', 'currentTrajs']) {
                    if (window[name] !== undefined) {
                        const val = window[name];
                        if (Array.isArray(val)) {
                            result[name] = {
                                type: 'array',
                                length: val.length,
                                sample: val.length > 0 ? JSON.stringify(val[0]).slice(0, 200) : null,
                            };
                        } else if (typeof val === 'object' && val !== null) {
                            result[name] = {
                                type: 'object',
                                keys: Object.keys(val).slice(0, 20),
                            };
                        }
                    }
                }

                return result;
            }
        """)
        print(f"Global data: {json.dumps(global_data, indent=2)}")

        # Look at storedTrajs more closely
        print("\n=== Examining storedTrajs ===")
        stored_trajs = await page.evaluate("""
            () => {
                if (!window.storedTrajs || !window.storedTrajs[0]) return null;
                const traj = window.storedTrajs[0];
                return {
                    keys: Object.keys(traj),
                    sample: Object.fromEntries(
                        Object.entries(traj).slice(0, 30).map(([k, v]) => {
                            if (typeof v === 'object') return [k, 'object'];
                            return [k, v];
                        })
                    ),
                };
            }
        """)
        print(f"storedTrajs[0]: {json.dumps(stored_trajs, indent=2)}")

        # Get full storedTrajs data
        full_traj = await page.evaluate("""
            () => {
                if (!window.storedTrajs || !window.storedTrajs[0]) return null;
                const traj = window.storedTrajs[0];
                // Get non-object properties
                const result = {};
                for (const [k, v] of Object.entries(traj)) {
                    if (typeof v !== 'object' && typeof v !== 'function') {
                        result[k] = v;
                    }
                }
                return result;
            }
        """)
        print(f"Full traj scalar values: {json.dumps(full_traj, indent=2)}")

        await browser.close()
        print("\n=== Discovery complete ===")


if __name__ == "__main__":
    asyncio.run(discover())
