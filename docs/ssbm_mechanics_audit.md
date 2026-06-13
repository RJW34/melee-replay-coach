# SSBM Mechanics Accuracy Audit

This document catalogs mechanical inaccuracies discovered in the MRA codebase and their corrections.

## Critical Issues

### 1. DI Mechanics Misunderstanding (positional_di.py, combo_di.py)

**Problem**: Code assumes optimal DI is "perpendicular to knockback" or "90 degrees from launch angle."

```python
# combo_di.py line ~435 (INCORRECT HEURISTIC)
analyzed.optimal_di_angle = (hit.knockback_angle + 90) % 360
```

**Actual Mechanic**:
- DI shifts the knockback ANGLE by up to ~18 degrees (not 90)
- The direction of shift depends on which way you hold relative to the knockback
- DI perpendicular to knockback gives MAXIMUM angle shift
- DI parallel to knockback gives ZERO angle shift

**Correct Understanding**:
- For a vertical upward launch (90°), DI left or right shifts the angle ~18° in that direction
- The GOAL of survival DI is to shift the trajectory AWAY from the nearest blast zone
- For center-stage upward kills: DI left or right (toward stage center) to avoid ceiling
- For side kills: DI up can help or hurt depending on trajectory

**Fix Required**: The heuristic should consider:
1. Position on stage relative to blast zones
2. The actual optimal direction to shift the launch angle
3. Whether DI-in or DI-away is better for stage positioning

---

### 2. SDI Detection Logic (sdi_analysis.py)

**Problem**: Code checks if stick magnitude > 0.7, but true SDI requires CROSSING the threshold.

```python
# Current (INCORRECT)
SDI_MAGNITUDE_THRESHOLD = 0.7
if magnitude >= self.SDI_MAGNITUDE_THRESHOLD:
    # count as SDI...
```

**Actual Mechanic**:
- SDI occurs when the stick position crosses from <0.7 to >0.7 (any cardinal direction)
- Holding the stick doesn't give continuous SDI
- You can get multiple SDIs per hitlag by wiggling (letting stick return and flicking again)
- SDI moves ~6 units, ASDI moves ~3 units (these values are correct)
- Maximum SDI inputs per hitlag = number of frames of hitlag

**Fix Required**: Track stick position between frames and detect threshold crossings.

---

### 3. V-Cancel Window (vcancel_analysis.py)

**Problem**: Uses fixed 10-frame window.

```python
VCANCEL_WINDOW_FRAMES = 10  # (OVERSIMPLIFIED)
```

**Actual Mechanic**:
- V-Cancel occurs during the "damage fly" animation states
- The window is NOT a fixed frame count
- It depends on the knockback received: window ≈ floor(knockback/3) frames
- V-Cancel halves VERTICAL velocity only (not horizontal)

**Fix Required**: Calculate window based on knockback, or detect state-based (DAMAGE_FLY states).

---

### 4. Multi-Hit Move List (sdi_analysis.py)

**Problem**: Incorrect moves listed as multi-hit.

```python
# INCORRECT
"fox": ["dair", "uair", "shine"],  # shine is NOT multi-hit
```

**Actual Multi-Hit Moves by Character**:
- **Fox**: dair (drill) - YES, uair - NO (single hit), shine - NO (single hit)
- **Falco**: dair (drill) - YES, shine - NO
- **Peach**: dsmash - YES (up to 7 hits), nair - NO
- **Sheik**: fair - NO (single hit), ftilt - NO (though it has lingering hitbox)
- **Falcon**: uair - NO (single hit), gentleman (jab 3) - situational

**Correct Multi-Hit Moves**:
```python
MULTI_HIT_MOVES = {
    "fox": ["dair"],
    "falco": ["dair"],
    "marth": [],  # None
    "sheik": [],  # Fair is single hit
    "falcon": [],  # Uair is single hit
    "puff": [],   # None really
    "peach": ["dsmash"],  # Up to 7 hits
    "icies": ["dsmash", "blizzard"],
    "pikachu": ["dair"],
    "samus": ["nair"],  # 3 hits
}
```

---

### 5. Trajectory Physics Constants (trajectory.py)

**Problem**: Physics constants may be inaccurate.

```python
GRAVITY = 0.13  # Needs verification
KNOCKBACK_DECAY = 0.051  # Needs verification
```

**Verified Melee Physics**:
- Gravity varies by character (Fox: 0.23, Marth: 0.085, Falcon: 0.13)
- Default/average gravity ≈ 0.1 (not 0.13)
- Air friction = 0.02 (correct)
- Terminal velocity varies by character (Fox: 3.4, Marth: 2.2)
- Knockback decay = 0.051 per frame (correct)

**The 0.03 conversion factor** from knockback units to velocity is made up - actual formula:
- Knockback velocity = knockback_units / 10 for initial frames
- More precisely: KB = ((percent/10 + percent*damage/20) * weight_modifier * 1.4 + 18) * kb_growth

---

### 6. CC Mechanics (cc_analysis.py)

**Status**: Mostly correct, but missing detail.

**Actual Mechanic**:
- Crouch canceling multiplies knockback by 0.67 (2/3 reduction)
- Only works while in crouch animation (SQUAT, SQUAT_WAIT, SQUAT_RV)
- CC "breakpoint" is the percent where the reduced knockback still causes tumble
- Some moves ignore CC (grabs, throws, certain specials)

**The breakpoints in code are reasonable approximations.**

---

### 7. Kill Confirm Data (kill_confirms.py)

**Problem**: Static percent ranges don't account for matchup variables.

```python
KillConfirmDefinition("fox", "uair", "usmash", 65, 85, 12, ...)
```

**Reality**:
- Kill confirm windows vary by:
  - Opponent character weight
  - Opponent DI
  - Stage (ceiling/side blastzone positions)
  - Stale move negation
  - Position on stage when hit
- The data is a reasonable starting point but should be marked as approximate

---

## Minor Issues

### 8. Combo Escape Definition (frame_utils.py)

**Status**: Correct - uses slippi-js standard 45-frame rule.

---

### 9. Tech Window

**Not in codebase explicitly, but for reference**:
- Tech input window: 20 frames before landing
- Tech lockout: 40 frames after failed tech input
- Press L, R, or Z to tech

---

## Recommendations

1. **Add character-specific physics data** - Fall speed, gravity, weight all affect calculations
2. **Make DI calculation position-aware** - Use actual stage geometry
3. **Fix SDI to detect threshold crossings** - Not just magnitude checks
4. **Verify trajectory simulation** - Compare against iKneeData or frame advance testing
5. **Note approximations in code comments** - When using heuristics vs verified data
6. **Add matchup dependency to kill confirms** - Weight affects everything

## Priority Fixes

1. SDI threshold crossing detection (HIGH - affects SDI grades)
2. DI heuristic fallback improvement (MEDIUM - calculator handles most cases)
3. Multi-hit move list correction (LOW - cosmetic)
4. V-Cancel window calculation (LOW - 10 frames is reasonable average)
