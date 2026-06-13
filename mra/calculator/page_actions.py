"""
Low-level Playwright page interaction functions for iKneeData calculator.
"""
import asyncio
import math
from typing import Optional, Dict, Any, List
from playwright.async_api import Page

from .page_selectors import (
    CHARACTER_CODES,
    character_selector,
    attack_selector,
    get_attack_id,
    stage_selector,
    PERCENT_INPUT,
    TDI_CENTER,
    CROUCH_CANCEL_BUTTON,
    CROUCH_CANCEL_SWITCH,
    V_CANCEL_BUTTON,
    V_CANCEL_SWITCH,
    CHARGE_FRAMES_INPUT,
    ATTACKER_SCROLL,
)


async def wait_for_calculator_ready(page: Page, timeout: int = 30000) -> bool:
    """Wait for calculator to be interactive.

    Args:
        page: Playwright page
        timeout: Maximum wait time in ms

    Returns:
        True if calculator is ready
    """
    try:
        # Wait for main containers to be visible
        await page.wait_for_selector("#main", state="visible", timeout=timeout)
        await page.wait_for_selector(ATTACKER_SCROLL, state="visible", timeout=timeout)

        # Wait for at least one character to be clickable
        await page.wait_for_selector(".character", state="visible", timeout=timeout)

        # Small delay for JS initialization
        await asyncio.sleep(0.5)
        return True
    except Exception:
        return False


async def select_attacker(page: Page, character: str) -> bool:
    """Select attacker character.

    Args:
        page: Playwright page
        character: MRA character value (e.g., "fox")

    Returns:
        True if successful
    """
    try:
        char_code = CHARACTER_CODES.get(character.lower())
        if not char_code:
            return False

        selector = character_selector(char_code)
        await page.click(selector)
        await asyncio.sleep(0.3)  # Wait for attack list to populate
        return True
    except Exception:
        return False


async def select_victim(page: Page, character: str) -> bool:
    """Select victim character by clicking in the victim dropdown.

    Args:
        page: Playwright page
        character: MRA character value (e.g., "marth")

    Returns:
        True if successful
    """
    try:
        # The victim is selected via dropdown that appears when clicking victim-char area
        # First click to open dropdown
        await page.click("#victim-char")
        await asyncio.sleep(0.2)

        # Find the character in the dropdown
        from .page_selectors import CHARACTER_DISPLAY_NAMES
        display_name = CHARACTER_DISPLAY_NAMES.get(character.lower(), character)

        # The dropdown contains .hbcharselect elements with character names
        # Find and click the right one
        dropdown_items = await page.query_selector_all(".hbcharselect")
        for item in dropdown_items:
            text = await item.text_content()
            if text and text.strip() == display_name:
                await item.click()
                await asyncio.sleep(0.2)
                return True

        # If exact match fails, try contains
        for item in dropdown_items:
            text = await item.text_content()
            if text and display_name.lower() in text.lower():
                await item.click()
                await asyncio.sleep(0.2)
                return True

        return False
    except Exception:
        return False


