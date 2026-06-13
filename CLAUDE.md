# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

Melee Replay Analyzer (MRA) - A complete SSBM replay analysis tool that parses .slp files, detects mistakes, classifies game situations, and provides actionable coaching feedback with integrated knockback calculations.

This repository merges:
- **Core Analysis Engine**: .slp parsing, 8 mistake detectors, situation classification, AI divergence analysis
- **iKneeData Calculator**: Browser automation for knockback/kill percent calculations via Playwright

## Build & Run Commands

```bash
# Install dependencies
pip install -e ".[all]"
playwright install chromium

# Run CLI
mra analyze game.slp                    # Basic analysis
mra analyze game.slp --ai               # With AI divergence
mra analyze game.slp -f json -o out.json # JSON export
mra gui                                  # Launch Streamlit GUI
mra validate                             # Validate knowledge base

# Run tests
pytest                                   # All tests
pytest -k "lcancel"                      # Specific tests
pytest tests/calculator/ -m integration  # Calculator integration tests

# Type checking
mypy mra/
```

## Architecture

```
mra/
├── cli.py                  # CLI entry point (click-based)
├── config.py               # Configuration loading
├── parsing/
│   ├── slippi.py           # peppi-py wrapper (Arrow columnar data)
│   ├── types.py            # Frame data types (Pydantic)
│   ├── action_states.py    # Melee action state enums
│   └── stages.py           # Stage geometry
├── analysis/
│   ├── engine.py           # Main orchestrator
│   ├── frame_utils.py      # Frame analysis (45-frame combo rule)
│   ├── situations.py       # Situation classifier
│   ├── mistakes.py         # 8 detectors
│   ├── divergence.py       # AI comparison
│   └── input_quality.py    # DI/SDI analysis
├── calculator/             # iKneeData integration
│   ├── interface.py        # Abstract CalculatorInterface
│   ├── models.py           # CalculatorQuery, KnockbackResult, etc.
│   ├── browser.py          # BrowserCalculator (Playwright automation)
│   ├── page_selectors.py   # DOM selectors for iKneeData.com
│   ├── page_actions.py     # Low-level page interactions
│   ├── cache.py            # SQLite caching (.mra/calc_cache.db)
│   └── mappings.py         # Move name translations
├── knowledge/
│   ├── loader.py           # YAML loading
│   └── schemas.py          # Pydantic validation
├── reporting/
│   ├── templates.py        # Template engine for feedback
│   ├── markdown.py         # Markdown report generation
│   └── json_export.py      # JSON export
└── gui/
    ├── app.py              # Streamlit entry
    └── pages/              # home, report, settings
```

## Key Integration Points

### Calculator Module
The calculator provides knockback data, kill percents, and DI grading:

```python
from mra.calculator import BrowserCalculator, CalculatorQuery, Character, Stage

async with BrowserCalculator() as calc:
    result = await calc.query(CalculatorQuery(
        attacker=Character.FOX,
        victim=Character.MARTH,
        move="usmash",
        percent=68,
        stage=Stage.BATTLEFIELD,
    ))
    print(f"Kills: {result.kills}, Knockback: {result.knockback_units}")

# Sync wrapper for integration with analysis engine
result = calc.query_sync(query)
```

### Async/Sync Integration
BrowserCalculator is async but provides `*_sync()` wrappers that use ThreadPoolExecutor:
- `query_sync()`, `find_kill_percent_sync()`, `get_optimal_di_sync()`, `compare_di_sync()`

### Cache Location
Calculator results cache to `.mra/calc_cache.db` in the project directory (not user home).

## Mistake Detectors (8 total)

1. **LCancelDetector** - Missed L-cancels with extra lag calculation
2. **MissedTechDetector** - Failed techs after tumble (severity scaled by followup damage)
3. **NoDIDetector** - Lack of stick input or suboptimal DI during knockback
   - **Calculator-enhanced**: When calculator available, provides accurate DI grading
   - Distinguishes NO_DI (no input) vs BAD_DI (wrong direction)
   - Outputs: actual angle, optimal angle, DI grade (A-F), grade explanation
4. **PanicOptionDetector** - Defensive options immediately after hitstun
5. **DroppedPunishDetector** - Suboptimal damage from openings (with punish trees)
6. **DroppedEdgeguardDetector** - Opponent recovers for free (severity scaled by %)
7. **DroppedComboDetector** - Combo ends while opponent still in combo percent
8. **PredictableRecoveryDetector** - Repetitive recovery patterns

### Calculator Integration for Detectors

```python
from mra.analysis.mistakes import create_default_registry
from mra.calculator import BrowserCalculator

# Create calculator-enhanced detector registry
async with BrowserCalculator() as calc:
    registry = create_default_registry(
        calculator=calc,
        player_character="fox",
        opponent_character="marth",
        stage="bf",
    )
    mistakes = registry.detect_all(game, analyzer, situations)
```

## Knowledge Base

