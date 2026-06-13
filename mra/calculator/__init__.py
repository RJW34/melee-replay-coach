"""Calculator module for iKneeData integration.

This module provides knockback calculations, kill percent searches, and DI analysis
via browser automation of the iKneeData calculator (https://ikneedata.com/calculator.html).
"""
from .models import (
    CalculatorQuery,
    KnockbackResult,
    KillPercentResult,
    DIComparisonResult,
    Character,
    Stage,
    grade_di,
)
from .interface import (
    CalculatorInterface,
    StubCalculator,
    get_calculator,
    set_calculator,
)
from .browser import BrowserCalculator
from .mappings import to_display_name, from_display_name
from .matchup_db import (
    MatchupData,
    MatchupDatabase,
    MatchupDatabaseGenerator,
    generate_all_matchups,
)

__all__ = [
    # Models
    "CalculatorQuery",
    "KnockbackResult",
    "KillPercentResult",
    "DIComparisonResult",
    "Character",
    "Stage",
    "grade_di",
    # Interface
    "CalculatorInterface",
    "StubCalculator",
    "get_calculator",
    "set_calculator",
    # Implementation
    "BrowserCalculator",
    # Mappings
    "to_display_name",
    "from_display_name",
    # Matchup database
    "MatchupData",
    "MatchupDatabase",
    "MatchupDatabaseGenerator",
    "generate_all_matchups",
]
