from abc import ABC, abstractmethod

# Global registry of feature computers
_REGISTRY: dict[str, type["FeatureComputer"]] = {}


def register(name: str):
    """Decorator to register a feature computer by method name."""
    def wrapper(cls: type["FeatureComputer"]):
        _REGISTRY[name] = cls
        return cls
    return wrapper


def get_computer(name: str) -> "FeatureComputer":
    """Look up and instantiate a registered feature computer."""
    if name not in _REGISTRY:
        raise ValueError(
            f"Unknown feature method '{name}'. "
            f"Available: {', '.join(sorted(_REGISTRY.keys()))}"
        )
    return _REGISTRY[name]()


def list_methods() -> list[str]:
    """List all registered method names."""
    return sorted(_REGISTRY.keys())


class FeatureComputer(ABC):
    """Base class for all feature computers.

    Each computer takes two values (from record A and record B for a single
    column) and returns a dict of named feature values.
    """

    @abstractmethod
    def feature_names(self, column: str) -> list[str]:
        """Return the feature names this computer produces for a given column."""

    @abstractmethod
    def compute(
        self, value_a: str | None, value_b: str | None, column: str,
    ) -> dict[str, float | int | bool | None]:
        """Compute features for a pair of values.

        Returns a dict mapping feature names to values.
        Missing/null inputs should produce appropriate missing indicators.
        """

    def _either_missing(
        self, a: str | None, b: str | None,
    ) -> bool:
        """Check if either value is null or empty."""
        return not a or not b
