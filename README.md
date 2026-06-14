# Melee Replay Coach

A complete Super Smash Bros. Melee replay analysis tool that parses .slp files, detects mistakes, classifies game situations, and provides actionable coaching feedback with integrated knockback calculations.

## Features

### Mistake Detection (8 Detectors)
- **L-Cancel Detection** - Identifies missed L-cancels with extra lag calculation
- **Missed Tech Detection** - Failed techs after tumble, severity scaled by followup damage
- **DI Analysis** - No DI or suboptimal DI during knockback with calculator-verified grading
- **Panic Option Detection** - Defensive options immediately after hitstun
- **Dropped Punish Detection** - Suboptimal damage from openings
- **Dropped Edgeguard Detection** - Opponent recovers for free
- **Dropped Combo Detection** - Combo ends while opponent still in combo percent
- **Predictable Recovery Detection** - Repetitive recovery patterns

### Calculator Integration
- Browser automation for iKneeData.com knockback calculations
- Accurate DI grading (A-F) based on optimal knockback trajectories
- Kill percent calculations for any move/percent/stage combination
- SQLite caching for fast repeated queries

### Output Formats
- Rich CLI summary with color-coded statistics
- JSON export with full typed data
- Markdown reports with educational content
- Frame timestamps for Slippi player review

### GUI
- Streamlit-based web interface
- Tabs for Summary, Mistakes, DI Analysis, Punish Analysis, AI Analysis, Timeline
- Calculator-enhanced analysis toggle
- Export buttons for all formats

## Installation

### Requirements
- Python 3.10+
- Chromium browser for iKneeData calculator integration only

### Basic Installation

```bash
# Clone the repository
git clone https://github.com/RJW34/melee-replay-coach.git
cd melee-replay-coach

# Install with all features
pip install -e ".[all]"

# Install browser support for calculator-enhanced analysis
playwright install chromium
```

### Minimal Installation (analysis only)

```bash
pip install -e .
```

### Optional Dependencies

```bash
# Replay parsing (for .slp files)
pip install -e ".[parsing]"

# GUI
pip install -e ".[gui]"

# AI divergence analysis
pip install -e ".[ml]"

# Development tools
pip install -e ".[dev]"
```

## Usage

### Command Line Interface

```bash
# Basic analysis
mrc analyze game.slp

# With calculator-enhanced DI grading
mrc analyze game.slp --calc-enhanced

# With experimental offline native calculator backend
mrc analyze game.slp --calc-enhanced --calculator-backend native

# With AI divergence analysis
mrc analyze game.slp --ai

# JSON export
mrc analyze game.slp -f json -o analysis.json

# Markdown report
mrc analyze game.slp -f markdown -o report.md

# Frame timestamps for review
mrc analyze game.slp -f timestamps -o moments.txt

# Launch GUI
mrc gui

# Validate knowledge base
mrc validate

# Check calculator backend availability
mrc calc status --backend browser
mrc calc status --backend native
```

The legacy `mra` console command remains available as a compatibility alias while the Python package namespace is still `mra`.

### Python API

```python
from pathlib import Path

from mra.analysis import AnalysisEngine, analyze_game
from mra.parsing import parse_replay

# Basic analysis
game = parse_replay(Path("game.slp"))
result = AnalysisEngine().analyze(game)

# With calculator enhancement
result = analyze_game(
    game,
    calculator_enhanced=True,
    player_character="fox",
    opponent_character="marth",
    stage="battlefield",
)

# Access results
print(f"L-Cancel Rate: {result.stats.lcancel.rate:.1%}")
print(f"Mistakes: {len(result.mistakes)}")
for mistake in result.mistakes[:5]:
    print(f"  - {mistake.description} @ frame {mistake.frame}")
```

### Calculator API

```python
from mra.calculator import BrowserCalculator, CalculatorQuery, Character, Stage

async with BrowserCalculator() as calc:
    # Basic knockback query
    query = CalculatorQuery(
        attacker=Character.FOX,
        victim=Character.MARTH,
        move="usmash",
        percent=68,
        stage=Stage.BATTLEFIELD,
    )
    result = await calc.query(query)
    print(f"Kills: {result.kills}, KB: {result.knockback_units}")

    # Find kill percent
    kill_pct = await calc.find_kill_percent(
        attacker=Character.FOX,
        victim=Character.FOX,
        move="usmash",
        stage=Stage.BATTLEFIELD,
    )
    print(f"Fox usmash kills Fox at {kill_pct.kill_percent_no_di}%")

    # Get optimal DI angle
    optimal = await calc.get_optimal_di(
        attacker=Character.MARTH,
        victim=Character.FOX,
        move="fsmash",
        percent=80,
        stage=Stage.FINAL_DESTINATION,
    )
    print(f"Optimal DI: {optimal}°")

    # Compare actual DI to optimal
    comparison = await calc.compare_di(query, actual_di_angle=45.0)
    print(f"Grade: {comparison.di_grade} - {comparison.grade_explanation}")
```