YAML files in `/knowledge`:
- `characters/fox/frame_data.yaml` - Move properties
- `characters/fox/punish_trees.yaml` - Optimal followups
- `situations/taxonomy.yaml` - Situation definitions
- `mistakes/universal.yaml` - Detector configs
- `templates/feedback.yaml` - Output templates

## Data Flow

1. **Parse**: peppi-py reads .slp → Arrow arrays
2. **Convert**: Extract per-frame PlayerState with controller inputs
3. **Classify**: Assign situation labels (neutral, advantage, disadvantage)
4. **Detect**: Run 8 mistake detectors
5. **Analyze**: AI divergence + input quality (optional)
6. **Calculate**: Query iKneeData for DI grades/kill percents (via calculator)
7. **Report**: Aggregate stats, format output via templates

## Calculator Reference Values

| Attacker | Victim | Move | Stage | Kill % (No DI) |
|----------|--------|------|-------|----------------|
| Fox | Marth | Up Smash | BF | ~68-72% |
| Fox | Fox | Up Smash | BF | ~72-76% |
| Marth | Fox | F-Smash (tipper) | FD | ~75-80% |
| Falcon | Fox | Knee | FD | ~78-82% |
| Fox | Puff | Up Smash | BF | ~55-60% |

## DI Grading

- **A**: Angle diff ≤15°, survival diff ≤5%
- **B**: Angle diff ≤30°, survival diff ≤10%
- **C**: Angle diff ≤60°, survival diff ≤20%
- **D**: Angle diff ≤90° or survival diff ≤30%
- **F**: Opposite or no DI input

## Accuracy & Detection Thresholds

### Detection Thresholds (Configurable)

| Detector | Threshold | Description |
|----------|-----------|-------------|
| L-Cancel | 1 frame tolerance | Flags if actual_lag > expected + 1 |
| No DI | magnitude < 0.3 | Stick must exceed this to count as DI |
| Weak DI | magnitude < 0.7 | Between 0.3-0.7 is weak DI |
| Panic Option | 5 frames | Window after hitstun exit |
| Dropped Punish | < 60% expected | Ratio of actual vs optimal damage |
| Dropped Edgeguard | 40% min | Opponent percent threshold |
| Dropped Combo | < 80% | Opponent still comboable below this |
| Predictable Recovery | 80% same | Pattern detection threshold |

### Severity Calculation

| Mistake Type | Severity Formula |
|--------------|------------------|
| Missed L-Cancel | Fixed: 0.2 (MINOR) |
| Missed Tech | 0.2-0.8 based on followup damage |
| No DI | Fixed: 0.6 (SIGNIFICANT) |
| Bad DI | 0.4-0.6 based on angle difference |
| Panic Option | Fixed: 0.4 (MODERATE) |
| Dropped Punish | min(1.0, missed_damage / 40) |
| Dropped Edgeguard | min(1.0, opponent_percent / 120) |
| Dropped Combo | max(0.3, 1.0 - opponent_percent / 80) |

### Output Data Accuracy

**Calculator-Verified Data** (when `calculator_verified=True` in MistakeEvent):
- `optimal_di_angle`: Actual optimal angle from knockback trajectory
- `di_grade`: Accurate comparison (A-F) with survival difference
- `grade_explanation`: Human-readable explanation

**Heuristic Data** (when calculator unavailable):
- `optimal_di_angle`: Approximated as "away from opponent"
- `di_grade`: Not calculated (None)
- Uses simple stick magnitude thresholds

### MistakeEvent Output Structure

```python
MistakeEvent:
  type: MistakeType           # NO_DI, BAD_DI, MISSED_LCANCEL, etc.
  frame: int                  # Frame number when mistake occurred
  severity: float             # 0.0-1.0 severity score
  description: str            # Human-readable description
  situation: Situation        # Game situation at time of mistake
  calculator_verified: bool   # True if calculator was used

  # Typed context (based on mistake type)
  di_context: DIContext       # For DI mistakes
    stick_x, stick_y: float   # Actual stick position
    stick_magnitude: float    # 0.0-1.0 magnitude
    recommended_direction: str # "90° (calculator-verified)" or "left (away)"
    knockback_angle: float    # Optimal angle for DI
    di_effectiveness: float   # 0.0-1.0 how effective DI was

  # Detail dict for extended data
  details: dict
    actual_di_angle: float    # Player's DI angle
    optimal_di_angle: float   # Best DI angle
    di_grade: str             # "A", "B", "C", "D", "F"
    grade_explanation: str    # Why this grade
    hitstun_duration: int     # Frames in hitstun
    percent_when_hit: float   # Damage % when hit
    opponent_move: str        # Move that hit player
    calculator_verified: bool # Data source indicator
```

## Analysis Output Formats

### CLI Summary (default)
Human-readable console output with Rich formatting:
- Color-coded statistics (green ≥90%, yellow ≥70%, red <70%)
- Mistake list sorted by severity
- Input quality metrics
- Key moments with timestamps

### JSON Export
Full AnalysisResult serialized with all typed contexts:
```bash
mra analyze game.slp -f json -o output.json
```

### Markdown Report
Narrative format with educational content:
```bash
mra analyze game.slp -f markdown -o report.md
```

