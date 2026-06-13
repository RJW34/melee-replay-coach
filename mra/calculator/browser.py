"""
BrowserCalculator - Playwright automation for iKneeData calculator.

This class automates the iKneeData Melee knockback calculator to provide
knockback calculations, kill percent searches, and DI analysis.
"""
import asyncio
import atexit
import logging
import os
import threading
from typing import Optional, List, Any, TypeVar, Coroutine

from playwright.async_api import async_playwright, Page, Browser, Playwright

from .interface import CalculatorInterface
from .models import (
    Character,
    Stage,
    CalculatorQuery,
    KnockbackResult,
    KillPercentResult,
    DIComparisonResult,
    grade_di,
)
from .page_selectors import CHARACTER_CODES, ATTACK_ID_TO_MOVE
from .page_actions import (
    wait_for_calculator_ready,
    select_attacker,
    select_victim,
    select_attack,
    set_percent,
    select_stage,
    set_di_angle,
    set_crouch_cancel,
    set_v_cancel,
    set_smash_charge,
    extract_results,
    get_available_attacks,
)
from .cache import CalculatorCache

logger = logging.getLogger(__name__)

_T = TypeVar('_T')

# Persistent event loop for running async Playwright code from sync contexts
# Playwright objects are bound to the loop they're created in, so we must
# reuse the same loop for all operations on a given browser instance.
_loop: Optional[asyncio.AbstractEventLoop] = None
_loop_thread: Optional[threading.Thread] = None
_loop_lock = threading.Lock()


def _ensure_event_loop() -> asyncio.AbstractEventLoop:
    """Get or create the persistent event loop running in a background thread.

    This loop is used for all sync wrapper calls to ensure Playwright objects
    remain bound to a single event loop throughout their lifetime.
    """
    global _loop, _loop_thread

    with _loop_lock:
        if _loop is not None and _loop.is_running():
            return _loop

        # Create a new event loop in a daemon thread
        loop_ready = threading.Event()

        def _run_loop():
            global _loop
            _loop = asyncio.new_event_loop()
            asyncio.set_event_loop(_loop)
            loop_ready.set()
            _loop.run_forever()

        _loop_thread = threading.Thread(target=_run_loop, daemon=True, name="calculator-loop")
        _loop_thread.start()

        # Wait for loop to be ready
        loop_ready.wait(timeout=5.0)
        if _loop is None:
            raise RuntimeError("Failed to start calculator event loop")

        return _loop


def _shutdown_event_loop():
    """Shutdown the persistent event loop on exit."""
    global _loop, _loop_thread
    if _loop is not None and _loop.is_running():
        _loop.call_soon_threadsafe(_loop.stop)
        if _loop_thread is not None:
            _loop_thread.join(timeout=2.0)


# Register cleanup handler
atexit.register(_shutdown_event_loop)


def _get_project_cache_path() -> str:
    """Get project-local cache path (.mra/calc_cache.db)."""
    cache_dir = os.path.join(os.getcwd(), ".mra")
    os.makedirs(cache_dir, exist_ok=True)
    return os.path.join(cache_dir, "calc_cache.db")


