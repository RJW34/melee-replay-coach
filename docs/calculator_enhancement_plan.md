# Calculator Enhancement Plan

## Executive Summary

The current iKneeData calculator integration provides solid per-hit DI analysis and kill percent tracking. This document outlines enhancements to sophisticate and broaden its capabilities significantly.

---

## Current Architecture Assessment

### Strengths
- Clean abstract interface (CalculatorInterface → BrowserCalculator)
- Efficient SQLite caching with ~1ms lookups
- Good async/sync wrapper pattern
- Proper lazy initialization
- State tracking to avoid redundant queries

### Limitations
- **Per-hit analysis only** - No combo-level DI optimization
- **No CC/ASDI analysis** - Calculator supports it, not wired
- **Kill confirms not tracked** - Missing huge coaching opportunity
- **No batch/pre-computation** - Every matchup starts cold
- **SDI not analyzed** - Multi-hit moves need SDI grading
- **Position-agnostic** - Doesn't factor stage position into DI

---

## Enhancement Roadmap

### Phase 1: Combo DI Analysis

**Problem:** Current system grades DI per-hit, missing the bigger picture of combo escape.

**Solution:** Analyze entire combo sequences for optimal escape points.

```python
@dataclass
class ComboDIAnalysis:
    """Analysis of DI across an entire combo."""
    combo: ComboSequence
    hits: list[HitDIAnalysis]

    # Aggregate stats
    overall_di_grade: str  # A-F
    escape_windows: list[EscapeWindow]
    optimal_escape_frame: int | None
    damage_taken_vs_optimal: float  # Extra damage from bad DI

    # Could have escaped?
    escapable: bool
    escape_difficulty: str  # "trivial", "moderate", "frame-tight"

@dataclass
class EscapeWindow:
    """Window where escape was possible."""
    start_frame: int
    end_frame: int
    escape_method: str  # "DI away", "SDI out", "DI down"
    difficulty: float  # 0-1, higher = harder
    player_action: str  # What player actually did
    optimal_action: str  # What would have escaped
```

**Implementation:**
1. After detecting combo end, replay the sequence
2. For each hit, query calculator with actual DI
3. Identify frames where different DI would escape
4. Grade overall combo defense

---

### Phase 2: Kill Confirm Detection

**Problem:** Players miss kill confirms but analysis doesn't detect this.

**Solution:** Pre-compute kill confirms per character and detect missed opportunities.

```python
@dataclass
class KillConfirm:
    """A guaranteed kill sequence."""
    character: Character
    starter: str  # e.g., "uair"
    followup: str  # e.g., "usmash"
    min_percent: int  # Lowest % this works
    max_percent: int  # Highest % starter still combos
    execution_frames: int  # Window to execute
    di_dependent: bool  # Does DI affect viability?

# Pre-computed database
KILL_CONFIRMS = {
    Character.FOX: [
        KillConfirm("fox", "uair", "usmash", 65, 90, 12, di_dependent=True),
        KillConfirm("fox", "shine", "usmash", 80, 100, 8, di_dependent=False),
        KillConfirm("fox", "uair", "bair", 100, 140, 15, di_dependent=True),
    ],
    Character.MARTH: [
        KillConfirm("marth", "utilt", "tipper_fsmash", 85, 110, 20, di_dependent=True),
        KillConfirm("marth", "uthrow", "tipper_fsmash", 70, 90, 14, di_dependent=False),
    ],
    # ... all characters
}

@dataclass
class MissedKillConfirm:
    """A detected missed kill confirm opportunity."""
    frame: int
    confirm: KillConfirm
    starter_connected: bool
    followup_attempted: str | None  # What they did instead
    opponent_percent: int
    reason_missed: str  # "timing", "wrong_move", "di_read"
```

**Detector Integration:**
```python
class KillConfirmDetector(MistakeDetector):
    def detect(self, game, analyzer, situations, char_data):
        mistakes = []
        for combo in analyzer.combos:
            if not combo.killed:
                # Check if kill confirm was available
                available = self._find_available_confirms(
                    char=game.metadata.player_character,
                    percent=combo.end_percent,
                    hits=combo.hits,
                )
                if available:
                    mistakes.append(MistakeEvent(
                        type=MistakeType.MISSED_KILL_CONFIRM,
                        frame=combo.end_frame,
                        severity=0.7,
                        description=f"Kill confirm available: {available[0].starter} → {available[0].followup}",
                    ))
        return mistakes
```

