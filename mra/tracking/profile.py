"""Player profile management with auto-detection.

Handles:
- Auto-detecting players from replay connect codes
- Creating new profiles for unknown players
- Updating profiles with analysis results
- Profile merging and identity management
"""

import logging
from collections import Counter
from datetime import datetime
from typing import Optional
from uuid import uuid4

from mra.analysis import AnalysisResult
from mra.parsing.types import Character
from mra.tracking.models import (
    GameRecord,
    MentalState,
    MentalStateSnapshot,
    PlayerProfile,
    SessionPatterns,
    SessionSummary,
)
from mra.tracking.storage import TrackingStorage, get_storage

logger = logging.getLogger(__name__)


class ProfileManager:
    """Manages player profiles with auto-detection and updates."""

    def __init__(self, storage: Optional[TrackingStorage] = None):
        """Initialize profile manager.

        Args:
            storage: Storage backend. Uses default if None.
        """
        self.storage = storage or get_storage()

    # =========================================================================
    # Profile Lookup
    # =========================================================================

    def get_or_create_profile(
        self,
        connect_code: Optional[str] = None,
        tag: Optional[str] = None,
    ) -> PlayerProfile:
        """Get existing profile or create new one.

        Args:
            connect_code: Slippi connect code (e.g., "MANG#0")
            tag: Player display name/tag

        Returns:
            Existing or newly created PlayerProfile
        """
        profile = None

        # Try connect code first (most reliable)
        if connect_code:
            profile = self.storage.load_profile_by_connect_code(connect_code)
            if profile:
                logger.debug(f"Found profile for connect code {connect_code}: {profile.tag}")
                return profile

        # Try tag lookup
        if tag:
            profile = self.storage.load_profile_by_tag(tag)
            if profile:
                # Add new connect code if provided
                if connect_code and connect_code not in profile.connect_codes:
                    profile.connect_codes.append(connect_code)
                    self.storage.save_profile(profile)
                    logger.info(f"Added connect code {connect_code} to profile {profile.tag}")
                return profile

        # Create new profile
        new_tag = tag or connect_code or "Unknown Player"
        profile = PlayerProfile(
            profile_id=str(uuid4()),
            tag=new_tag,
            connect_codes=[connect_code] if connect_code else [],
            created_at=datetime.now(),
        )
        self.storage.save_profile(profile)
        logger.info(f"Created new profile: {new_tag}")
        return profile

    def detect_profile_from_replay(
        self,
        result: AnalysisResult,
        player_port: int = 0,
    ) -> Optional[PlayerProfile]:
        """Auto-detect player profile from replay analysis.

        Args:
            result: Analysis result from a replay
            player_port: Which port to identify (0 or 1)

        Returns:
            Detected or created PlayerProfile, or None if detection fails
        """
        # Try to get connect code from replay metadata
        connect_code = None
        tag = None

        # The replay metadata should contain player info
        if hasattr(result, "replay_path") and result.replay_path:
            # TODO: Extract connect code from replay metadata
            # For now, use character as fallback identification
            pass

        # Fallback to character-based identification
        if not connect_code and not tag:
            char = result.summary.player_character
            tag = f"{char.name.replace('_', ' ').title()} Player"
            logger.debug(f"No connect code found, using character tag: {tag}")

        return self.get_or_create_profile(connect_code=connect_code, tag=tag)

    # =========================================================================
    # Profile Updates
    # =========================================================================

    def record_game(
        self,
        profile: PlayerProfile,
        result: AnalysisResult,
        session: Optional[SessionSummary] = None,
    ) -> GameRecord:
        """Record a single game to a profile.

        Args:
            profile: Player's profile
            result: Analysis result from the game
            session: Optional session to attach game to

        Returns:
            Created GameRecord
        """
        summary = result.summary
        stats = result.stats

        # Infer mental state from analysis result
        mental_state = self._infer_mental_state(result, profile)

        game = GameRecord(
            game_id=str(uuid4())[:8],
            replay_path=getattr(result, "replay_path", ""),
            player_character=summary.player_character,
            opponent_character=summary.opponent_character,
            stage=summary.stage,
            won=summary.player_won,
            player_stocks_remaining=summary.player_stocks_remaining,
            opponent_stocks_remaining=summary.opponent_stocks_remaining,
            duration_seconds=summary.duration_seconds,
            lcancel_rate=stats.lcancel.rate,
            tech_rate=stats.tech.rate,
            avg_punish_damage=stats.punish.average_damage_per_opening,
            mental_state_avg=mental_state,
            analysis_id=None,
        )

        # Update profile main character if not set
        if not profile.main_character:
            profile.main_character = summary.player_character

        profile.total_games_analyzed += 1
        profile.last_updated = datetime.now()

        return game

    def _infer_mental_state(
        self,
        result: AnalysisResult,
        profile: PlayerProfile,
    ) -> MentalState:
        """Infer player mental state from analysis result.

        Uses several indicators:
        - Panic options count → PANICKING
        - Predictable patterns → AUTOPILOT
        - L-cancel rate drop vs baseline → TILTED
        - Heavy loss (4-stock) → DEFEATED
        - Good execution, varied play → FOCUSED
        """
        from mra.analysis.mistakes import MistakeType

        stats = result.stats
        summary = result.summary
        mistakes = result.mistakes

        # Count specific mistake types
        panic_count = sum(
            1 for m in mistakes if m.type == MistakeType.PANIC_OPTION
        )
        predictable_count = sum(
            1 for m in mistakes if m.type == MistakeType.PREDICTABLE_RECOVERY
        )

        # Check for heavy loss (4-stock)
        if not summary.player_won and summary.player_stocks_remaining == 0:
            opponent_stocks = summary.opponent_stocks_remaining
            if opponent_stocks >= 3:
                return MentalState.DEFEATED

        # Check for panic (multiple panic options detected)
        if panic_count >= 3:
            return MentalState.PANICKING

        # Check for autopilot (predictable patterns)
        if predictable_count >= 2:
            return MentalState.AUTOPILOT

        # Check for tilt (L-cancel rate significantly below baseline)
        if profile.sessions:
            # Calculate baseline from recent sessions
            recent_games = []
            for session in profile.sessions[-3:]:
                recent_games.extend(session.games)

            if recent_games:
                baseline_lcancel = sum(
                    g.lcancel_rate for g in recent_games
                ) / len(recent_games)

                # If current L-cancel is 20%+ below baseline, likely tilted
                if baseline_lcancel > 0 and stats.lcancel.rate < baseline_lcancel - 20:
                    return MentalState.TILTED

        # Default: focused
        return MentalState.FOCUSED

    def _create_mental_snapshot(
        self,
        game_number: int,
        result: AnalysisResult,
        game: GameRecord,
    ) -> MentalStateSnapshot:
        """Create a mental state snapshot for a game.

        Args:
            game_number: Game number in session (1-indexed)
            result: Analysis result for the game
            game: Game record

        Returns:
            MentalStateSnapshot with inferred mental state
        """
        from mra.analysis.mistakes import MistakeType

        mistakes = result.mistakes
        stats = result.stats

        # Calculate input diversity from mistake patterns
        # More varied mistakes = more diverse play
        mistake_types = set(m.type for m in mistakes)
        input_diversity = min(1.0, len(mistake_types) / 5)  # Normalize to 0-1

        # Calculate autopilot score from predictable patterns
        predictable_count = sum(
            1 for m in mistakes if m.type == MistakeType.PREDICTABLE_RECOVERY
        )
        panic_count = sum(
            1 for m in mistakes if m.type == MistakeType.PANIC_OPTION
        )
        autopilot_score = min(1.0, predictable_count / 3)

        # Build evidence list
        evidence: list[str] = []
        if predictable_count > 0:
            evidence.append(f"{predictable_count} predictable pattern(s)")
        if panic_count > 0:
            evidence.append(f"{panic_count} panic option(s)")
        if stats.lcancel.rate < 70:
            evidence.append(f"Low L-cancel rate ({stats.lcancel.rate:.0f}%)")
        if not game.won and game.player_stocks_remaining == 0:
            evidence.append("Lost all stocks")

        # Confidence based on evidence count
        confidence = min(0.9, 0.5 + len(evidence) * 0.1)

        return MentalStateSnapshot(
            game_number=game_number,
            input_diversity=input_diversity,
            autopilot_score=autopilot_score,
            inferred_state=game.mental_state_avg,
            confidence=confidence,
            evidence=evidence,
        )

    def update_from_session(
        self,
        profile: PlayerProfile,
        results: list[AnalysisResult],
    ) -> SessionSummary:
        """Update profile from a batch of analysis results (a session).

        Args:
            profile: Player's profile
            results: List of analysis results from the session

        Returns:
            Created SessionSummary
        """
        games: list[GameRecord] = []
        wins = 0
        losses = 0
        characters_used: list[Character] = []
        opponents_played: list[str] = []
        matchups: dict[str, int] = {}

        mental_timeline: list[MentalStateSnapshot] = []

        for i, result in enumerate(results):
            game = self.record_game(profile, result)
            games.append(game)

            if game.won:
                wins += 1
            else:
                losses += 1

            if game.player_character:
                characters_used.append(game.player_character)

            if game.opponent_character:
                opp_name = game.opponent_character.name
                opponents_played.append(opp_name)
                matchups[opp_name] = matchups.get(opp_name, 0) + 1

            # Build mental state timeline
            mental_snapshot = self._create_mental_snapshot(
                game_number=i + 1,
                result=result,
                game=game,
            )
            mental_timeline.append(mental_snapshot)

        # Determine session duration (sum of game times)
        total_seconds = sum(g.duration_seconds for g in games)
        duration_minutes = int(total_seconds / 60)

        session = SessionSummary(
            session_id=str(uuid4())[:8],
            date=datetime.now(),
            games=games,
            total_games=len(games),
            wins=wins,
            losses=losses,
            session_patterns=SessionPatterns(),
            mental_state_timeline=mental_timeline,
            adaptation_events=[],
            adaptation_score=0.0,
            opponents_played=list(set(opponents_played)),
            matchups_played=matchups,
            session_duration_minutes=duration_minutes,
        )

        # Update profile character usage
        self._update_character_usage(profile, characters_used)

        # Save session
        profile.sessions.append(session)
        self.storage.save_session(profile.profile_id, session)
        self.storage.save_profile(profile)

        logger.info(
            f"Recorded session for {profile.tag}: "
            f"{wins}W-{losses}L across {len(games)} games"
        )

        return session

    def _update_character_usage(
        self,
        profile: PlayerProfile,
        characters_used: list[Character],
    ) -> None:
        """Update profile main/secondary characters based on usage."""
        if not characters_used:
            return

        # Count character usage
        counts = Counter(characters_used)
        sorted_chars = counts.most_common()

        if not sorted_chars:
            return

        # Most used character becomes main
        main_char = sorted_chars[0][0]
        if profile.main_character != main_char:
            # Consider if this should update main or add secondary
            # For now, only update main if it was never set
            if not profile.main_character:
                profile.main_character = main_char
                logger.debug(f"Set main character to {main_char.name}")

        # Other characters become secondaries
        for char, _count in sorted_chars[1:]:
            if char not in profile.secondary_characters:
                profile.secondary_characters.append(char)

    # =========================================================================
    # Profile Management
    # =========================================================================

    def merge_profiles(
        self,
        primary: PlayerProfile,
        secondary: PlayerProfile,
    ) -> PlayerProfile:
        """Merge two profiles when they're found to be the same player.

        Args:
            primary: Profile to keep
            secondary: Profile to merge into primary

        Returns:
            Updated primary profile
        """
        # Merge connect codes
        for code in secondary.connect_codes:
            if code not in primary.connect_codes:
                primary.connect_codes.append(code)

        # Merge sessions
        primary.sessions.extend(secondary.sessions)
        primary.sessions.sort(key=lambda s: s.date)

        # Update total games
        primary.total_games_analyzed += secondary.total_games_analyzed

        # Merge secondary characters
        if secondary.main_character:
            if secondary.main_character not in primary.secondary_characters:
                if secondary.main_character != primary.main_character:
                    primary.secondary_characters.append(secondary.main_character)

        for char in secondary.secondary_characters:
            if char not in primary.secondary_characters:
                if char != primary.main_character:
                    primary.secondary_characters.append(char)

        # Update timestamps
        if secondary.created_at < primary.created_at:
            primary.created_at = secondary.created_at
        primary.last_updated = datetime.now()

        # Save and delete
        self.storage.save_profile(primary)
        self.storage.delete_profile(secondary.profile_id)

        logger.info(f"Merged profile {secondary.tag} into {primary.tag}")
        return primary

    def list_profiles(self) -> list[PlayerProfile]:
        """List all player profiles."""
        return self.storage.list_profiles()

    def delete_profile(self, profile_id: str) -> bool:
        """Delete a player profile."""
        return self.storage.delete_profile(profile_id)

    def set_player_identity(
        self,
        profile: PlayerProfile,
        tag: Optional[str] = None,
        main_character: Optional[Character] = None,
        connect_code: Optional[str] = None,
    ) -> PlayerProfile:
        """Manually set player identity information.

        Args:
            profile: Profile to update
            tag: New player tag
            main_character: Main character override
            connect_code: Connect code to add

        Returns:
            Updated profile
        """
        if tag:
            profile.tag = tag

        if main_character:
            # Move old main to secondaries if different
            if profile.main_character and profile.main_character != main_character:
                if profile.main_character not in profile.secondary_characters:
                    profile.secondary_characters.append(profile.main_character)
            profile.main_character = main_character
            # Remove from secondaries if there
            if main_character in profile.secondary_characters:
                profile.secondary_characters.remove(main_character)

        if connect_code and connect_code not in profile.connect_codes:
            profile.connect_codes.append(connect_code)

        profile.last_updated = datetime.now()
        self.storage.save_profile(profile)

        logger.info(f"Updated identity for profile {profile.profile_id[:8]}")
        return profile


# Module-level convenience functions
_default_manager: Optional[ProfileManager] = None


def get_profile_manager() -> ProfileManager:
    """Get the default profile manager (lazy-loaded)."""
    global _default_manager
    if _default_manager is None:
        _default_manager = ProfileManager()
    return _default_manager


def get_or_create_profile(
    connect_code: Optional[str] = None,
    tag: Optional[str] = None,
) -> PlayerProfile:
    """Get or create a player profile."""
    return get_profile_manager().get_or_create_profile(connect_code, tag)


def record_session(
    profile: PlayerProfile,
    results: list[AnalysisResult],
) -> SessionSummary:
    """Record a session to a player profile."""
    return get_profile_manager().update_from_session(profile, results)
