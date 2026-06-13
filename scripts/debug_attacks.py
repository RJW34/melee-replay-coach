"""Debug attack/hitbox selection."""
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

        # Check what the usmash element looks like
        print("\n=== Checking usmash element ===")
        usmash_info = await page.evaluate("""
            () => {
                const el = document.getElementById('usmash');
                if (!el) return 'not found';
                return {
                    className: el.className,
                    innerHTML: el.innerHTML,
                    childCount: el.children.length,
                    nextSibling: el.nextElementSibling?.id,
                    prevSibling: el.previousElementSibling?.id,
                };
            }
        """)
        print(f"usmash element: {usmash_info}")

        # Click on usmash and see what happens
        print("\n2. Clicking usmash...")
        await page.click("#usmash")
        await asyncio.sleep(0.5)

        # Check if usmash has expanded/changed
        usmash_after = await page.evaluate("""
            () => {
                const el = document.getElementById('usmash');
                return {
                    className: el.className,
                    innerHTML: el.innerHTML,
                };
            }
        """)
        print(f"usmash after click: {usmash_after}")

        # Check what's in the attack scroll after clicking
        print("\n=== Checking for hitbox elements ===")
        hitboxes = await page.evaluate("""
            () => {
                const scroll = document.getElementById('attackscroll');
                const children = Array.from(scroll.children);

                // Find elements around usmash
                const usmashIdx = children.findIndex(c => c.id === 'usmash');

                // Get elements between usmash and next attack
                const result = [];
                for (let i = usmashIdx; i < Math.min(usmashIdx + 10, children.length); i++) {
                    const child = children[i];
                    result.push({
                        id: child.id,
                        className: child.className,
                        text: child.textContent.slice(0, 30),
                    });
                }
                return result;
            }
        """)
        print("Elements around usmash:")
        for hb in hitboxes:
            print(f"  {hb}")

        # Look for hitbox elements with different class
        all_hitboxes = await page.query_selector_all(".hitbox")
        print(f"\nFound {len(all_hitboxes)} elements with class 'hitbox'")

        # Check if usmash has a collapse button that expands hitboxes
        print("\n=== Looking for expandable attacks ===")
        expandable = await page.evaluate("""
            () => {
                const attacks = document.querySelectorAll('.attack');
                const result = [];
                attacks.forEach(a => {
                    const expand = a.querySelector('.expandattack, .expand');
                    if (expand || a.querySelector('*')) {
                        result.push({
                            id: a.id,
                            hasExpand: !!expand,
                            childTypes: Array.from(a.querySelectorAll('*')).map(c => c.className).slice(0, 3),
                        });
                    }
                });
                return result.slice(0, 5);
            }
        """)
        print(f"Expandable attacks: {expandable}")

        # Maybe we need to look at how the page gets data
        # Let's check the hitbox data structure
        print("\n=== Checking hitbox data global ===")
        hitbox_data = await page.evaluate("""
            () => {
                // Look for hitbox-related data
                const globals = {};
                for (const key of Object.keys(window)) {
                    if (key.toLowerCase().includes('hitbox') ||
                        key.toLowerCase().includes('attack') ||
                        key.toLowerCase().includes('move') ||
                        key === 'aT') {
                        const val = window[key];
                        if (typeof val !== 'function') {
                            globals[key] = typeof val;
                        }
                    }
                }
                return globals;
            }
        """)
        print(f"Hitbox-related globals: {hitbox_data}")

        # Check 'aT' variable
        at_val = await page.evaluate("() => window.aT")
        print(f"\naT value: {at_val}")

        # Let's look at what happens when attack is highlighted
        print("\n=== Checking attackhighlight ===")
        highlighted = await page.query_selector(".attackhighlight")
        if highlighted:
            hl_id = await highlighted.get_attribute("id")
            hl_class = await highlighted.get_attribute("class")
            print(f"Highlighted attack: id={hl_id}, class={hl_class}")
        else:
            print("No attack highlighted")

        # Check if trajectory requires specific hitbox data
        stored = await page.evaluate("""
            () => {
                if (!window.storedTrajs) return 'storedTrajs not defined';
                return window.storedTrajs;
            }
        """)
        print(f"\nstoredTrajs: {stored}")

        await browser.close()


if __name__ == "__main__":
    asyncio.run(debug())