async def select_attack(page: Page, attacker_code: str, move: str) -> bool:
    """Select an attack/move from the attacker's move list.

    This function handles:
    1. Main attacks (e.g., usmash)
    2. Sub-attacks/hitboxes (e.g., clean, late)
    3. Hitbox IDs (e.g., id0, id1)

    The full selection flow is: attack -> sub-attack -> hitbox ID

    Args:
        page: Playwright page
        attacker_code: The 2-letter attacker code (e.g., "Fx")
        move: MRA move name (e.g., "up_smash")

    Returns:
        True if successful
    """
    try:
        attack_id = get_attack_id(move)
        selector = attack_selector(attack_id)

        # Check if the attack element exists and is for this attacker
        element = await page.query_selector(selector)
        if element:
            classes = await element.get_attribute("class")

            # Check if this is a sub-attack (hitbox) already
            if classes and "subattack" in classes:
                await page.click(selector)
                await asyncio.sleep(0.3)
                # Still need to click hitbox ID
                await _click_hitbox_id(page, attacker_code, attack_id)
                return True

            # Verify this attack belongs to the current attacker
            if classes and attacker_code in classes:
                await page.click(selector)
                await asyncio.sleep(0.3)

                # Check if this attack has sub-attacks (hitboxes)
                # After clicking, sub-attacks appear with class "subattack {attack_id} {char_code}"
                subattacks = await page.query_selector_all(f".subattack.{attack_id}.{attacker_code}")
                if len(subattacks) > 0:
                    # Select the first (usually "clean" or strongest) hitbox
                    # Prefer "clean" over "late" if available
                    subattack_clicked = False
                    for subattack in subattacks:
                        sub_id = await subattack.get_attribute("id")
                        if sub_id == "clean":
                            await subattack.click()
                            await asyncio.sleep(0.3)
                            subattack_clicked = True
                            break

                    # No "clean" found, click the first subattack
                    if not subattack_clicked:
                        await subattacks[0].click()
                        await asyncio.sleep(0.3)

                # Now click hitbox ID (id0) to populate curHitbox data
                await _click_hitbox_id(page, attacker_code, attack_id)
                return True

        # Fallback: try clicking by text content
        attacks = await page.query_selector_all(f".attack.{attacker_code}")
        for attack in attacks:
            text = await attack.text_content()
            if text and text.strip().lower() == attack_id.lower():
                await attack.click()
                await asyncio.sleep(0.3)

                # Check for subattacks
                subattacks = await page.query_selector_all(f".subattack.{attack_id}.{attacker_code}")
                if len(subattacks) > 0:
                    await subattacks[0].click()
                    await asyncio.sleep(0.3)

                # Click hitbox ID
                await _click_hitbox_id(page, attacker_code, attack_id)
                return True

        return False
    except Exception:
        return False


async def _click_hitbox_id(page: Page, attacker_code: str, attack_id: str) -> bool:
    """Click the hitbox ID element with highest damage to get strongest hitbox.

    After selecting an attack and sub-attack, the curHitbox remains empty
    until we click on a specific hitbox ID. This function finds the hitbox
    with the highest damage (e.g., tipper for Marth fsmash).

    Args:
        page: Playwright page
        attacker_code: The 2-letter attacker code (e.g., "Fx")
        attack_id: The attack ID (e.g., "usmash")

    Returns:
        True if successful
    """
    try:
        # Find all hitbox IDs for this character
        ids = await page.query_selector_all(f".id.{attacker_code}")
        if len(ids) == 0:
            return False

        if len(ids) == 1:
            # Only one hitbox, just click it
            await ids[0].click()
            await asyncio.sleep(0.2)
            return True

        # Multiple hitboxes - find the one with highest damage
        # This handles cases like Marth fsmash where tipper (id3) has 20 dmg
        # while sour spots (id0-id2) have 14 dmg
        best_id = None
        best_damage = 0

        for id_el in ids:
            id_attr = await id_el.get_attribute("id")
            await id_el.click()
            await asyncio.sleep(0.15)

            # Check the damage of this hitbox
            damage = await page.evaluate("""
                () => {
                    const t1 = window.t && window.t.t1;
                    if (t1 && t1.curHitbox && t1.curHitbox.dmg) {
                        return t1.curHitbox.dmg;
                    }
                    return 0;
                }
            """)

            if damage > best_damage:
                best_damage = damage
                best_id = id_attr

        # Click the best hitbox again to ensure it's selected
        if best_id:
            await page.click(f"#{best_id}")
            await asyncio.sleep(0.2)
            return True

        # Fallback to id0
        await ids[0].click()
        await asyncio.sleep(0.2)
        return True
    except Exception:
        return False


async def set_percent(page: Page, percent: int) -> bool:
    """Set the damage percentage.

    Args:
        page: Playwright page
        percent: Damage value (0-999)

    Returns:
        True if successful
    """
    try:
        # Clear and fill the percent input
        await page.fill(PERCENT_INPUT, str(percent))
        # Trigger update by pressing Enter
        await page.press(PERCENT_INPUT, "Enter")
        await asyncio.sleep(0.2)
        return True
    except Exception:
        return False


