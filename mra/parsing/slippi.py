"""Wrapper for Slippi replay parsing.

This module provides a unified interface for parsing .slp files.
It uses peppi-py for fast parsing of replay files.
"""

import logging
from pathlib import Path
from os import PathLike
from typing import Optional

from mra.parsing.types import (
    Character,
    ControllerState,
    FrameData,
    GameMetadata,
    ParsedGame,
    PlayerState,
    Stage,
)

logger = logging.getLogger(__name__)

# Try to import peppi-py for parsing
try:
    import peppi_py
    HAS_PEPPI = True
except ImportError:
    HAS_PEPPI = False
    logger.debug("peppi-py not installed. Mock parser will be used for local fixtures.")


def parse_replay(
    path: Path | str | PathLike[str],
    player_port: Optional[int] = None,
) -> ParsedGame:
    """Parse a .slp replay file and return structured game data.

    Args:
        path: Path to the .slp file
        player_port: Optional port number (1-4) to use as the player.
                     If not specified, uses port 1.

    Returns:
        ParsedGame containing metadata and frame data

    Raises:
        FileNotFoundError: If replay file doesn't exist
        ValueError: If replay file is invalid or corrupted
    """
    path = Path(path)

    if not path.exists():
        raise FileNotFoundError(f"Replay file not found: {path}")

    if not path.suffix.lower() == ".slp":
        raise ValueError(f"Expected .slp file, got: {path.suffix}")

    if HAS_PEPPI:
        return _parse_with_peppi(path, player_port)
    else:
        return _parse_mock(path)


def _parse_with_peppi(path: Path, player_port: Optional[int] = None) -> ParsedGame:
    """Parse replay using peppi-py library.

    peppi-py uses PyArrow columnar arrays for efficient storage.
    We iterate through frame indices to extract per-frame data.
    """
    game = peppi_py.read_slippi(str(path))

    # Extract metadata
    start = game.start
    frames_data = game.frames

    # Find active player ports from game.start
    active_ports = []
    for i, player in enumerate(start.players):
        if player is not None:
            active_ports.append(i)

    if len(active_ports) < 2:
        raise ValueError(f"Expected at least 2 players, found {len(active_ports)}")

    # Determine player and opponent indices in frames.ports
    # player_port is 1-indexed (1-4), but frames.ports is indexed by active players
    if player_port is not None:
        # Find which index in frames.ports corresponds to requested port
        port_idx = player_port - 1  # Convert to 0-indexed port number
        if port_idx in active_ports:
            player_idx = active_ports.index(port_idx)
        else:
            logger.warning(f"Requested port {player_port} not found, using first port")
            player_idx = 0
    else:
        player_idx = 0

    opponent_idx = 1 if player_idx == 0 else 0

    # Get actual port numbers
    player_port_num = active_ports[player_idx]
    opponent_port_num = active_ports[opponent_idx]

    # Get character and stage info
    player_char = _safe_character(start.players[player_port_num].character)
    opponent_char = _safe_character(start.players[opponent_port_num].character)
    stage = _safe_stage(start.stage)

    # Get frame data arrays
    num_frames = len(frames_data.id)
    frame_ids = frames_data.id

    # Get port data for player and opponent
    player_port_data = frames_data.ports[player_idx].leader
    opponent_port_data = frames_data.ports[opponent_idx].leader

    # Extract all frames
    frames: list[FrameData] = []

    for i in range(num_frames):
        frame_id = int(frame_ids[i])

        # Extract player state
        player_state = _extract_player_state(player_port_data, i)

        # Extract opponent state
        opponent_state = _extract_player_state(opponent_port_data, i)

        frames.append(FrameData(
            frame=frame_id,
            player=player_state,
            opponent=opponent_state,
            stage=stage,
        ))

    # Determine winner from end data
    winner_port = None
    if hasattr(game, 'end') and game.end is not None:
        end = game.end
        # Check for LRAS (early quit)
        if hasattr(end, 'lras_initiator') and end.lras_initiator is not None:
            # LRAS - the non-initiator wins
            lras_port = end.lras_initiator
            for port in active_ports:
                if port != lras_port:
                    winner_port = port + 1
                    break
        # Otherwise check final stocks
        elif frames:
            last_frame = frames[-1]
            if last_frame.player.stock_count > last_frame.opponent.stock_count:
                winner_port = player_port_num + 1
            elif last_frame.opponent.stock_count > last_frame.player.stock_count:
                winner_port = opponent_port_num + 1
            else:
                # Same stocks - check percent
                if last_frame.player.percent < last_frame.opponent.percent:
                    winner_port = player_port_num + 1
                else:
                    winner_port = opponent_port_num + 1

    metadata = GameMetadata(
        replay_path=str(path),
        player_character=player_char,
        opponent_character=opponent_char,
        stage=stage,
        player_port=player_port_num + 1,  # Convert to 1-indexed
        opponent_port=opponent_port_num + 1,
        duration_frames=num_frames,
        winner_port=winner_port,
    )

    return ParsedGame(metadata=metadata, frames=frames)


