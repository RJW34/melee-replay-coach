"""Debug network requests and data loading."""
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from playwright.async_api import async_playwright


async def debug():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        page = await browser.new_page()

        # Track network requests
        requests = []

        async def on_request(request):
            url = request.url.lower()
            if 'fox' in url or 'attack' in url or '.json' in url:
                requests.append(request.url)

        page.on("request", on_request)

        print("Loading calculator...")
        await page.goto("https://ikneedata.com/calculator.html")
        await page.wait_for_load_state("networkidle")
        await asyncio.sleep(3)

        print(f"\nNetwork requests so far: {requests}")

        # Select Fox
        print("\nSelecting Fox...")
        await page.click("#Fx")
        await asyncio.sleep(1)

        # Click usmash to expand
        print("Clicking usmash...")
        await page.click("#usmash")
        await asyncio.sleep(0.5)

        print(f"Network requests after Fox+usmash: {requests}")

        # Now check for clean element
        print("\nChecking clean element...")
        clean_exists = await page.evaluate("""
            () => {
                const clean = document.getElementById('clean');
                if (!clean) return 'clean not found';
                return {
                    id: clean.id,
                    className: clean.className,
                    innerHTML: clean.innerHTML.slice(0, 100),
                };
            }
        """)
        print(f"Clean element: {clean_exists}")

        # Click clean
        print("\nClicking clean...")
        await page.click("#clean")
        await asyncio.sleep(0.5)

        # Now check what data is available
        print("\nScanning all window variables for attack data...")
        all_vars = await page.evaluate("""
            () => {
                const found = [];
                for (const key of Object.keys(window)) {
                    if (key.startsWith('webkit') || key.startsWith('on') ||
                        key === key.toUpperCase() || key.length < 2) continue;

                    const val = window[key];
                    if (typeof val === 'object' && val !== null && !Array.isArray(val)) {
                        const keys = Object.keys(val);
                        const hasAttackKeys = keys.some(k =>
                            k === 'damage' || k === 'kbg' || k === 'bkb' ||
                            k === 'angle' || k === 'hitboxes'
                        );
                        if (hasAttackKeys) {
                            found.push({var: key, keys: keys.slice(0, 15)});
                        }
                    }
                }
                return found;
            }
        """)
        print(f"Objects with attack-like keys: {all_vars}")

        # Check if attack data is inline in the script
        # The page might have all data embedded
        print("\nLooking for inline data structure...")
        inline_data = await page.evaluate("""
            () => {
                // Check if there's a main data object
                const result = {};

                // Check 'Fx' or 'Fox' named objects
                for (const key of ['Fx', 'Fox', 'fox', 'FoxData', 'foxData']) {
                    if (window[key] !== undefined) {
                        const val = window[key];
                        result[key] = typeof val === 'object'
                            ? Object.keys(val).slice(0, 20)
                            : typeof val;
                    }
                }

                // The page might store current selection in a specific pattern
                // Check t object more thoroughly
                if (window.t) {
                    result.t_keys = Object.keys(t).slice(0, 30);
                }

                return result;
            }
        """)
        print(f"Inline data: {inline_data}")

        # Check the script source for how hitbox data is structured
        print("\nLooking at t object structure...")
        t_structure = await page.evaluate("""
            () => {
                if (!window.t) return 't undefined';

                const result = {};
                for (const key of Object.keys(t)) {
                    const val = t[key];
                    if (typeof val === 'object' && val !== null) {
                        result[key] = {
                            type: 'object',
                            keys: Object.keys(val).slice(0, 10),
                        };
                    } else {
                        result[key] = typeof val;
                    }
                }
                return result;
            }
        """)
        print(f"t object: {t_structure}")

        # The key is probably in how t.t1.curHitbox gets populated
        # Let me check if there's a function that does this
        print("\nLooking for hitbox population function...")
        funcs = await page.evaluate("""
            () => {
                const found = [];
                for (const key of Object.keys(window)) {
                    if (typeof window[key] === 'function') {
                        const str = window[key].toString();
                        if (str.includes('curHitbox') || str.includes('hitbox')) {
                            found.push({name: key, snippet: str.slice(0, 150)});
                        }
                    }
                }
                return found.slice(0, 10);
            }
        """)
        print(f"Functions mentioning curHitbox: {funcs}")

        await browser.close()


if __name__ == "__main__":
    asyncio.run(debug())