async def select_stage(page: Page, stage: str) -> bool:
    """Select a stage for blastzone calculation.

    Args:
        page: Playwright page
        stage: Stage enum value (e.g., "bf", "fd")

    Returns:
        True if successful
    """
    try:
        selector = stage_selector(stage)
        await page.click(selector)
        await asyncio.sleep(0.3)
        return True
    except Exception:
        return False


async def set_di_angle(page: Page, angle: float, strength: float = 1.0) -> bool:
    """Set DI angle and strength by manipulating the DI pointer.

    Args:
        page: Playwright page
        angle: DI angle in degrees (0-360, where 0 is right, 90 is up)
        strength: DI strength (0.0-1.0)

    Returns:
        True if successful
    """
    try:
        # The DI control is a circular interface where we need to position the pointer
        # The SVG circle has center at (81, 81) with radius for max strength

        # Convert angle to radians (adjusting for SVG coordinate system)
        # In SVG, 0 degrees is right, and angles increase clockwise
        # But the DI angle follows standard math convention (counterclockwise)
        rad = math.radians(angle)

        # Calculate pointer position
        radius = 55 * strength  # Max radius is approximately 55 pixels
        x = 81 + radius * math.cos(rad)
        y = 81 - radius * math.sin(rad)  # Negative because SVG y increases downward

        # Move the pointer by evaluating JS
        success = await page.evaluate(f"""
            () => {{
                const pointer = document.getElementById('tdiSvgPointer');
                if (!pointer) return false;

                // Set the circle position
                pointer.setAttribute('cx', {x});
                pointer.setAttribute('cy', {y});

                // Trigger the DI update event
                const event = new Event('change', {{ bubbles: true }});
                pointer.dispatchEvent(event);

                return true;
            }}
        """)

        if not success:
            # Fallback: try clicking the center button first to reset, then set angle
            await page.click(TDI_CENTER)
            await asyncio.sleep(0.1)

        await asyncio.sleep(0.2)
        return True
    except Exception:
        return False


async def set_crouch_cancel(page: Page, enabled: bool) -> bool:
    """Set crouch cancel toggle.

    Args:
        page: Playwright page
        enabled: Whether to enable crouch cancel

    Returns:
        True if successful
    """
    try:
        switch = await page.query_selector(CROUCH_CANCEL_SWITCH)
        if not switch:
            return False

        current_text = await switch.text_content()
        is_on = current_text and "True" in current_text

        if is_on != enabled:
            await page.click(CROUCH_CANCEL_BUTTON)
            await asyncio.sleep(0.1)

        return True
    except Exception:
        return False


async def set_v_cancel(page: Page, enabled: bool) -> bool:
    """Set V-Cancel toggle.

    Args:
        page: Playwright page
        enabled: Whether to enable V-Cancel

    Returns:
        True if successful
    """
    try:
        switch = await page.query_selector(V_CANCEL_SWITCH)
        if not switch:
            return False

        current_text = await switch.text_content()
        is_on = current_text and "True" in current_text

        if is_on != enabled:
            await page.click(V_CANCEL_BUTTON)
            await asyncio.sleep(0.1)

        return True
    except Exception:
        return False


async def set_smash_charge(page: Page, frames: int) -> bool:
    """Set smash charge frames.

    Args:
        page: Playwright page
        frames: Number of charge frames (0-60)

    Returns:
        True if successful
    """
    try:
        await page.fill(CHARGE_FRAMES_INPUT, str(frames))
        await page.press(CHARGE_FRAMES_INPUT, "Enter")
        await asyncio.sleep(0.1)
        return True
    except Exception:
        return False


async def trigger_trajectory_calculation(page: Page) -> None:
    """Trigger trajectory calculation by unfreezing and moving mouse.

    The iKneeData calculator requires mouse interaction to calculate trajectories.
    We unfreeze the trajectory object and simulate mouse movement.
    """
    try:
        # Unfreeze the trajectory
        await page.evaluate("""
            () => {
                if (window.t && window.t.t1) {
                    window.t.t1.trajFrozen = false;
                }
            }
        """)

        # Get display bounds and move mouse to trigger calculation
        display = await page.query_selector("#display")
        if display:
            box = await display.bounding_box()
            if box:
                # Move to a point on the display to trigger trajectory calc
                await page.mouse.move(
                    box['x'] + box['width'] / 2,
                    box['y'] + box['height'] / 3  # Upper third for upward trajectories
                )
                await asyncio.sleep(0.2)

                # Freeze the trajectory again to lock in the calculation
                await page.evaluate("""
                    () => {
                        if (window.t && window.t.t1) {
                            window.t.t1.trajFrozen = true;
                        }
                    }
                """)
    except Exception:
        pass