---

### Phase 3: Pre-computed Matchup Database

**Problem:** First analysis of any matchup requires many slow browser queries.

**Solution:** Pre-generate comprehensive matchup data for all top-tier matchups.

```python
@dataclass
class MatchupDatabase:
    """Complete calculator data for a matchup."""
    player: Character
    opponent: Character
    stage: Stage

    # Kill data
    player_kill_moves: dict[str, KillMoveData]
    opponent_kill_moves: dict[str, KillMoveData]

    # DI data (by percent range)
    di_recommendations: dict[str, dict[int, DIRecommendation]]

    # Kill confirms
    player_confirms: list[KillConfirm]
    opponent_confirms: list[KillConfirm]

    # Crouch cancel data
    cc_windows: dict[str, int]  # move → max CC percent

    # Metadata
    generated_at: datetime
    calculator_version: str

@dataclass
class KillMoveData:
    move: str
    kill_percent_no_di: int
    kill_percent_optimal_di: int
    optimal_di_angle: float
    kill_direction: str
    # Position-adjusted kill percents
    center_kill_percent: int
    corner_kill_percent: int
    platform_kill_percent: int

@dataclass
class DIRecommendation:
    """DI recommendation for a specific move at a percent range."""
    move: str
    percent_range: tuple[int, int]
    survival_di_angle: float
    combo_di_angle: float  # DI to escape combos
    stage_position_matters: bool
    notes: str
```

**Generator:**
```python
class MatchupDatabaseGenerator:
    """Generate complete matchup databases."""

    async def generate(
        self,
        player: Character,
        opponent: Character,
        stage: Stage,
    ) -> MatchupDatabase:
        db = MatchupDatabase(player, opponent, stage, ...)

        # Generate all kill data
        for move in self.get_kill_moves(player):
            db.player_kill_moves[move] = await self._compute_kill_data(
                player, opponent, move, stage
            )

        for move in self.get_kill_moves(opponent):
            db.opponent_kill_moves[move] = await self._compute_kill_data(
                opponent, player, move, stage
            )

        # Generate DI recommendations per move/percent
        for move in db.opponent_kill_moves:
            for percent in range(0, 200, 5):
                db.di_recommendations[move][percent] = await self._compute_di(
                    opponent, player, move, percent, stage
                )

        # Generate CC windows
        for move in self.get_ccable_moves(opponent):
            db.cc_windows[move] = await self._find_cc_breakpoint(
                opponent, player, move, stage
            )

        return db
```

**Storage Strategy:**
```
.mra/
├── calc_cache.db          # Per-query cache
└── matchup_data/
    ├── fox_vs_marth_bf.json
    ├── fox_vs_marth_fd.json
    ├── fox_vs_falco_bf.json
    └── ...
```

**CLI Integration:**
```bash
# Pre-generate matchup data
mra calc warmup fox marth --all-stages

# Analysis uses pre-computed data (instant)
mra analyze game.slp --calc-enhanced  # No browser needed!
```

---

### Phase 4: Crouch Cancel Analysis

**Problem:** Calculator supports CC but it's not used for analysis.

**Solution:** Detect CC opportunities and grade CC usage.