def _extract_player_state(port_data, frame_idx: int) -> PlayerState:
    """Extract PlayerState from peppi-py port data at given frame index."""
    pre = port_data.pre
    post = port_data.post

    # Position
    pos_x = float(post.position.x[frame_idx])
    pos_y = float(post.position.y[frame_idx])

    # Core state
    percent = float(post.percent[frame_idx])
    stocks = int(post.stocks[frame_idx])
    action_state = int(post.state[frame_idx])
    direction = float(post.direction[frame_idx])

    # Action frame (state_age)
    action_frame = float(post.state_age[frame_idx]) if post.state_age is not None else 0.0

    # Grounded status (airborne: 0=grounded, 1=airborne)
    is_grounded = int(post.airborne[frame_idx]) == 0 if post.airborne is not None else True

    # Jumps remaining
    jumps_remaining = int(post.jumps[frame_idx]) if post.jumps is not None else 2

    # Shield health
    shield_health = float(post.shield[frame_idx]) if post.shield is not None else 60.0

    # Controller state from pre-frame data
    stick_x = float(pre.joystick.x[frame_idx])
    stick_y = float(pre.joystick.y[frame_idx])
    cstick_x = float(pre.cstick.x[frame_idx])
    cstick_y = float(pre.cstick.y[frame_idx])

    # Triggers - try to get separate L/R values, fall back to combined
    # peppi-py may expose triggers.logical.l/r or triggers.physical.l/r
    # depending on version and slippi file version
    trigger_l_value = 0.0
    trigger_r_value = 0.0

    if hasattr(pre.triggers, 'logical'):
        # Newer peppi structure with separate L/R
        trigger_l_value = float(pre.triggers.logical.l[frame_idx]) if pre.triggers.logical.l is not None else 0.0
        trigger_r_value = float(pre.triggers.logical.r[frame_idx]) if pre.triggers.logical.r is not None else 0.0
    elif hasattr(pre.triggers, 'l'):
        # Alternative structure
        trigger_l_value = float(pre.triggers.l[frame_idx]) if pre.triggers.l is not None else 0.0
        trigger_r_value = float(pre.triggers.r[frame_idx]) if pre.triggers.r is not None else 0.0
    else:
        # Combined trigger value - store in both since we can't distinguish
        # This ensures analog-only L-cancels (light press) are captured
        trigger_value = float(pre.triggers[frame_idx])
        trigger_l_value = trigger_value
        trigger_r_value = trigger_value

    # Buttons - peppi uses bitmask
    buttons = int(pre.buttons[frame_idx])

    # Decode button bitmask (Melee button values)
    # A=0x0100, B=0x0200, X=0x0400, Y=0x0800, Z=0x0010, L=0x0040, R=0x0020
    # Note: L=0x0040 and R=0x0020 are DIGITAL presses (hard click)
    # Analog trigger values are separate from digital button state
    button_a = bool(buttons & 0x0100)
    button_b = bool(buttons & 0x0200)
    button_x = bool(buttons & 0x0400)
    button_y = bool(buttons & 0x0800)
    button_z = bool(buttons & 0x0010)
    button_l = bool(buttons & 0x0040)
    button_r = bool(buttons & 0x0020)

    controller = ControllerState(
        stick_x=stick_x,
        stick_y=stick_y,
        cstick_x=cstick_x,
        cstick_y=cstick_y,
        trigger_l=trigger_l_value,  # Analog value (0.0-1.0), independent of digital
        trigger_r=trigger_r_value,  # Analog value (0.0-1.0), independent of digital
        button_a=button_a,
        button_b=button_b,
        button_x=button_x,
        button_y=button_y,
        button_z=button_z,
        button_l=button_l,  # Digital L (hard press)
        button_r=button_r,  # Digital R (hard press)
    )

    return PlayerState(
        position_x=pos_x,
        position_y=pos_y,
        percent=percent,
        stock_count=stocks,
        action_state=action_state,
        action_frame=action_frame,
        facing_direction=1 if direction > 0 else -1,
        is_grounded=is_grounded,
        jumps_remaining=jumps_remaining,
        shield_health=shield_health,
        controller=controller,
    )


