"""What the build surface use case needs."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class BuildSurfaceInputData:
    ticker: str
