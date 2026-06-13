"""
Explore the iKneeData calculator page structure.
Run this to discover selectors for automation.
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
        await asyncio.sleep(2)  # Extra wait for JS initialization

        # Save full HTML
        html = await page.content()
        with open(output_dir / "page_structure.html", "w", encoding="utf-8") as f:
            f.write(html)
        print(f"Saved page HTML to {output_dir / 'page_structure.html'}")

        results = {"buttons": [], "inputs": [], "selects": [], "textareas": [], "labels": []}

        # Find all buttons
        buttons = await page.query_selector_all("button")
        print(f"\n=== Found {len(buttons)} buttons ===")
        for i, btn in enumerate(buttons):
            text = await btn.text_content()
            btn_id = await btn.get_attribute("id")
            btn_class = await btn.get_attribute("class")
            onclick = await btn.get_attribute("onclick")
            info = {
                "index": i,
                "text": text.strip() if text else "",
                "id": btn_id,
                "class": btn_class,
                "onclick": onclick,
            }
            results["buttons"].append(info)
            if i < 40:
                print(f"  Button {i}: text='{info['text'][:30]}' id={btn_id} class={btn_class}")

        # Find all inputs
        inputs = await page.query_selector_all("input")
        print(f"\n=== Found {len(inputs)} inputs ===")
        for i, inp in enumerate(inputs):
            inp_type = await inp.get_attribute("type")
            inp_id = await inp.get_attribute("id")
            inp_name = await inp.get_attribute("name")
            inp_class = await inp.get_attribute("class")
            inp_value = await inp.get_attribute("value")
            placeholder = await inp.get_attribute("placeholder")
            info = {
                "index": i,
                "type": inp_type,
                "id": inp_id,
                "name": inp_name,
                "class": inp_class,
                "value": inp_value,
                "placeholder": placeholder,
            }
            results["inputs"].append(info)
            print(f"  Input {i}: type={inp_type}, id={inp_id}, name={inp_name}, class={inp_class}")

        # Find all selects
        selects = await page.query_selector_all("select")
        print(f"\n=== Found {len(selects)} select dropdowns ===")
        for i, sel in enumerate(selects):
            sel_id = await sel.get_attribute("id")
            sel_name = await sel.get_attribute("name")
            sel_class = await sel.get_attribute("class")
            # Get options
            options = await sel.query_selector_all("option")
            option_texts = []
            for opt in options[:10]:
                opt_text = await opt.text_content()
                opt_value = await opt.get_attribute("value")
                option_texts.append({"text": opt_text, "value": opt_value})
            info = {
                "index": i,
                "id": sel_id,
                "name": sel_name,
                "class": sel_class,
                "options_sample": option_texts,
            }
            results["selects"].append(info)
            print(f"  Select {i}: id={sel_id}, name={sel_name}, options={[o['text'] for o in option_texts[:5]]}")

        # Find labeled elements
        labels = await page.query_selector_all("label")
        print(f"\n=== Found {len(labels)} labels ===")
        for i, label in enumerate(labels):
            label_text = await label.text_content()
            label_for = await label.get_attribute("for")
            info = {"text": label_text.strip() if label_text else "", "for": label_for}
            results["labels"].append(info)
            if i < 20:
                print(f"  Label {i}: '{info['text'][:40]}' for={label_for}")

        # Look for specific calculator elements
        print("\n=== Searching for calculator-specific elements ===")

        # Character-related
        for selector in ["[class*='character']", "[id*='character']", "[class*='char']",
                         "[id*='char']", "[class*='attacker']", "[class*='defender']",
                         "[id*='attacker']", "[id*='defender']"]:
            elements = await page.query_selector_all(selector)
            if elements:
                print(f"  Found {len(elements)} elements matching '{selector}'")

        # Move-related
        for selector in ["[class*='move']", "[id*='move']", "[class*='attack']",
                         "[id*='attack']", "[class*='action']"]:
            elements = await page.query_selector_all(selector)
            if elements:
                print(f"  Found {len(elements)} elements matching '{selector}'")

        # Damage/percent related
        for selector in ["[class*='damage']", "[id*='damage']", "[class*='percent']",
                         "[id*='percent']", "[class*='%']"]:
            elements = await page.query_selector_all(selector)
            if elements:
                print(f"  Found {len(elements)} elements matching '{selector}'")

        # Stage related
        for selector in ["[class*='stage']", "[id*='stage']", "[class*='blast']"]:
            elements = await page.query_selector_all(selector)
            if elements:
                print(f"  Found {len(elements)} elements matching '{selector}'")

        # Canvas elements
        canvases = await page.query_selector_all("canvas")
        print(f"\n=== Found {len(canvases)} canvas elements ===")
        for i, canvas in enumerate(canvases):
            canvas_id = await canvas.get_attribute("id")
            canvas_class = await canvas.get_attribute("class")
            width = await canvas.get_attribute("width")
            height = await canvas.get_attribute("height")
            print(f"  Canvas {i}: id={canvas_id}, class={canvas_class}, size={width}x{height}")

        # Check for calculator JS globals
        print("\n=== Checking for JavaScript globals ===")
        calc_globals = await page.evaluate("""
            () => {
                const found = {};
                const interesting = ['calculator', 'calc', 'knockback', 'character',
                                     'attacker', 'defender', 'victim', 'move', 'attack',
                                     'damage', 'percent', 'kb', 'hitstun', 'trajectory',
                                     'stage', 'di', 'DI', 'sdi', 'SDI', 'asdi', 'ASDI',
                                     'data', 'frameData', 'moveData', 'charData'];
                for (const key of interesting) {
                    if (window[key] !== undefined) {
                        const val = window[key];
                        found[key] = {
                            type: typeof val,
                            isArray: Array.isArray(val),
                            keys: typeof val === 'object' && val !== null ? Object.keys(val).slice(0, 10) : null
                        };
                    }
                }
                return found;
            }
        """)
        print(f"  Calculator-related globals: {json.dumps(calc_globals, indent=2)}")

        # Get all window properties that might be relevant
        all_globals = await page.evaluate("""
            () => {
                return Object.keys(window).filter(k =>
                    !k.startsWith('webkit') &&
                    !k.startsWith('on') &&
                    typeof window[k] !== 'function' &&
                    k !== k.toUpperCase() &&
                    !['document', 'location', 'history', 'navigator', 'screen',
                      'performance', 'localStorage', 'sessionStorage', 'indexedDB',
                      'caches', 'crypto', 'speechSynthesis', 'visualViewport'].includes(k)
                ).slice(0, 100);
            }
        """)
        print(f"\n  Other window properties: {all_globals}")

        # Save all results
        with open(output_dir / "discovery_results.json", "w") as f:
            json.dump(results, f, indent=2)
        print(f"\nSaved detailed results to {output_dir / 'discovery_results.json'}")

        # Try to find the main structure
        print("\n=== Analyzing page structure ===")

        # Find divs with meaningful IDs or classes
        divs_with_ids = await page.query_selector_all("div[id]")
        print(f"\nDivs with IDs ({len(divs_with_ids)}):")
        for div in divs_with_ids[:30]:
            div_id = await div.get_attribute("id")
            div_class = await div.get_attribute("class")
            print(f"  #{div_id} class={div_class}")

        await browser.close()
        print("\n=== Discovery complete ===")


if __name__ == "__main__":
    asyncio.run(discover())
