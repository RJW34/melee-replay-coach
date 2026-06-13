"""Debug chars object for attack data."""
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

        # Check chars object
        print("\nExploring 'chars' object...")
        chars_info = await page.evaluate("""
            () => {
                if (typeof chars === 'undefined') return 'chars undefined';

                const result = {
                    keys: Object.keys(chars).slice(0, 30),
                };

                // Check Fox (Fx)
                if (chars.Fx) {
                    result.Fx_keys = Object.keys(chars.Fx).slice(0, 30);

                    // Check usmash
                    if (chars.Fx.usmash) {
                        result.Fx_usmash_keys = Object.keys(chars.Fx.usmash);

                        // Check clean hitbox
                        if (chars.Fx.usmash.clean) {
                            result.Fx_usmash_clean_keys = Object.keys(chars.Fx.usmash.clean);
                        }
                    }
                }

                return result;
            }
        """)
        print(f"chars: {chars_info}")

        # Get actual Fox usmash clean hitbox data
        print("\nGetting Fox usmash clean hitbox data...")
        hitbox_data = await page.evaluate("""
            () => {
                if (!chars || !chars.Fx || !chars.Fx.usmash || !chars.Fx.usmash.clean) {
                    return 'no clean hitbox';
                }

                const clean = chars.Fx.usmash.clean;
                const result = {};

                for (const key of Object.keys(clean)) {
                    const val = clean[key];
                    if (typeof val === 'object' && val !== null) {
                        // This is likely a hitbox object
                        result[key] = {
                            dmg: val.dmg,
                            angle: val.angle,
                            kg: val.kg,
                            wbk: val.wbk,
                            bk: val.bk,
                            effect: val.effect,
                        };
                    } else {
                        result[key] = val;
                    }
                }

                return result;
            }
        """)
        print(f"Fox usmash clean: {hitbox_data}")

        # Now I understand the structure. Let's see how curHitbox gets populated
        # It might need to be set from chars.Fx.usmash.clean.id0
        print("\nNow selecting Fox > usmash > clean...")
        await page.click("#Fx")
        await asyncio.sleep(0.5)
        await page.click("#usmash")
        await asyncio.sleep(0.5)
        await page.click("#clean")
        await asyncio.sleep(0.5)

        # Check if t.t1.curHitbox is now populated
        cur_hitbox = await page.evaluate("""
            () => {
                const t1 = t && t.t1;
                if (!t1) return 'no t1';

                return {
                    curHitbox: t1.curHitbox,
                    curHitbox_keys: Object.keys(t1.curHitbox || {}),
                };
            }
        """)
        print(f"t.t1.curHitbox after selection: {cur_hitbox}")

        # Check if there's an 'id' selection (id0, id1, etc.)
        print("\nLooking for hitbox ID selection...")
        id_elements = await page.query_selector_all(".id, .idcurrent")
        print(f"Found {len(id_elements)} ID elements")
        for el in id_elements:
            el_id = await el.get_attribute("id")
            el_class = await el.get_attribute("class")
            el_text = await el.text_content()
            print(f"  {el_id}: '{el_text}' class={el_class}")

        # The page might need id0 clicked to select the hitbox
        print("\nClicking id0...")
        try:
            await page.click("#id0")
            await asyncio.sleep(0.5)

            cur_hitbox2 = await page.evaluate("""
                () => {
                    const t1 = t && t.t1;
                    if (!t1) return 'no t1';

                    return {
                        curHitbox: t1.curHitbox,
                        curHitbox_keys: Object.keys(t1.curHitbox || {}),
                        knockback: t1.knockback,
                        hitstun: t1.hitstun,
                    };
                }
            """)
            print(f"After clicking id0: {cur_hitbox2}")
        except Exception as e:
            print(f"id0 click failed: {e}")

        # Maybe we need to look at what element holds hitbox IDs
        print("\nSearching for ID elements in subattack...")
        id_search = await page.evaluate("""
            () => {
                // Look for elements that might be hitbox IDs
                const subattack = document.querySelector('.subattackhighlight');
                if (!subattack) return 'no highlighted subattack';

                // Check children
                const children = [];
                subattack.querySelectorAll('*').forEach(el => {
                    children.push({
                        tag: el.tagName,
                        id: el.id,
                        class: el.className,
                        text: el.textContent.slice(0, 20),
                    });
                });

                return {
                    subattack_id: subattack.id,
                    children: children.slice(0, 10),
                };
            }
        """)
        print(f"Subattack children: {id_search}")

        await browser.close()


if __name__ == "__main__":
    asyncio.run(debug())