### Timestamps
Plain text frame timestamps for Slippi player:
```bash
mra analyze game.slp -f timestamps -o moments.txt
```

## Analysis Engine Integration

### Basic Usage

```python
from mra.analysis import AnalysisEngine, analyze_game
from mra.parsing import parse_replay

# Basic analysis (no calculator)
game = parse_replay("game.slp")
result = AnalysisEngine().analyze(game)

# With calculator enhancement
result = analyze_game(
    game,
    calculator_enhanced=True,
    player_character="fox",
    opponent_character="marth",
    stage="battlefield",
)
```

### AnalysisEngine Configuration

```python
engine = AnalysisEngine(
    knowledge_base=kb,              # YAML knowledge base
    enable_ai_analysis=False,       # AI divergence analysis
    calculator_enhanced=True,       # iKneeData integration
    player_character="fox",         # For calculator queries
    opponent_character="marth",
    stage="bf",
)
```

### Engine Data Flow

```
AnalysisEngine.analyze(game)
├── FrameAnalyzer → aerials, combos, techs
├── SituationClassifier → advantage/disadvantage/neutral
├── DetectorRegistry.detect_all() → MistakeEvent list
│   └── NoDIDetector (if calculator_enhanced)
│       └── Queries iKneeData for optimal DI
│       └── Grades actual vs optimal (A-F)
├── InputQualityAnalyzer → DI/SDI stats
├── NeutralAnalyzer → neutral patterns
└── Returns: AnalysisResult
```

## GUI Integration

### Calculator Toggle

The Streamlit GUI includes calculator enhancement:

```
Home Page → "Enable Calculator Enhancement" checkbox
    ↓
Analysis runs with AnalysisEngine(calculator_enhanced=True)
    ↓
Report Page → "Calculator: Active" or "Heuristic" indicator
    ↓
DI Analysis Tab → Grade distribution, angle comparisons
```

### GUI Pages

1. **Home** (`pages/home.py`): Upload, character selection, calculator toggle
2. **Report** (`pages/report.py`): Tabs for Summary, Mistakes, DI Analysis, Punish, AI, Timeline
3. **Settings** (`pages/settings.py`): Knowledge base path, AI model path

### DI Analysis Tab

When calculator is available:
- DI grade distribution chart (A-F)
- Calculator-verified vs heuristic badge
- Angle difference visualization
- Grade explanations for each mistake

## Testing

### Test Structure

```
tests/
├── calculator/
│   ├── test_browser_calculator.py  # Integration tests (require browser)
│   ├── test_cache.py               # SQLite cache tests
│   ├── test_interface.py           # Abstract interface tests
│   ├── test_known_values.py        # Kill percent validation
│   └── test_models.py              # Pydantic model tests
├── test_calculator_integration.py   # Full pipeline integration
├── test_engine.py                   # AnalysisEngine tests
├── test_mistakes.py                 # Detector tests
└── ...
```

### Running Tests

```bash
# All unit tests (fast, no browser)
pytest -m "not integration"

# Integration tests (require browser, network)
pytest -m integration

# Specific test file
pytest tests/test_calculator_integration.py -v

# With coverage
pytest --cov=mra --cov-report=html
```

### Test Markers

- `@pytest.mark.integration`: Requires Playwright browser and network
- Tests without markers are unit tests (fast, isolated)

## Development Guidelines

### Adding a New Detector

1. Create detector class in `mra/analysis/mistakes.py`:
   ```python
   class MyDetector(MistakeDetector):
       def detect(self, game, analyzer, situations, character_data=None):
           mistakes = []
           # Detection logic
           return mistakes
   ```

2. Register in `create_default_registry()`:
   ```python
   registry.register(MyDetector())
   ```

3. Add tests in `tests/test_mistakes.py`

### Calculator-Enhanced Detector

```python
class MyCalculatorDetector(MistakeDetector):
    def __init__(self, calculator=None, **kwargs):
        self.calculator = calculator

    def detect(self, game, analyzer, situations, character_data=None):
        if self.calculator and self.calculator.is_available():
            # Use accurate knockback data
            result = self.calculator.query_sync(query)
        else:
            # Fallback to heuristics
            pass
```

### Report Templates

Markdown report uses template functions in `mra/reporting/markdown.py`:
- `_get_lcancel_assessment()`: L-cancel narrative
- `_get_di_assessment()`: DI quality narrative
- `_get_di_grade_breakdown()`: Calculator-verified grade table
- `_get_kill_percent_section()`: Missed kill confirms

### JSON Export Structure

```json
{
  "metadata": { "player_character": "FOX", ... },
  "stats": { "lcancel": {...}, "tech": {...}, "punish": {...} },
  "mistakes": [
    {
      "type": "no_di",
      "calculator_verified": true,
      "calculator_data": {
        "di_grade": "F",
        "optimal_di_angle": 90.0,
        "actual_di_angle": null
      }
    }
  ],
  "calculator_summary": {
    "calculator_verified_count": 15,
    "di_grade_distribution": {"A": 2, "B": 3, "F": 10}
  }
}