## DI Grading System

When calculator is available, DI mistakes are graded A-F:

| Grade | Angle Difference | Survival Impact |
|-------|------------------|-----------------|
| A | ≤15° | Excellent, near-optimal |
| B | ≤30° | Good, minor suboptimality |
| C | ≤60° | Acceptable, noticeable impact |
| D | ≤90° | Poor, significant impact |
| F | >90° or no input | Opposite or no DI |

## Mistake Severity

Mistakes are scored 0.0-1.0:

| Mistake Type | Severity Range | Calculation |
|--------------|----------------|-------------|
| Missed L-Cancel | 0.2 (fixed) | Minor, consistent penalty |
| Missed Tech | 0.2-0.8 | Based on followup damage |
| No DI | 0.6 (fixed) | Significant, always costly |
| Bad DI | 0.4-0.6 | Based on angle difference |
| Panic Option | 0.4 (fixed) | Moderate, common mistake |
| Dropped Punish | 0.0-1.0 | missed_damage / 40 |
| Dropped Edgeguard | 0.0-1.0 | opponent_percent / 120 |
| Dropped Combo | 0.3-1.0 | Based on opponent percent |

## Combo-Video Window Export

`mrc analyze` can write a public-safe `combo-highlight-window/v1` JSON sidecar
for non-live downstream planning tools:

```bash
mrc analyze replay.slp --combo-windows-out combo-windows.json
```

The sidecar contains frames, characters, stage, damage, hit count, move names,
scores, and tags. It intentionally omits replay paths, player tags, local paths,
capture artifacts, and runtime commands. Live capture, Dolphin, OBS, ffmpeg, and
HERMES adapter work remain outside this public repo.

## Configuration

### Cache Location
Calculator results are cached in `.mra/calc_cache.db` in the project directory.

### Calculator Backend Selection

`--calc-enhanced` uses the browser-backed iKneeData integration by default. The
experimental native backend is available for offline development and no-browser
smoke tests. It has broad known-value range coverage, but it remains opt-in
until exact browser/native parity is validated against trusted known values.

```yaml
calculator:
  backend: browser  # browser, native, or stub
  native_pal_version: false
```

### Knowledge Base
YAML configuration files in `/knowledge`:
- `characters/<char>/frame_data.yaml` - Move properties
- `characters/<char>/punish_trees.yaml` - Optimal followups
- `situations/taxonomy.yaml` - Situation definitions
- `mistakes/universal.yaml` - Detector configurations
- `templates/feedback.yaml` - Output templates

## Development

### Running Tests

```bash
# Public-release smoke tests
python -m compileall -q mra tests
python -m pytest tests/test_config.py tests/calculator/test_models.py tests/calculator/test_interface.py tests/calculator/test_native.py tests/test_cli_public_surface.py tests/test_calculator_integration.py::TestAnalysisEngineCalculator -q

# Broader no-browser tests
python -m pytest -m "not integration and not replay"

# Integration tests (require browser)
python -m pytest -m integration

# With coverage
pytest --cov=mra --cov-report=html
```

### Type Checking

```bash
mypy mra/
```

### Code Style

```bash
ruff check mra/
ruff format mra/
```

## Public Examples

Sanitized report examples live under `examples/reports/`. They are markdown outputs only; no replay files, private notes, browser caches, or local analysis databases are included.

## Project Structure

```
mra/
├── cli.py                  # CLI entry point
├── config.py               # Configuration
├── parsing/                # .slp parsing (peppi-py)
├── analysis/               # Mistake detectors, situation classifier
├── calculator/             # iKneeData browser automation and experimental native backend
├── knowledge/              # YAML loading/schemas
├── reporting/              # JSON/Markdown generation
└── gui/                    # Streamlit app
```

## Reference Values

Common kill percents (no DI, center stage):

| Attacker | Victim | Move | Stage | Kill % |
|----------|--------|------|-------|--------|
| Fox | Marth | Up Smash | BF | ~68-72% |
| Fox | Fox | Up Smash | BF | ~72-76% |
| Marth | Fox | F-Smash (tipper) | FD | ~75-80% |
| Falcon | Fox | Knee | FD | ~78-82% |
| Fox | Puff | Up Smash | BF | ~55-60% |

## License

MIT

## Contributing

1. Fork the repository
2. Create a feature branch
3. Run tests: `pytest`
4. Submit a pull request
