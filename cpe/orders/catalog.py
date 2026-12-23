"""The installation boundary. Register only reviewed code and independent QA."""
from .profiles import maintenance, totals, metrics, comparison, selection, investigation

FAMILIES = {m.KIND: m for m in (maintenance, totals, metrics, comparison, selection, investigation)}
