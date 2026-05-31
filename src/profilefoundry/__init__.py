"""ProfileFoundry — a generator + SDK for structured, internally-consistent,
linked, temporally coherent synthetic Person Objects.

The public surface area is intentionally tiny. See the project README for
worked examples.
"""

__version__ = "0.1.0.dev0"

from profilefoundry.schema import (  # noqa: E402,F401
    CURRENT_SCHEMA_VERSION,
    Person,
)

__all__ = ["__version__", "CURRENT_SCHEMA_VERSION", "Person"]
