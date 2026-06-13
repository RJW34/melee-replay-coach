"""
Discover attack/move structure by selecting a character and exploring.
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

        # Get the 'characters' global variable
        print("\n=== Exploring 'characters' global ===")
        chars_info = await page.evaluate("""
            () => {
                if (typeof characters === 'undefined') return null;
                const result = {};
                for (const key of Object.keys(characters)) {
                    const char = characters[key];
                    result[key] = {
                        name: char.name || key,
                        keys: Object.keys(char).slice(0, 20),
                        hasAttacks: 'attacks' in char || 'moves' in char || 'actions' in char,
                    };
                }
                return result;
            }
        """)
        print(f"Characters global: {json.dumps(chars_info, indent=2)}")

        # Click on Fox to select as attacker
        print("\n=== Selecting Fox as attacker ===")
        await page.click("#Fx")
        await asyncio.sleep(1)

        # Check what expanded in the left panel
        attacks = await page.query_selector_all(".attack, .move, .action, [class*='attack'], [class*='move']")
        print(f"Found {len(attacks)} attack-like elements after selecting Fox")

        # Look at the character element after clicking
        fox_element = await page.query_selector("#Fx")
        fox_classes = await fox_element.get_attribute("class")
        print(f"Fox classes after click: {fox_classes}")

        # Check for any elements that appeared
        expanded = await page.query_selector_all("#Fx .attack, #Fx + *, #Fx ~ *")
        print(f"Elements near Fox: {len(expanded)}")

        # Look for the attack list structure
        print("\n=== Looking for attack structure ===")
        attack_html = await page.evaluate("""
            () => {
                const fox = document.getElementById('Fx');
                if (!fox) return 'Fox not found';
                // Get the HTML structure around Fox
                const parent = fox.parentElement;
                // Find any lists or divs that might contain attacks
                const children = fox.querySelectorAll('*');
                return {
                    foxInnerHTML: fox.innerHTML.slice(0, 500),
                    foxChildCount: children.length,
                    siblingCount: parent.children.length,
                };
            }
        """)
        print(f"Fox structure: {json.dumps(attack_html, indent=2)}")

        # Check what characters object looks like in detail
        print("\n=== Characters object structure ===")
        char_structure = await page.evaluate("""
            () => {
                if (typeof characters === 'undefined') return 'characters not defined';
                const fox = characters['Fx'] || characters['Fox'] || characters['fox'];
                if (!fox) return 'Fox not found in characters';
                return {
                    topLevelKeys: Object.keys(fox),
                    sampleKeys: Object.keys(fox).slice(0, 30),
                };
            }
        """)
        print(f"Character structure: {json.dumps(char_structure, indent=2)}")

        # Get Fox's attacks/moves from JavaScript
        print("\n=== Getting Fox's attacks from JS ===")
        fox_attacks = await page.evaluate("""
            () => {
                if (typeof characters === 'undefined') return 'characters not defined';
                const fox = characters['Fx'];
                if (!fox) return 'Fox (Fx) not found';

                // Look for attacks in the character object
                const result = {
                    charKeys: Object.keys(fox),
                };

                // The moves might be nested
                if (fox.attacks) result.attacks = Object.keys(fox.attacks);
                if (fox.moves) result.moves = Object.keys(fox.moves);
                if (fox.actions) result.actions = Object.keys(fox.actions);

                // Check if moves are at top level with specific pattern
                const moveKeys = Object.keys(fox).filter(k =>
                    k.includes('Air') || k.includes('Smash') || k.includes('Tilt') ||
                    k.includes('Special') || k.includes('Jab') || k.includes('Grab') ||
                    k.includes('attack') || k.includes('Attack')
                );
                result.movePatternKeys = moveKeys;

                return result;
            }
        """)
        print(f"Fox attacks: {json.dumps(fox_attacks, indent=2)}")

        # Dump all character keys to understand structure
        print("\n=== Full character keys dump ===")
        all_keys = await page.evaluate("""
            () => {
                if (typeof characters === 'undefined') return {};
                const fox = characters['Fx'];
                if (!fox) return {};
                return Object.keys(fox);
            }
        """)
        print(f"All Fox keys: {all_keys}")

        # Check if there's a data file we can access
        print("\n=== Looking for hitbox data ===")
        hitbox_info = await page.evaluate("""
            () => {
                const result = {};
                // Check for common data variable names
                for (const name of ['hitboxData', 'hitboxDB', 'moveData', 'frameData', 'data']) {
                    if (window[name] !== undefined) {
                        const val = window[name];
                        result[name] = {
                            type: typeof val,
                            isArray: Array.isArray(val),
                            keys: typeof val === 'object' && val !== null ? Object.keys(val).slice(0, 20) : null,
                        };
                    }
                }
                return result;
            }
        """)
        print(f"Hitbox data: {json.dumps(hitbox_info, indent=2)}")

        # Check chars variable
        print("\n=== Checking 'chars' variable ===")
        chars_var = await page.evaluate("""
            () => {
                if (typeof chars === 'undefined') return 'chars not defined';
                return {
                    type: typeof chars,
                    isArray: Array.isArray(chars),
                    length: chars.length || Object.keys(chars).length,
                    sample: Array.isArray(chars) ? chars.slice(0, 5) : Object.keys(chars).slice(0, 10),
                };
            }
        """)
        print(f"chars variable: {json.dumps(chars_var, indent=2)}")

        # Look at the DOM after character expand
        print("\n=== Looking for expandable attacks ===")
        expand_result = await page.evaluate("""
            () => {
                // Find the expand button in Fox
                const fox = document.getElementById('Fx');
                const expandBtn = fox.querySelector('.expandcharacter');
                if (expandBtn) {
                    return {
                        hasExpand: true,
                        expandClass: expandBtn.className,
                    };
                }
                return { hasExpand: false };
            }
        """)
        print(f"Expand result: {expand_result}")

        # Click the expand button
        print("\n=== Clicking expand button ===")
        try:
            await page.click("#Fx .expandcharacter")
            await asyncio.sleep(1)

            # Now check for attacks
            fox_html = await page.evaluate("""
                () => {
                    const fox = document.getElementById('Fx');
                    return {
                        innerHTML: fox.innerHTML,
                        className: fox.className,
                    };
                }
            """)
            print(f"Fox after expand: {fox_html['className']}")

            # Find attack elements
            attacks_in_fox = await page.query_selector_all("#Fx .attack")
            print(f"Attacks in Fox: {len(attacks_in_fox)}")

            # Get all attack names
            attack_names = await page.evaluate("""
                () => {
                    const fox = document.getElementById('Fx');
                    const attacks = fox.querySelectorAll('.attack');
                    return Array.from(attacks).map(a => ({
                        text: a.textContent.trim(),
                        id: a.id,
                        class: a.className,
                    }));
                }
            """)
            print(f"Attack names: {json.dumps(attack_names, indent=2)}")
        except Exception as e:
            print(f"Error clicking expand: {e}")

        # Save full character object for Fox
        print("\n=== Saving Fox character object ===")
        fox_full = await page.evaluate("""
            () => {
                if (typeof characters === 'undefined') return {};
                const fox = characters['Fx'];
                if (!fox) return {};

                // Deep copy relevant parts
                const result = {};
                for (const key of Object.keys(fox)) {
                    const val = fox[key];
                    if (typeof val === 'object' && val !== null) {
                        result[key] = {
                            type: 'object',
                            keys: Object.keys(val).slice(0, 20),
                            length: Object.keys(val).length,
                        };
                    } else {
                        result[key] = val;
                    }
                }
                return result;
            }
        """)
        with open(output_dir / "fox_character.json", "w") as f:
            json.dump(fox_full, f, indent=2)
        print(f"Saved to {output_dir / 'fox_character.json'}")

        await browser.close()


if __name__ == "__main__":
    asyncio.run(discover())
