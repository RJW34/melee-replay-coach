"""Scouting report data structures.

Contains dataclasses for representing matchup knowledge:
- Kill thresholds for moves
- Crouch cancel windows
- Kill confirm routes
- Complete matchup scouting reports
"""
from dataclasses import dataclass, field
from datetime import datetime

from mra.calculator.models import Character, Stage


@dataclass
class KillThreshold:
    """Kill percent data for a specific move.

    Represents when a move becomes lethal, both with and without DI.
    """

    move: str
    kill_percent_no_di: int
    kill_percent_optimal_di: int
    optimal_di_angle: float
    position: str = "center"  # center, ledge, platform

    @property
    def di_effectiveness(self) -> int:
        """Percent saved by optimal DI."""
        return self.kill_percent_optimal_di - self.kill_percent_no_di

    def kills_at(self, percent: float, has_optimal_di: bool = False) -> bool:
        """Check if this move kills at given percent."""
        threshold = (
            self.kill_percent_optimal_di if has_optimal_di else self.kill_percent_no_di
        )
        return percent >= threshold

    def to_dict(self) -> dict:
        """Serialize to dictionary."""
        return {
            "move": self.move,
            "kill_percent_no_di": self.kill_percent_no_di,
            "kill_percent_optimal_di": self.kill_percent_optimal_di,
            "optimal_di_angle": self.optimal_di_angle,
            "position": self.position,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "KillThreshold":
        """Deserialize from dictionary."""
        return cls(
            move=data["move"],
            kill_percent_no_di=data["kill_percent_no_di"],
            kill_percent_optimal_di=data["kill_percent_optimal_di"],
            optimal_di_angle=data["optimal_di_angle"],
            position=data.get("position", "center"),
        )


@dataclass
class CCWindow:
    """Crouch cancel effectiveness window for a move.

    Represents the percent range where crouch canceling is effective
    against a specific move.
    """

    move: str
    max_percent: int  # CC stops working above this
    recommended_punish: str = ""
    punish_damage: float = 0.0

    def is_effective_at(self, percent: float) -> bool:
        """Check if CC is effective at this percent."""
        return percent <= self.max_percent

    def to_dict(self) -> dict:
        """Serialize to dictionary."""
        return {
            "move": self.move,
            "max_percent": self.max_percent,
            "recommended_punish": self.recommended_punish,
            "punish_damage": self.punish_damage,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "CCWindow":
        """Deserialize from dictionary."""
        return cls(
            move=data["move"],
            max_percent=data["max_percent"],
            recommended_punish=data.get("recommended_punish", ""),
            punish_damage=data.get("punish_damage", 0.0),
        )


@dataclass
class KillConfirmRoute:
    """A true combo route that leads to kill.

    Represents a guaranteed combo sequence that results in a kill
    within a specific percent window.
    """

    starter: str  # "grab", "shine", "uptilt"
    sequence: list[str] = field(default_factory=list)  # ["uthrow", "uair"]
    min_percent: int = 0  # Works starting at
    max_percent: int = 999  # Stops working at (opponent escapes)
    kill_percent: int = 0  # Kills starting at
    position_requirement: str = "anywhere"  # "anywhere", "near_platform", "center"

    def works_at(self, percent: float) -> bool:
        """Check if this confirm works at given percent."""
        return self.min_percent <= percent <= self.max_percent

    def kills_at(self, percent: float) -> bool:
        """Check if this confirm kills at given percent."""
        return self.works_at(percent) and percent >= self.kill_percent

    def to_dict(self) -> dict:
        """Serialize to dictionary."""
        return {
            "starter": self.starter,
            "sequence": self.sequence,
            "min_percent": self.min_percent,
            "max_percent": self.max_percent,
            "kill_percent": self.kill_percent,
            "position_requirement": self.position_requirement,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "KillConfirmRoute":
        """Deserialize from dictionary."""
        return cls(
            starter=data["starter"],
            sequence=data.get("sequence", []),
            min_percent=data.get("min_percent", 0),
            max_percent=data.get("max_percent", 999),
            kill_percent=data.get("kill_percent", 0),
            position_requirement=data.get("position_requirement", "anywhere"),
        )


@dataclass
class MatchupScoutingReport:
    """Complete pre-game knowledge for a character matchup.

    Contains all strategically relevant information about a matchup
    on a specific stage, including kill thresholds, CC windows,
    and kill confirm routes.
    """

    player: Character
    opponent: Character
    stage: Stage
    generated_at: datetime
    calculator_verified: bool = True

    # YOUR kill options (offensive)
    kill_moves: list[KillThreshold] = field(default_factory=list)
    kill_confirms: list[KillConfirmRoute] = field(default_factory=list)

    # THEIR kill options (defensive - what to respect)
    opponent_kill_moves: list[KillThreshold] = field(default_factory=list)

    # Neutral tools
    cc_windows: list[CCWindow] = field(default_factory=list)

    # Derived thresholds (computed on access)
    @property
    def danger_percent(self) -> int:
        """Earliest percent opponent can kill you (no DI)."""
        if not self.opponent_kill_moves:
            return 999
        return min(k.kill_percent_no_di for k in self.opponent_kill_moves)

    @property
    def critical_percent(self) -> int:
        """Percent where opponent kills you even with optimal DI."""
        if not self.opponent_kill_moves:
            return 999
        return min(k.kill_percent_optimal_di for k in self.opponent_kill_moves)

    @property
    def your_earliest_kill(self) -> int:
        """Earliest percent you can kill opponent (no DI)."""
        if not self.kill_moves:
            return 999
        return min(k.kill_percent_no_di for k in self.kill_moves)

    @property
    def your_guaranteed_kill(self) -> int:
        """Earliest percent you kill even with optimal DI."""
        if not self.kill_moves:
            return 999
        return min(k.kill_percent_optimal_di for k in self.kill_moves)

    def get_kill_options_at_percent(self, percent: float) -> list[KillThreshold]:
        """Get your moves that kill at given percent (no DI)."""
        return [k for k in self.kill_moves if k.kill_percent_no_di <= percent]

    def get_guaranteed_kill_options(self, percent: float) -> list[KillThreshold]:
        """Get moves that kill even with optimal DI."""
        return [k for k in self.kill_moves if k.kill_percent_optimal_di <= percent]

    def get_threats_at_percent(self, percent: float) -> list[KillThreshold]:
        """Get opponent moves that kill you at given percent."""
        return [k for k in self.opponent_kill_moves if k.kill_percent_no_di <= percent]

    def get_critical_threats(self, percent: float) -> list[KillThreshold]:
        """Get opponent moves that kill you even with optimal DI."""
        return [
            k for k in self.opponent_kill_moves if k.kill_percent_optimal_di <= percent
        ]

    def get_available_confirms(self, percent: float) -> list[KillConfirmRoute]:
        """Get kill confirms that work at given percent."""
        return [kc for kc in self.kill_confirms if kc.works_at(percent)]

    def get_lethal_confirms(self, percent: float) -> list[KillConfirmRoute]:
        """Get kill confirms that kill at given percent."""
        return [kc for kc in self.kill_confirms if kc.kills_at(percent)]

    def get_cc_options(self, percent: float) -> list[CCWindow]:
        """Get moves you can crouch cancel at given percent."""
        return [cc for cc in self.cc_windows if cc.is_effective_at(percent)]

    def to_dict(self) -> dict:
        """Serialize to dictionary for caching."""
        return {
            "player": self.player.value,
            "opponent": self.opponent.value,
            "stage": self.stage.value,
            "generated_at": self.generated_at.isoformat(),
            "calculator_verified": self.calculator_verified,
            "kill_moves": [k.to_dict() for k in self.kill_moves],
            "opponent_kill_moves": [k.to_dict() for k in self.opponent_kill_moves],
            "kill_confirms": [kc.to_dict() for kc in self.kill_confirms],
            "cc_windows": [cc.to_dict() for cc in self.cc_windows],
        }

    @classmethod
    def from_dict(cls, data: dict) -> "MatchupScoutingReport":
        """Deserialize from dictionary."""
        return cls(
            player=Character(data["player"]),
            opponent=Character(data["opponent"]),
            stage=Stage(data["stage"]),
            generated_at=datetime.fromisoformat(data["generated_at"]),
            calculator_verified=data.get("calculator_verified", True),
            kill_moves=[
                KillThreshold.from_dict(k) for k in data.get("kill_moves", [])
            ],
            opponent_kill_moves=[
                KillThreshold.from_dict(k) for k in data.get("opponent_kill_moves", [])
            ],
            kill_confirms=[
                KillConfirmRoute.from_dict(kc) for kc in data.get("kill_confirms", [])
            ],
            cc_windows=[CCWindow.from_dict(cc) for cc in data.get("cc_windows", [])],
        )

    def to_markdown(self) -> str:
        """Generate markdown scouting report."""
        lines = [
            f"# {self.player.value.upper()} vs {self.opponent.value.upper()} "
            f"- {self.stage.value.replace('_', ' ').upper()}",
            "",
            f"*Generated: {self.generated_at.strftime('%Y-%m-%d %H:%M')}*  ",
            f"*Calculator verified: {'Yes' if self.calculator_verified else 'No'}*",
            "",
            "---",
            "",
            "## Your Kill Options",
            "",
        ]

        if self.kill_moves:
            lines.append(
                "| Move | Kills (No DI) | Kills (Optimal DI) | DI Saves |"
            )
            lines.append("|------|---------------|-------------------|----------|")
            for k in sorted(self.kill_moves, key=lambda x: x.kill_percent_no_di):
                lines.append(
                    f"| {k.move} | {k.kill_percent_no_di}% | "
                    f"{k.kill_percent_optimal_di}% | {k.di_effectiveness}% |"
                )
        else:
            lines.append("*No kill move data available*")

        lines.extend(
            [
                "",
                "## Their Kill Options (Respect These)",
                "",
            ]
        )

        if self.opponent_kill_moves:
            lines.append(
                "| Move | Kills You (No DI) | Kills You (Optimal DI) | Priority |"
            )
            lines.append("|------|-------------------|----------------------|----------|")
            for k in sorted(
                self.opponent_kill_moves, key=lambda x: x.kill_percent_no_di
            ):
                if k.kill_percent_no_di < 80:
                    priority = "HIGH"
                elif k.kill_percent_no_di < 120:
                    priority = "MEDIUM"
                else:
                    priority = "LOW"
                lines.append(
                    f"| {k.move} | {k.kill_percent_no_di}% | "
                    f"{k.kill_percent_optimal_di}% | {priority} |"
                )
        else:
            lines.append("*No opponent kill move data available*")

        lines.extend(
            [
                "",
                "## Key Thresholds",
                "",
                f"- **{self.your_earliest_kill}%** - Your earliest kill option (no DI)",
                f"- **{self.your_guaranteed_kill}%** - Your guaranteed kill (any DI)",
                f"- **{self.danger_percent}%** - DANGER: Opponent can kill you",
                f"- **{self.critical_percent}%** - CRITICAL: You die even with DI",
                "",
            ]
        )

        if self.kill_confirms:
            lines.extend(
                [
                    "## Kill Confirms",
                    "",
                    "| Starter | Sequence | Kills At | Works Until |",
                    "|---------|----------|----------|-------------|",
                ]
            )
            for kc in self.kill_confirms:
                seq = " -> ".join(kc.sequence) if kc.sequence else "N/A"
                lines.append(
                    f"| {kc.starter} | {seq} | {kc.kill_percent}% | {kc.max_percent}% |"
                )
            lines.append("")

        if self.cc_windows:
            lines.extend(
                [
                    "## Crouch Cancel Windows",
                    "",
                    "| Their Move | CC Until | Recommended Punish |",
                    "|------------|----------|-------------------|",
                ]
            )
            for cc in sorted(self.cc_windows, key=lambda x: x.max_percent, reverse=True):
                punish = cc.recommended_punish or "N/A"
                lines.append(f"| {cc.move} | {cc.max_percent}% | {punish} |")
            lines.append("")

        return "\n".join(lines)

    def to_summary(self) -> str:
        """Generate a brief text summary."""
        lines = [
            f"{self.player.value.upper()} vs {self.opponent.value.upper()} "
            f"on {self.stage.value.replace('_', ' ').title()}",
            "",
            "YOUR KILLS:",
        ]

        for k in sorted(self.kill_moves, key=lambda x: x.kill_percent_no_di)[:3]:
            lines.append(f"  {k.move}: {k.kill_percent_no_di}% (DI: {k.kill_percent_optimal_di}%)")

        lines.append("")
        lines.append("THEIR KILLS:")

        for k in sorted(self.opponent_kill_moves, key=lambda x: x.kill_percent_no_di)[:3]:
            lines.append(f"  {k.move}: {k.kill_percent_no_di}% (DI: {k.kill_percent_optimal_di}%)")

        lines.extend([
            "",
            f"Key: You kill at {self.your_earliest_kill}%, "
            f"they kill you at {self.danger_percent}%",
        ])

        return "\n".join(lines)