async def extract_results(page: Page) -> Dict[str, Any]:
    """Extract calculation results from the page.

    After selecting attack, sub-attack, and hitbox ID, the knockback
    and killFrame are immediately calculated and stored in t.t1.

    IMPORTANT: Do NOT move the mouse after clicking hitbox ID, as this
    changes the trajectory calculation and killFrame value. The killFrame
    calculated immediately after id0 click represents the full trajectory.

    Returns:
        Dict with knockback data including:
        - kills: bool
        - kill_direction: Optional[str]
        - knockback_units: float
        - launch_angle: float
        - hitstun_frames: int
        - damage: float
    """
    try:
        # Extract results directly - no mouse movement needed!
        # The killFrame is correctly calculated after clicking hitbox ID
        result = await page.evaluate("""
            () => {
                const results = {};

                // Get damage from newDamageEdit display
                const damageEl = document.getElementById('newDamageEdit');
                if (damageEl) {
                    results.damage = parseFloat(damageEl.textContent) || 0;
                }

                // Get data from t.t1 object (main trajectory data)
                // This is populated after clicking hitbox ID
                if (window.t && window.t.t1) {
                    const t1 = window.t.t1;
                    results.knockback = t1.knockback || 0;
                    results.hitstun = t1.hitstun || 0;
                    results.killFrame = t1.killFrame;
                    results.grounded = t1.grounded || t1.stayGrounded || false;

                    // Get launch angle from curHitbox
                    if (t1.curHitbox && t1.curHitbox.angle !== undefined) {
                        results.launchAngle = t1.curHitbox.angle;
                    }
                }

                // Check kill indicators
                const knockdownBox = document.getElementById('knockdownBox');
                results.knockdown = knockdownBox &&
                    knockdownBox.style.display !== 'none';

                // Get the trajectory line path (for kill direction analysis)
                const trajLine = document.getElementById('trajLine1');
                if (trajLine) {
                    results.trajPath = trajLine.getAttribute('d');
                }

                // Get stage blastzones
                results.blastzones = {
                    top: parseFloat(document.getElementById('bzTopText')?.textContent) || 200,
                    bottom: parseFloat(document.getElementById('bzBottomText')?.textContent) || -108.8,
                    left: parseFloat(document.getElementById('bzLeftText')?.textContent) || -224,
                    right: parseFloat(document.getElementById('bzRightText')?.textContent) || 224,
                };

                return results;
            }
        """)

        # Determine if the hit kills
        kills = False
        kill_direction = None

        # The killFrame in t.t1 indicates when a kill occurs
        # killFrame > 0 means the trajectory exits a blastzone at that frame
        # killFrame == -1 means no kill
        # killFrame == 1 can be spurious if trajectory wasn't properly calculated
        kill_frame = result.get("killFrame", -1)
        if kill_frame is not None and kill_frame > 1:
            # killFrame > 1 indicates a real kill (frame 1 is often a default/error)
            kills = True
        elif kill_frame == 1:
            # killFrame == 1 might be spurious, check knockback threshold
            # Fox upsmash at 100% has ~261 knockback and kills
            # At lower percents, even with killFrame=1, it shouldn't really kill
            knockback = result.get("knockback", 0)
            if knockback > 200:  # Conservative threshold for kills
                kills = True

        # Try to determine kill direction from trajectory path
        traj_path = result.get("trajPath", "")
        if kills and traj_path and len(traj_path) > 100:
            _, kill_direction = _check_trajectory_kills(
                traj_path, result.get("blastzones", {})
            )

        return {
            "kills": kills,
            "kill_direction": kill_direction,
            "damage": result.get("damage", 0),
            "knockback_units": result.get("knockback", 0),
            "launch_angle": result.get("launchAngle"),
            "hitstun_frames": result.get("hitstun", 0),
            "grounded": result.get("grounded", False),
            "knockdown": result.get("knockdown", False),
            "kill_frame": kill_frame,  # Include for debugging
        }
    except Exception:
        return {
            "kills": False,
            "kill_direction": None,
            "damage": 0,
            "knockback_units": 0,
            "launch_angle": None,
            "hitstun_frames": 0,
            "grounded": False,
            "knockdown": False,
            "kill_frame": None,
        }


