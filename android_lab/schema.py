"""Stable JSON schema for Android performance measurements."""
from dataclasses import dataclass, asdict, field
from typing import Any

STATUSES = {"measured", "estimated", "unavailable", "unsupported"}
CONFIDENCES = {"high", "medium", "low"}

@dataclass
class Metric:
    value: Any = None
    unit: str = ""
    status: str = "unavailable"
    confidence: str = "low"
    limitations: str = ""
    source: str = ""
    timestamp: float | None = None

    def __post_init__(self):
        if self.status not in STATUSES: raise ValueError(f"Invalid metric status: {self.status}")
        if self.confidence not in CONFIDENCES: raise ValueError(f"Invalid confidence: {self.confidence}")

    def to_dict(self): return asdict(self)

@dataclass
class SessionManifest:
    schema_version: int = 1
    session_id: str = ""
    serial: str = ""
    package: str = ""
    started_at: str = ""
    ended_at: str = ""
    duration_seconds: float = 0
    device: dict = field(default_factory=dict)
    package_info: dict = field(default_factory=dict)
    phases: list = field(default_factory=list)
    warnings: list = field(default_factory=list)
    metrics: dict = field(default_factory=dict)
    def to_dict(self): return asdict(self)
