"""Factory helpers for calculator backend selection."""

from typing import Literal

from .interface import CalculatorInterface, StubCalculator

CalculatorBackend = Literal["stub", "browser", "native"]


def create_calculator_backend(
    backend: CalculatorBackend | str,
    *,
    pal_version: bool = False,
) -> CalculatorInterface:
    """Create a calculator backend without changing the global calculator.

    The browser backend remains the public default for calculator-enhanced analysis.
    The native backend is selectable for offline experiments, but should not become
    the default until parity has been validated against trusted known values.
    """
    normalized = backend.lower().strip()

    if normalized == "stub":
        return StubCalculator()
    if normalized == "browser":
        from .browser import BrowserCalculator

        return BrowserCalculator()
    if normalized == "native":
        from .native import create_native_calculator

        return create_native_calculator(pal_version=pal_version)

    supported = ", ".join(("stub", "browser", "native"))
    raise ValueError(
        f"Unsupported calculator backend '{backend}'. Expected one of: {supported}."
    )
