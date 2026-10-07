from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from etl.seed.seed_data import (
        SeedSummary,
        check_development_environment,
        get_seed_uuid,
        reset_seed_data,
        seed_development_data,
    )

__all__ = [
    "SeedSummary",
    "check_development_environment",
    "get_seed_uuid",
    "reset_seed_data",
    "seed_development_data",
]


def __getattr__(name: str):
    if name in __all__:
        import etl.seed.seed_data as _m
        return getattr(_m, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