def _check_trajectory_kills(traj_path: str, blastzones: Dict) -> tuple:
    """Check if trajectory path exits blastzones.

    The trajectory SVG has a viewport of 4580 x 3188 with center at ~2290, 2050.
    Need to convert to game units based on blastzone values.

    Returns:
        (kills: bool, direction: Optional[str])
    """
    try:
        # Parse path coordinates
        # Format: "M2290 2050 L2350 1950 L2400 1850 ..."
        parts = traj_path.replace("M", "").replace("L", " ").split()

        # Get coordinates as pairs
        coords = []
        for i in range(0, len(parts) - 1, 2):
            try:
                x = float(parts[i])
                y = float(parts[i + 1])
                coords.append((x, y))
            except (ValueError, IndexError):
                continue

        if len(coords) < 2:
            return False, None

        # Get final coordinate
        final_x, final_y = coords[-1]

        # Convert SVG coordinates to game units
        # SVG center is approximately (2290, 2050) which represents (0, 0) in game
        # Need to determine scale factor
        # Based on blastzones: top=200, bottom=-108.8, left=-224, right=224

        # SVG dimensions are 4580 x 3188
        # Stage width in game units: 224 - (-224) = 448
        # Stage height in game units: 200 - (-108.8) = 308.8

        # Assuming SVG maps proportionally:
        svg_center_x = 2290
        svg_center_y = 2050

        # Scale factors (these are approximations)
        # The SVG likely uses a fixed scale
        scale_x = 5.0  # SVG units per game unit (approximate)
        scale_y = 5.0

        game_x = (final_x - svg_center_x) / scale_x
        game_y = (svg_center_y - final_y) / scale_y  # Invert Y

        # Check against blastzones
        bz = blastzones
        top = bz.get("top", 200)
        bottom = bz.get("bottom", -108.8)
        left = bz.get("left", -224)
        right = bz.get("right", 224)

        if game_y > top:
            return True, "top"
        if game_y < bottom:
            return True, "bottom"
        if game_x < left:
            return True, "left"
        if game_x > right:
            return True, "right"

        return False, None
    except Exception:
        return False, None


async def get_available_attacks(page: Page, attacker_code: str) -> List[str]:
    """Get list of all attack IDs for the current attacker.

    Args:
        page: Playwright page
        attacker_code: The 2-letter attacker code (e.g., "Fx")

    Returns:
        List of attack ID strings
    """
    try:
        attacks = await page.evaluate(f"""
            () => {{
                const attacks = document.querySelectorAll('.attack.{attacker_code}');
                return Array.from(attacks).map(a => a.id);
            }}
        """)
        return attacks or []
    except Exception:
        return []


async def check_kills_at_percent(
    page: Page,
    attacker: str,
    victim: str,
    move: str,
    percent: int,
    stage: str = "bf",
    di_angle: Optional[float] = None,
) -> bool:
    """Quick check if a move kills at a given percent.

    This is a convenience function that sets up and checks in one call.

    Returns:
        True if the move kills
    """
    attacker_code = CHARACTER_CODES.get(attacker.lower())
    if not attacker_code:
        return False

    # Set everything up
    await select_attacker(page, attacker)
    await asyncio.sleep(0.2)

    await select_victim(page, victim)
    await asyncio.sleep(0.2)

    await select_attack(page, attacker_code, move)
    await asyncio.sleep(0.2)

    await set_percent(page, percent)
    await asyncio.sleep(0.2)

    if stage != "bf":
        await select_stage(page, stage)
        await asyncio.sleep(0.2)

    if di_angle is not None:
        await set_di_angle(page, di_angle)
        await asyncio.sleep(0.2)

    # Extract and return kill status
    results = await extract_results(page)
    return results.get("kills", False)
