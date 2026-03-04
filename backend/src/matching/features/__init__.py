# Import all feature modules to trigger @register decorators
from src.matching.features import (  # noqa: F401
    address,
    date,
    exact,
    numeric,
    phonetic,
    string,
)
from src.matching.features.base import get_computer, list_methods  # noqa: F401
