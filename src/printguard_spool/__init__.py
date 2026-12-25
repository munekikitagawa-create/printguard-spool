"""Local single-page PDF preflight and guarded submission."""

from ._guard import Outcome, PrintGuard, Result
from ._paper import Paper, PreflightError, Raster, preflight

__all__ = ["Outcome", "Paper", "PreflightError", "PrintGuard", "Raster", "Result", "preflight"]
