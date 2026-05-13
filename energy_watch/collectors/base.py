"""Base collector interface."""

import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import List

from energy_watch.models import Signal


@dataclass
class CollectorResult:
    source_name: str
    signals: List[Signal] = field(default_factory=list)
    status: str = "ok"  # ok, error, partial, skipped
    error_message: str = ""
    results_count: int = 0

    def __post_init__(self):
        self.results_count = len(self.signals)


class BaseCollector(ABC):
    """Abstract base for all collectors."""

    def __init__(self, config: dict, dry_run: bool = False):
        self.config = config
        self.dry_run = dry_run
        self.logger = logging.getLogger(self.__class__.__name__)

    @property
    @abstractmethod
    def source_name(self) -> str:
        ...

    @abstractmethod
    def collect(self) -> CollectorResult:
        ...

    def _make_result(self, signals: List[Signal], status: str = "ok", error: str = "") -> CollectorResult:
        result = CollectorResult(
            source_name=self.source_name,
            signals=signals,
            status=status,
            error_message=error,
        )
        result.results_count = len(signals)
        return result
