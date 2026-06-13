"""Calculator module for iKneeData and experimental native integration.

This module provides knockback calculations, kill percent searches, and DI analysis
via browser automation of the iKneeData calculator (https://ikneedata.com/calculator.html).
The native simulator is exported for experiments and tests, but is not the default backend.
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
from .factory import CalculatorBackend, create_calculator_backend
from .browser import BrowserCalculator
from .native import NativeCalculator, create_native_calculator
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
    "CalculatorBackend",
    "create_calculator_backend",
    # Implementation
    "BrowserCalculator",
    "NativeCalculator",
    "create_native_calculator",
    # Mappings
    "to_display_name",
    "from_display_name",
    # Matchup database
    "MatchupData",
    "MatchupDatabase",
    "MatchupDatabaseGenerator",
    "generate_all_matchups",
]