```python
@dataclass
class CCOpportunity:
    """Frame where crouch cancel was viable."""
    frame: int
    incoming_move: str
    cc_breakpoint: int  # Max % where CC works
    player_percent: int
    player_crouching: bool
    result: str  # "cc_success", "cc_missed", "too_high_percent"

class CCAnalyzer:
    """Analyze crouch cancel opportunities."""

    def analyze(
        self,
        game: ParsedGame,
        calculator: CalculatorInterface,
    ) -> list[CCOpportunity]:
        opportunities = []

        for frame in game.frames:
            if self._is_getting_hit(frame):
                move = self._detect_incoming_move(frame)

                # Query CC breakpoint
                cc_percent = calculator.get_cc_breakpoint_sync(
                    attacker=game.metadata.opponent_character,
                    victim=game.metadata.player_character,
                    move=move,
                    stage=game.metadata.stage,
                )

                if frame.player.percent <= cc_percent:
                    opportunities.append(CCOpportunity(
                        frame=frame.frame,
                        incoming_move=move,
                        cc_breakpoint=cc_percent,
                        player_percent=frame.player.percent,
                        player_crouching=self._was_crouching(frame),
                        result=self._determine_result(frame, cc_percent),
                    ))

        return opportunities
```

**Calculator Extension:**
```python
# Add to CalculatorInterface
async def get_cc_breakpoint(
    self,
    attacker: Character,
    victim: Character,
    move: str,
    stage: Stage,
) -> int:
    """Find max percent where crouch cancel is effective."""
    # Binary search for CC threshold
    low, high = 0, 100
    while low < high:
        mid = (low + high + 1) // 2
        result = await self.query(CalculatorQuery(
            attacker=attacker,
            victim=victim,
            move=move,
            percent=mid,
            stage=stage,
            crouch_cancel=True,
        ))
        if result and result.hitstun_frames <= 10:  # CC threshold
            low = mid
        else:
            high = mid - 1
    return low
```

---

### Phase 5: SDI Optimization

**Problem:** Multi-hit moves benefit from SDI but it's not analyzed.

**Solution:** Track SDI inputs and grade effectiveness.

```python
@dataclass
class SDIAnalysis:
    """SDI analysis for a multi-hit move."""
    move: str
    hit_count: int
    sdi_inputs: list[SDIInput]

    # Grading
    sdi_grade: str  # A-F
    optimal_direction: float  # Angle to escape
    actual_effectiveness: float  # 0-1

    # Impact
    escaped_early: bool
    hits_avoided: int
    damage_saved: float

@dataclass
class SDIInput:
    frame: int
    stick_x: float
    stick_y: float
    angle: float
    magnitude: float
    effectiveness: float  # How much it moved position

MULTI_HIT_MOVES = {
    Character.FOX: ["dair", "drill"],  # Fox drill
    Character.MARTH: [],
    Character.PEACH: ["dsmash", "nair"],
    Character.SHEIK: ["ftilt", "fair"],
    # ...
}

class SDIAnalyzer:
    def analyze_multihit(
        self,
        game: ParsedGame,
        hit_sequence: list[Hit],
    ) -> SDIAnalysis:
        # Track stick inputs during hitstun
        sdi_inputs = []
        for frame_num in range(hit_sequence[0].frame, hit_sequence[-1].frame):
            frame = game.get_frame(frame_num)
            if self._in_hitstun(frame):
                sdi_inputs.append(SDIInput(
                    frame=frame_num,
                    stick_x=frame.player.joystick_x,
                    stick_y=frame.player.joystick_y,
                    angle=self._calculate_angle(frame),
                    magnitude=self._calculate_magnitude(frame),
                    effectiveness=self._calculate_sdi_movement(frame),
                ))

        # Determine optimal SDI direction
        optimal = self._get_optimal_sdi_direction(hit_sequence)

        # Grade SDI
        grade = self._grade_sdi(sdi_inputs, optimal)

        return SDIAnalysis(
            move=hit_sequence[0].move_name,
            hit_count=len(hit_sequence),
            sdi_inputs=sdi_inputs,
            sdi_grade=grade,
            optimal_direction=optimal,
            actual_effectiveness=self._calculate_total_effectiveness(sdi_inputs),
            escaped_early=self._did_escape_early(hit_sequence),
            hits_avoided=self._calculate_avoided_hits(hit_sequence),
            damage_saved=self._calculate_saved_damage(hit_sequence),
        )
```

---

### Phase 6: Stage-Aware DI Recommendations

**Problem:** DI recommendations don't account for stage position.

**Solution:** Factor position into DI analysis.

