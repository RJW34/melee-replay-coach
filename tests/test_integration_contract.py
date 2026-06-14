from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def test_integration_contract_records_public_private_boundaries() -> None:
    text = (ROOT / "docs" / "INTEGRATION_CONTRACT.md").read_text(encoding="utf-8")
    lowered = text.lower()

    required_phrases = [
        "public, user-facing replay analysis",
        "mrc analyze",
        "meleecombovideomaker",
        "highlightwindow",
        "plan-fixture",
        "combo-highlight-window/v1",
        "rjw34/melee",
        "decomp/fork history",
        "generated `release/` trees",
        "private `.slp` replays",
        "hermes integration",
        "keep this repo out of persistent rotation",
        "native calculator parity",
        "fresh prepublish transcript",
    ]

    for phrase in required_phrases:
        assert phrase in lowered
