"""Abstract interface for calculator backends."""
import asyncio
from abc import ABC, abstractmethod
from collections.abc import Coroutine
from typing import Any, TypeVar

from .models import (
    CalculatorQuery,
    Character,
    DIComparisonResult,
    KillPercentResult,
    KnockbackResult,
    Stage,
)

_T = TypeVar('_T')


class CalculatorInterface(ABC):
    """Abstract base class for knockback calculators.

    Implementations:
    - StubCalculator: Returns None/empty results (default when calculator unavailable)
    - BrowserCalculator: Playwright automation against iKneeData (future)
    - CachedCalculator: Wrapper that adds SQLite caching (future)
    """

    @abstractmethod
    async def query(self, query: CalculatorQuery) -> KnockbackResult | None:
        """Get knockback data for a specific hit.

        Returns None if calculator is unavailable or query fails.
        """
        pass

    @abstractmethod
    async def find_kill_percent(
        self,
        attacker: Character,
        victim: Character,
        move: str,
        stage: Stage,
        di_angle: float | None = None,
    ) -> KillPercentResult | None:
        """Find the minimum percent at which a move kills.

        Args:
            attacker: Attacking character
            victim: Character being hit
            move: Move name (internal MRA format)
            stage: Stage for blastzone reference
            di_angle: If provided, find kill% with this DI. Otherwise find no-DI kill%.

        Returns None if calculator is unavailable.
        """
        pass

    @abstractmethod
    async def get_optimal_di(
        self,
        attacker: Character,
        victim: Character,
        move: str,
        percent: int,
        stage: Stage,
    ) -> float | None:
        """Get the optimal survival DI angle for a given situation.

        Returns DI angle in degrees (0-360), or None if unavailable.
        """
        pass

    @abstractmethod
    async def compare_di(
        self,
        query: CalculatorQuery,
        actual_di_angle: float,
    ) -> DIComparisonResult | None:
        """Compare actual DI to optimal and grade it.

        Returns comparison with grade and survival difference.
        """
        pass

    @abstractmethod
    async def get_kill_moves(
        self,
        attacker: Character,
        victim: Character,
        percent: int,
        stage: Stage,
    ) -> list[str]:
        """Get list of moves that would kill at this percent.

        Used for detecting missed kill confirms.
        Returns empty list if calculator unavailable.
        """
        pass

    @abstractmethod
    def is_available(self) -> bool:
        """Check if calculator backend is currently running and ready for queries."""
        pass

    def can_be_used(self) -> bool:
        """Check if calculator can potentially be used (may require lazy init).

        Default implementation returns is_available().
        BrowserCalculator overrides to check if playwright is installed.
        """
        return self.is_available()

    # Sync wrapper methods - default implementations use asyncio.run()
    # Subclasses can override with more efficient implementations

    def _run_async(self, coro: Coroutine[Any, Any, _T]) -> _T:
        """Run an async coroutine from sync code.

        Default implementation uses asyncio.run() which creates a new event loop.
        Subclasses (like BrowserCalculator) may override with a shared loop.
        """
        return asyncio.run(coro)

    def query_sync(self, query: CalculatorQuery) -> KnockbackResult | None:
        """Synchronous wrapper for query()."""
        return self._run_async(self.query(query))

    def find_kill_percent_sync(
        self,
        attacker: Character,
        victim: Character,
        move: str,
        stage: Stage,
        di_angle: float | None = None,
    ) -> KillPercentResult | None:
        """Synchronous wrapper for find_kill_percent()."""
        return self._run_async(
            self.find_kill_percent(attacker, victim, move, stage, di_angle)
        )

    def get_optimal_di_sync(
        self,
        attacker: Character,
        victim: Character,
        move: str,
        percent: int,
        stage: Stage,
    ) -> float | None:
        """Synchronous wrapper for get_optimal_di()."""
        return self._run_async(
            self.get_optimal_di(attacker, victim, move, percent, stage)
        )

    def compare_di_sync(
        self,
        query: CalculatorQuery,
        actual_di_angle: float,
    ) -> DIComparisonResult | None:
        """Synchronous wrapper for compare_di()."""
        return self._run_async(self.compare_di(query, actual_di_angle))

    def get_kill_moves_sync(
        self,
        attacker: Character,
        victim: Character,
        percent: int,
        stage: Stage,
    ) -> list[str]:
        """Synchronous wrapper for get_kill_moves()."""
        return self._run_async(
            self.get_kill_moves(attacker, victim, percent, stage)
        ) or []


class StubCalculator(CalculatorInterface):
    """Stub implementation that returns empty/None results.

    Used when calculator module is not installed or disabled.
    Allows MRA to function without calculator dependency.
    """

    async def query(self, query: CalculatorQuery) -> KnockbackResult | None:
        return None

    async def find_kill_percent(
        self,
        attacker: Character,
        victim: Character,
        move: str,
        stage: Stage,
        di_angle: float | None = None,
    ) -> KillPercentResult | None:
        return None

    async def get_optimal_di(
        self,
        attacker: Character,
        victim: Character,
        move: str,
        percent: int,
        stage: Stage,
    ) -> float | None:
        return None

    async def compare_di(
        self,
        query: CalculatorQuery,
        actual_di_angle: float,
    ) -> DIComparisonResult | None:
        return None

    async def get_kill_moves(
        self,
        attacker: Character,
        victim: Character,
        percent: int,
        stage: Stage,
    ) -> list[str]:
        return []

    def is_available(self) -> bool:
        return False


# Global calculator instance
_calculator: CalculatorInterface | None = None


def get_calculator() -> CalculatorInterface:
    """Get the configured calculator instance.

    Returns StubCalculator if no calculator is configured.
    """
    global _calculator
    if _calculator is None:
        _calculator = StubCalculator()
    return _calculator


def set_calculator(calculator: CalculatorInterface) -> None:
    """Set the global calculator instance.

    Called during initialization when calculator module is available.
    """
    global _calculator
    _calculator = calculator