class BrowserCalculator(CalculatorInterface):
    """Playwright-based calculator implementation.

    Automates the iKneeData calculator (https://ikneedata.com/calculator.html)
    to perform knockback calculations and kill percent searches.

    Implements CalculatorInterface for integration with MRA analysis engine.
    """

    CALCULATOR_URL = "https://ikneedata.com/calculator.html"

    def __init__(
        self,
        headless: bool = True,
        cache_enabled: bool = True,
        cache_path: Optional[str] = None,
        request_delay_ms: int = 300,
        timeout_ms: int = 30000,
    ):
        """Initialize BrowserCalculator.

        Args:
            headless: Run browser in headless mode
            cache_enabled: Enable SQLite result caching
            cache_path: Path to cache database (default: .mra/calc_cache.db)
            request_delay_ms: Delay between page interactions
            timeout_ms: Page operation timeout
        """
        self.headless = headless
        self.request_delay_ms = request_delay_ms
        self.timeout_ms = timeout_ms

        self._playwright: Optional[Playwright] = None
        self._browser: Optional[Browser] = None
        self._page: Optional[Page] = None
        self._available = False
        self._loop: Optional[asyncio.AbstractEventLoop] = None

        # Track current state to avoid unnecessary re-selection
        self._current_attacker: Optional[str] = None
        self._current_attacker_code: Optional[str] = None
        self._current_victim: Optional[str] = None
        self._current_stage: Optional[str] = None

        # Cache - use project-local path by default
        self.cache: Optional[CalculatorCache] = None
        if cache_enabled:
            self.cache = CalculatorCache(cache_path or _get_project_cache_path())

    async def _ensure_browser(self) -> Page:
        """Lazily initialize browser and navigate to calculator."""
        if self._page is not None:
            return self._page

        logger.info("Launching browser...")
        self._playwright = await async_playwright().start()
        self._browser = await self._playwright.chromium.launch(headless=self.headless)
        self._page = await self._browser.new_page()

        logger.info(f"Navigating to {self.CALCULATOR_URL}")
        await self._page.goto(self.CALCULATOR_URL, timeout=self.timeout_ms)

        if not await wait_for_calculator_ready(self._page, self.timeout_ms):
            raise RuntimeError("Calculator page did not become ready")

        self._available = True
        logger.info("Calculator ready")
        return self._page

    async def close(self) -> None:
        """Clean up browser resources."""
        if self._page:
            await self._page.close()
            self._page = None
        if self._browser:
            await self._browser.close()
            self._browser = None
        if self._playwright:
            await self._playwright.stop()
            self._playwright = None
        self._available = False
        self._current_attacker = None
        self._current_attacker_code = None
        self._current_victim = None
        self._current_stage = None

        if self.cache:
            self.cache.close()

    async def __aenter__(self):
        """Async context manager entry."""
        await self._ensure_browser()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit."""
        await self.close()

    def is_available(self) -> bool:
        """Check if calculator backend is currently available and ready.

        Returns True only if browser is initialized and page is ready.
        Use can_be_used() to check if playwright is installed.
        """
        return self._available

    def can_be_used(self) -> bool:
        """Check if calculator can be used (playwright is installed).

        Returns True if:
        - Browser is already running (is_available), OR
        - Playwright is installed and could be initialized

        This is useful for pre-checks before lazy initialization.
        """
        if self._available:
            return True

        # Check if playwright is importable
        try:
            from playwright.async_api import async_playwright  # noqa: F401
            return True
        except ImportError:
            return False

    def _normalize_character(self, char: Any) -> str:
        """Normalize character to lowercase string value."""
        if isinstance(char, Character):
            return char.value
        if isinstance(char, str):
            return char.lower()
        return str(char).lower()

    def _normalize_stage(self, stage: Any) -> str:
        """Normalize stage to lowercase string value."""
        if isinstance(stage, Stage):
            return stage.value
        if isinstance(stage, str):
            return stage.lower()
        return str(stage).lower()

    async def query(self, query: CalculatorQuery) -> Optional[KnockbackResult]:
        """Execute a knockback calculation.

        Args:
            query: CalculatorQuery with attack parameters

        Returns:
            KnockbackResult or None if query fails
        """
        # Normalize character values
        attacker = self._normalize_character(query.attacker)
        victim = self._normalize_character(query.victim)
        stage = self._normalize_stage(query.stage)
        move = query.move

        # Check cache first
        if self.cache:
            cached = self.cache.get_knockback(
                attacker, victim, move, query.percent, stage,
                query.di_angle, query.di_strength
            )
            if cached:
                logger.debug("Cache hit for query")
                # Ensure required fields are proper types (cache stores as JSON)
                cached_launch = cached.get("launch_angle")
                cached_kb = cached.get("knockback_units")
                return KnockbackResult(
                    query=query,
                    knockback_units=float(cached_kb) if cached_kb is not None else 0.0,
                    launch_angle=float(cached_launch) if cached_launch is not None else 0.0,
                    hitstun_frames=int(cached.get("hitstun_frames") or 0),
                    kills=cached.get("kills", False),
                    kill_direction=cached.get("kill_direction"),
                )

        try:
            page = await self._ensure_browser()
            delay = self.request_delay_ms / 1000

            # Select attacker if changed
            if attacker != self._current_attacker:
                if not await select_attacker(page, attacker):
                    logger.error(f"Failed to select attacker: {attacker}")
                    return None
                self._current_attacker = attacker
                self._current_attacker_code = CHARACTER_CODES.get(attacker)
                await asyncio.sleep(delay)

            # Select victim if changed
            if victim != self._current_victim:
                if not await select_victim(page, victim):
                    logger.error(f"Failed to select victim: {victim}")
                    return None
                self._current_victim = victim
                await asyncio.sleep(delay)

            # Select attack
            if not await select_attack(page, self._current_attacker_code, move):
                logger.error(f"Failed to select attack: {move}")
                return None
            await asyncio.sleep(delay)

            # Set percent
            if not await set_percent(page, query.percent):
                logger.error(f"Failed to set percent: {query.percent}")
                return None
            await asyncio.sleep(delay)

            # Set stage if changed
            if stage != self._current_stage:
                if not await select_stage(page, stage):
                    logger.error(f"Failed to select stage: {stage}")
                    return None
                self._current_stage = stage
                await asyncio.sleep(delay)

            # Set DI if provided
            if query.di_angle is not None:
                await set_di_angle(page, query.di_angle, query.di_strength)
                await asyncio.sleep(delay)

            # Set toggles
            if query.crouch_cancel:
                await set_crouch_cancel(page, True)
                await asyncio.sleep(delay / 2)

            if query.v_cancel:
                await set_v_cancel(page, True)
                await asyncio.sleep(delay / 2)

            if query.smash_charge_frames > 0:
                await set_smash_charge(page, query.smash_charge_frames)
                await asyncio.sleep(delay / 2)

            # Extract results
            raw_results = await extract_results(page)

            # Ensure required float fields have valid values (not None)
            # launch_angle can be None from page if curHitbox.angle undefined
            raw_launch_angle = raw_results.get("launch_angle")
            launch_angle = float(raw_launch_angle) if raw_launch_angle is not None else 0.0

            raw_knockback = raw_results.get("knockback_units")
            knockback_units = float(raw_knockback) if raw_knockback is not None else 0.0

            result = KnockbackResult(
                query=query,
                knockback_units=knockback_units,
                launch_angle=launch_angle,
                hitstun_frames=int(raw_results.get("hitstun_frames") or 0),
                kills=raw_results.get("kills", False),
                kill_direction=raw_results.get("kill_direction"),
            )

            # Cache result
            if self.cache:
                self.cache.set_knockback(
                    attacker, victim, move, query.percent, stage,
                    query.di_angle, query.di_strength,
                    {
                        "kills": result.kills,
                        "kill_direction": result.kill_direction,
                        "knockback_units": result.knockback_units,
                        "launch_angle": result.launch_angle,
                        "hitstun_frames": result.hitstun_frames,
                    }
                )

            return result

        except Exception as e:
            logger.error(f"Query failed: {e}")
            return None

    async def find_kill_percent(
        self,
        attacker: Character,
        victim: Character,
        move: str,
        stage: Stage,
        di_angle: Optional[float] = None,
    ) -> Optional[KillPercentResult]:
        """Find the minimum percent at which a move kills.

        Uses binary search to efficiently find the kill threshold.
        """
        # Normalize
        attacker_str = self._normalize_character(attacker)
        victim_str = self._normalize_character(victim)
        stage_str = self._normalize_stage(stage)

        # Check cache
        if self.cache and di_angle is None:
            cached = self.cache.get_kill_percent(attacker_str, victim_str, move, stage_str)
            if cached:
                logger.debug("Cache hit for kill percent")
                return KillPercentResult(
                    attacker=attacker,
                    victim=victim,
                    move=move,
                    stage=stage,
                    kill_percent_no_di=cached["kill_percent_no_di"],
                    kill_percent_optimal_di=cached.get("kill_percent_optimal_di", cached["kill_percent_no_di"]),
                    optimal_di_angle=cached.get("optimal_di_angle", 0.0),
                )

        # Binary search for kill percent without DI
        low, high = 0, 200
        kill_no_di: Optional[int] = None

        while low <= high:
            mid = (low + high) // 2
            result = await self.query(CalculatorQuery(
                attacker=attacker,
                victim=victim,
                move=move,
                percent=mid,
                stage=stage,
                di_angle=di_angle,
            ))

            if result and result.kills:
                kill_no_di = mid
                high = mid - 1
            else:
                low = mid + 1

        if kill_no_di is None:
            # Check up to 300% for heavy characters
            low, high = 200, 300
            while low <= high:
                mid = (low + high) // 2
                result = await self.query(CalculatorQuery(
                    attacker=attacker,
                    victim=victim,
                    move=move,
                    percent=mid,
                    stage=stage,
                    di_angle=di_angle,
                ))

                if result and result.kills:
                    kill_no_di = mid
                    high = mid - 1
                else:
                    low = mid + 1

        if kill_no_di is None:
            return None  # Move doesn't kill even at 300%

        # If di_angle was provided, we're done
        if di_angle is not None:
            return KillPercentResult(
                attacker=attacker,
                victim=victim,
                move=move,
                stage=stage,
                kill_percent_no_di=kill_no_di,
                kill_percent_optimal_di=kill_no_di,
                optimal_di_angle=di_angle,
            )

        # Find optimal DI angle and kill percent with it
        best_survival = kill_no_di
        best_angle = 0.0

        # Test angles in 45-degree increments
        for angle in range(0, 360, 45):
            low, high = kill_no_di, 300
            kill_with_di: Optional[int] = None

            while low <= high:
                mid = (low + high) // 2
                result = await self.query(CalculatorQuery(
                    attacker=attacker,
                    victim=victim,
                    move=move,
                    percent=mid,
                    stage=stage,
                    di_angle=float(angle),
                ))

                if result and result.kills:
                    kill_with_di = mid
                    high = mid - 1
                else:
                    low = mid + 1

            if kill_with_di and kill_with_di > best_survival:
                best_survival = kill_with_di
                best_angle = float(angle)

        result = KillPercentResult(
            attacker=attacker,
            victim=victim,
            move=move,
            stage=stage,
            kill_percent_no_di=kill_no_di,
            kill_percent_optimal_di=best_survival if best_survival > kill_no_di else kill_no_di,
            optimal_di_angle=best_angle if best_survival > kill_no_di else 0.0,
        )

        # Cache result
        if self.cache:
            self.cache.set_kill_percent(
                attacker_str, victim_str, move, stage_str,
                kill_no_di,
                result.kill_percent_optimal_di,
                result.optimal_di_angle,
            )

        return result

    async def get_optimal_di(
        self,
        attacker: Character,
        victim: Character,
        move: str,
        percent: int,
        stage: Stage,
    ) -> Optional[float]:
        """Get the optimal survival DI angle for a given situation."""
        # First check if it kills without DI
        no_di_result = await self.query(CalculatorQuery(
            attacker=attacker,
            victim=victim,
            move=move,
            percent=percent,
            stage=stage,
        ))

        if not no_di_result:
            return None

        if not no_di_result.kills:
            return None  # Doesn't kill, DI doesn't matter for survival

        # Test angles in 30-degree increments to find one that survives
        best_angle = 0.0
        found_survival = False

        for angle in range(0, 360, 30):
            result = await self.query(CalculatorQuery(
                attacker=attacker,
                victim=victim,
                move=move,
                percent=percent,
                stage=stage,
                di_angle=float(angle),
            ))

            if result and not result.kills:
                best_angle = float(angle)
                found_survival = True
                break

        if found_survival:
            return best_angle

        # All angles die - return up-DI as default
        return 90.0

    async def compare_di(
        self,
        query: CalculatorQuery,
        actual_di_angle: float,
    ) -> Optional[DIComparisonResult]:
        """Compare actual DI to optimal and grade it."""
        # Get result with actual DI
        actual_query = CalculatorQuery(
            attacker=query.attacker,
            victim=query.victim,
            move=query.move,
            percent=query.percent,
            stage=query.stage,
            di_angle=actual_di_angle,
        )
        actual_result = await self.query(actual_query)

        if actual_result is None:
            return None

        # Find optimal DI
        optimal_angle = await self.get_optimal_di(
            query.attacker, query.victim, query.move, query.percent, query.stage
        )

        if optimal_angle is None:
            optimal_angle = 90.0  # Default

        # Get result with optimal DI
        optimal_query = CalculatorQuery(
            attacker=query.attacker,
            victim=query.victim,
            move=query.move,
            percent=query.percent,
            stage=query.stage,
            di_angle=optimal_angle,
        )
        optimal_result = await self.query(optimal_query)

        if optimal_result is None:
            return None

        # Calculate survival difference (simplified - based on whether it kills)
        survival_diff = 0
        if actual_result.kills and not optimal_result.kills:
            survival_diff = 10  # Significant - died when could have survived
        elif not actual_result.kills and optimal_result.kills:
            survival_diff = -10  # Unusual - survived when shouldn't have

        # Grade the DI
        grade, explanation = grade_di(actual_di_angle, optimal_angle, survival_diff)

        return DIComparisonResult(
            actual_di_angle=actual_di_angle,
            optimal_di_angle=optimal_angle,
            actual_kills=actual_result.kills,
            optimal_would_kill=optimal_result.kills,
            survival_percent_diff=survival_diff,
            di_grade=grade,
            grade_explanation=explanation,
        )

    async def get_kill_moves(
        self,
        attacker: Character,
        victim: Character,
        percent: int,
        stage: Stage,
    ) -> List[str]:
        """Get list of moves that would kill at this percent."""
        attacker_str = self._normalize_character(attacker)
        self._normalize_character(victim)
        self._normalize_stage(stage)

        page = await self._ensure_browser()

        # Make sure attacker is selected
        if attacker_str != self._current_attacker:
            await select_attacker(page, attacker_str)
            self._current_attacker = attacker_str
            self._current_attacker_code = CHARACTER_CODES.get(attacker_str)
            await asyncio.sleep(self.request_delay_ms / 1000)

        # Get all available attacks
        attack_ids = await get_available_attacks(page, self._current_attacker_code)

        kill_moves = []
        for attack_id in attack_ids:
            result = await self.query(CalculatorQuery(
                attacker=attacker,
                victim=victim,
                move=attack_id,
                percent=percent,
                stage=stage,
            ))

            if result and result.kills:
                # Convert attack ID to MRA move name
                move_name = ATTACK_ID_TO_MOVE.get(attack_id, attack_id)
                kill_moves.append(move_name)

        return kill_moves

    # Sync wrapper methods for integration with sync MRA code

    def query_sync(self, query: CalculatorQuery) -> Optional[KnockbackResult]:
        """Synchronous wrapper for query()."""
        return self._run_async(self.query(query))

    def find_kill_percent_sync(
        self,
        attacker: Character,
        victim: Character,
        move: str,
        stage: Stage,
        di_angle: Optional[float] = None,
    ) -> Optional[KillPercentResult]:
        """Synchronous wrapper for find_kill_percent()."""
        return self._run_async(self.find_kill_percent(attacker, victim, move, stage, di_angle))

    def get_optimal_di_sync(
        self,
        attacker: Character,
        victim: Character,
        move: str,
        percent: int,
        stage: Stage,
    ) -> Optional[float]:
        """Synchronous wrapper for get_optimal_di()."""
        return self._run_async(self.get_optimal_di(attacker, victim, move, percent, stage))

    def compare_di_sync(
        self,
        query: CalculatorQuery,
        actual_di_angle: float,
    ) -> Optional[DIComparisonResult]:
        """Synchronous wrapper for compare_di()."""
        return self._run_async(self.compare_di(query, actual_di_angle))

    def get_kill_moves_sync(
        self,
        attacker: Character,
        victim: Character,
        percent: int,
        stage: Stage,
    ) -> List[str]:
        """Synchronous wrapper for get_kill_moves()."""
        return self._run_async(self.get_kill_moves(attacker, victim, percent, stage)) or []

    def _run_async(self, coro: Coroutine[Any, Any, _T]) -> _T:
        """Run an async coroutine from sync code using persistent event loop.

        Uses a shared event loop running in a background thread to ensure
        Playwright objects remain bound to the same loop across calls.
        """
        loop = _ensure_event_loop()
        future = asyncio.run_coroutine_threadsafe(coro, loop)
        return future.result(timeout=self.timeout_ms / 1000 + 30)