def _safe_character(char_id: int) -> Character:
    """Safely convert character ID to Character enum."""
    try:
        return Character(char_id)
    except ValueError:
        logger.warning(f"Unknown character ID: {char_id}, defaulting to FOX")
        return Character.FOX


def _safe_stage(stage_id: int) -> Stage:
    """Safely convert stage ID to Stage enum."""
    try:
        return Stage(stage_id)
    except ValueError:
        logger.warning(f"Unknown stage ID: {stage_id}, defaulting to BATTLEFIELD")
        return Stage.BATTLEFIELD


def _parse_mock(path: Path) -> ParsedGame:
    """Generate mock data for development without peppi-py.

    This allows development and testing without requiring the
    full parsing library to be installed.
    """
    import random

    logger.info(f"Generating mock data for: {path}")

    # Generate mock frames (simulating a ~2 minute game)
    num_frames = 7200  # 2 minutes at 60fps
    frames: list[FrameData] = []

    player_percent = 0.0
    opponent_percent = 0.0
    player_stocks = 4
    opponent_stocks = 4

    for i in range(num_frames):
        # Simulate some game dynamics
        if random.random() < 0.01:  # Occasionally take damage
            if random.random() < 0.5:
                player_percent += random.uniform(5, 20)
            else:
                opponent_percent += random.uniform(5, 20)

        # Simulate stocks
        if player_percent > 150 and random.random() < 0.1:
            player_stocks = max(0, player_stocks - 1)
            player_percent = 0
        if opponent_percent > 150 and random.random() < 0.1:
            opponent_stocks = max(0, opponent_stocks - 1)
            opponent_percent = 0

        player_state = PlayerState(
            position_x=random.uniform(-50, 50),
            position_y=random.uniform(0, 50),
            percent=player_percent,
            stock_count=player_stocks,
            action_state=14,  # Wait state
            action_frame=float(i % 30),
            facing_direction=1,
            is_grounded=True,
            jumps_remaining=2,
            controller=ControllerState(),
        )

        opponent_state = PlayerState(
            position_x=random.uniform(-50, 50),
            position_y=random.uniform(0, 50),
            percent=opponent_percent,
            stock_count=opponent_stocks,
            action_state=14,
            action_frame=float(i % 30),
            facing_direction=-1,
            is_grounded=True,
            jumps_remaining=2,
            controller=ControllerState(),
        )

        frames.append(FrameData(
            frame=i - 123,
            player=player_state,
            opponent=opponent_state,
            stage=Stage.BATTLEFIELD,
        ))

    metadata = GameMetadata(
        replay_path=str(path),
        player_character=Character.FOX,
        opponent_character=Character.MARTH,
        stage=Stage.BATTLEFIELD,
        player_port=1,
        opponent_port=2,
        duration_frames=num_frames,
        winner_port=1 if player_stocks > opponent_stocks else 2,
    )

    return ParsedGame(metadata=metadata, frames=frames)