```python
@dataclass
class PositionalDIRecommendation:
    """DI recommendation based on stage position."""
    base_angle: float  # Default optimal angle

    # Position adjustments
    center_stage_angle: float
    left_corner_angle: float
    right_corner_angle: float
    near_ledge_angle: float
    on_platform_angle: float

    # Kill thresholds by position
    center_kill_percent: int
    corner_kill_percent: int  # Usually lower

    # Notes
    position_critical: bool  # Does position matter a lot?
    explanation: str

def get_positional_di(
    calculator: CalculatorInterface,
    attacker: Character,
    victim: Character,
    move: str,
    percent: int,
    stage: Stage,
    x_position: float,
    y_position: float,
) -> PositionalDIRecommendation:
    """Get DI recommendation factoring in stage position."""

    # Determine position zone
    zone = classify_position(x_position, y_position, stage)

    # Get base DI
    base = calculator.get_optimal_di_sync(...)

    # Adjust for position
    if zone == "left_corner":
        # In left corner, DI toward center (right)
        adjusted = adjust_for_corner(base, "left")
    elif zone == "right_corner":
        adjusted = adjust_for_corner(base, "right")
    elif zone == "near_blast_zone":
        # Near blast zone, survival DI is critical
        adjusted = get_survival_di(base, blast_zone_direction)
    else:
        adjusted = base

    return PositionalDIRecommendation(
        base_angle=base,
        center_stage_angle=base,
        left_corner_angle=...,
        right_corner_angle=...,
        position_critical=(zone != "center"),
        explanation=generate_explanation(zone, base, adjusted),
    )
```

---

## Implementation Priority

| Phase | Feature | Impact | Effort | Priority |
|-------|---------|--------|--------|----------|
| 3 | Pre-computed Matchup DB | Very High | Medium | **P0** |
| 2 | Kill Confirm Detection | High | Medium | **P1** |
| 1 | Combo DI Analysis | High | High | **P1** |
| 4 | CC Analysis | Medium | Low | **P2** |
| 6 | Positional DI | Medium | Medium | **P2** |
| 5 | SDI Optimization | Medium | High | **P3** |

---

## Quick Wins (Immediate Implementation)

### 1. Enable CC in Queries
Already supported by calculator, just wire it:

```python
# In page_actions.py - already exists
async def set_crouch_cancel(page: Page, enabled: bool) -> bool:
    ...

# Add to CalculatorQuery usage in detectors
query = CalculatorQuery(
    ...,
    crouch_cancel=True,  # Just need to pass this!
)
```

### 2. Expose V-Cancel Analysis
Same pattern - already supported:

```python
# V-cancel (ASDI down) analysis
query = CalculatorQuery(
    ...,
    v_cancel=True,
)
```

### 3. Add Smash Charge Analysis
For charged smashes (timing analysis):

```python
# Detect fully charged smash
if is_charged_smash(move):
    query = CalculatorQuery(
        ...,
        smash_charge_frames=60,  # Full charge
    )
```

### 4. Trajectory Extraction
Calculator returns trajectories but they're not used:

```python
# In KnockbackResult
trajectory: Optional[List[Tuple[float, float]]]

# Could visualize:
# - Draw trajectory on stage diagram
# - Show DI influence on path
# - Animate in reports
```

---

## Metrics for Success

1. **Analysis Speed**
   - Target: <5 seconds for cached matchup analysis
   - Current: ~50 seconds first run, ~15 seconds cached

2. **Coverage**
   - Target: 100% of DI situations get calculator-verified grades
   - Current: ~60% (fallback to heuristic common)

3. **Actionability**
   - Target: Every mistake has specific numeric improvement
   - Current: Many mistakes have generic descriptions

4. **Coaching Value**
   - Target: Identify 3+ specific improvement areas per game
   - Current: Identifies mistakes but not always actionable

---

## Conclusion

The calculator infrastructure is solid but underutilized. The highest-impact improvement is **pre-computing matchup databases** to eliminate cold-start latency. Combined with **kill confirm detection** and **combo-level DI analysis**, this would transform MRA from a good analysis tool into an elite coaching system.

The calculator already supports CC, V-cancel, and smash charging - we just need to wire these into the analysis pipeline. This is low-hanging fruit for immediate improvement.
