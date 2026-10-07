import os
import sys
from pathlib import Path

# Automatically ensure backend directory is on sys.path for model resolution
_backend_path = Path(__file__).resolve().parent.parent / "backend"
if _backend_path.exists() and str(_backend_path) not in sys.path:
    sys.path.insert(0, str(_backend_path))

from typing import TYPE_CHECKING

from etl.config import ETLConfig, get_etl_config

if TYPE_CHECKING:
    from etl.pipeline import PipelineResult, run_pipeline

__all__ = [
    "ETLConfig",
    "get_etl_config",
    "PipelineResult",
    "run_pipeline",
]


def __getattr__(name: str):
    if name in ("PipelineResult", "run_pipeline"):
        from etl.pipeline import PipelineResult, run_pipeline

        if name == "PipelineResult":
            return PipelineResult
        if name == "run_pipeline":
            return run_pipeline
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
