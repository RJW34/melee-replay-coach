# MRA Knowledge Base

This directory contains YAML configuration files that control MRA's analysis behavior. Edit these files to customize detection rules, add character data, and modify feedback messages.

Public example player profiles should use placeholder connect codes unless the code owner has explicitly approved publication.

## Directory Structure

```
knowledge/
├── characters/           # Character-specific data
│   └── fox/
│       ├── frame_data.yaml    # Move properties (hitboxes, lag, etc.)
│       ├── punish_trees.yaml  # Optimal followup flowcharts
│       └── tech_skill.yaml    # Character-specific techniques
├── situations/           # Game state classification
│   └── taxonomy.yaml     # Situation definitions and priorities
├── mistakes/             # Error detection rules
│   ├── universal.yaml    # Common mistakes (L-cancel, tech, DI)
│   └── fox_specific.yaml # Character-specific mistakes
├── matchups/             # Matchup adjustments
│   └── fox_vs_all.yaml   # Matchup-specific rules
└── templates/            # Output formatting
    └── feedback.yaml     # Human-readable message templates
```

## File Reference

### situations/taxonomy.yaml

Defines game situations and their detection rules. Higher priority situations take precedence.

```yaml
situations:
  neutral:
    description: "Neither player has clear advantage"
    detection:
      - both_actionable: true
      - neither_in_hitstun: true
    priority: 0  # Lowest priority (fallback)

  advantage_combo:
    description: "Player has opponent in combo"
    detection:
      - opponent_in_hitstun: true
      - opponent_percent_range: [0, 80]
    priority: 10

  disadvantage_offstage:
    description: "Player is offstage"
    detection:
      - player_offstage: true
      - opponent_onstage: true
    priority: 15
```

### mistakes/universal.yaml

Defines mistake detection rules that apply to all characters.

```yaml
mistakes:
  missed_lcancel:
    description: "Landing lag exceeded L-canceled amount"
    severity: 0.2  # 0.0 = minor, 1.0 = critical
    detection:
      type: "frame_comparison"
      condition: "landing_lag > character.moves[aerial].lcanceled_lag"
    feedback_template: "missed_lcancel"

  missed_tech:
    description: "Hit ground without teching"
    severity: 0.4
    detection:
      type: "state_transition"
      from_states: [TUMBLE, DAMAGE_FALL]
      to_states: [DOWN_FACE_UP, DOWN_FACE_DOWN]
    feedback_template: "missed_tech"

  no_di:
    description: "No stick input during knockback"
    severity: 0.5
    detection:
      type: "input_analysis"
      condition: "stick_magnitude < 0.3 during hitstun"
    feedback_template: "no_di"
```

### characters/fox/frame_data.yaml

Move properties used for detection accuracy.

```yaml
character: fox
weight: 75
fall_speed: 2.8
fast_fall_speed: 3.4

moves:
  nair:
    action_states: [ATTACK_AIR_N]
    total_frames: 45
    hitbox_start: 4
    hitbox_end: 32
    landing_lag: 15
    lcanceled_lag: 7
    autocancels: [[1, 3], [33, 45]]

  shine:
    action_states: [SPECIAL_LW]
    total_frames: 36
    hitbox_start: 1
    hitbox_end: 1
    invuln_frames: [1, 1]
    jump_cancelable: 4
```

### characters/fox/punish_trees.yaml

Optimal followups for punish optimization detection.

```yaml
grab_followups:
  vs_fastfaller:
    - percent_range: [0, 15]
      optimal: "upthrow -> upair"
      expected_damage: 22
    - percent_range: [15, 40]
      optimal: "upthrow -> upair -> upair"
      expected_damage: 35

shine_followups:
  grounded:
    - percent_range: [0, 40]
      optimal: "shine -> wavedash -> grab"
      expected_damage: 12
```

### templates/feedback.yaml

Templates for human-readable output. Variables use `{variable_name}` syntax.

```yaml
templates:
  missed_lcancel: |
    **Missed L-Cancel** @ {timestamp} (Frame {frame})
    - Move: {move_name}
    - Extra lag: {extra_frames} frames
    - Situation: {situation}

  no_di: |
    **No DI** @ {timestamp} (Frame {frame})
    - Stick position: ({stick_x:.2f}, {stick_y:.2f})
    - Recommendation: DI {recommended_direction}

  dropped_punish: |
    **Dropped Punish** @ {timestamp} (Frame {frame})
    - Dealt: {actual_damage:.0f}%
    - Optimal: {optimal_damage:.0f}%
```

## Adding a New Character

1. Create directory: `knowledge/characters/<character>/`
2. Add `frame_data.yaml` with move properties
3. Add `punish_trees.yaml` with optimal followups
4. Optionally add `tech_skill.yaml` for character-specific tech

## Adding a New Mistake Detector

1. Edit `mistakes/universal.yaml` or create `mistakes/<character>_specific.yaml`
2. Define detection rules:
   ```yaml
   my_new_mistake:
     description: "Description for logs"
     severity: 0.3
     detection:
       type: "state_transition"  # or "frame_comparison", "input_analysis"
       # type-specific fields...
     feedback_template: "my_new_mistake"
   ```
3. Add template to `templates/feedback.yaml`
4. Run `mrc validate` to check syntax

## Severity Guidelines

| Range | Meaning | Examples |
|-------|---------|----------|
| 0.0-0.2 | Minor, happens often | Missed L-cancel, slight DI |
| 0.3-0.5 | Moderate, punishable | Missed tech, panic option |
| 0.6-0.8 | Significant, stock-threatening | Dropped edgeguard, bad survival DI |
| 0.9-1.0 | Critical, game-losing | Dropped kill punish, SD |

## Validation

Run `mrc validate` to check all YAML files for:
- Syntax errors
- Missing required fields
- Invalid references
- Schema compliance

```bash
mrc validate
mrc validate -k ./custom-knowledge
```
