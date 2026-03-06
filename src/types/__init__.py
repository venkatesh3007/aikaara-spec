"""Built-in type definitions for AikaaraSpec."""

BUILTIN_TYPES = {
    "Int": {"python": "int", "hypothesis": "integers(min_value=-10000, max_value=10000)"},
    "Decimal": {"python": "Decimal", "hypothesis": "decimals(min_value=-10000, max_value=10000, places=2, allow_nan=False, allow_infinity=False)"},
    "String": {"python": "str", "hypothesis": "text(min_size=0, max_size=100)"},
    "Bool": {"python": "bool", "hypothesis": "booleans()"},
    "Date": {"python": "date", "hypothesis": "dates()"},
    "DateTime": {"python": "datetime", "hypothesis": "datetimes()"},
    "Money": {"python": "Decimal", "hypothesis": "decimals(min_value=0, max_value=1000000, places=2, allow_nan=False, allow_infinity=False)"},
    "Percentage": {"python": "Decimal", "hypothesis": "decimals(min_value=0, max_value=100, places=2, allow_nan=False, allow_infinity=False)"},
    "Duration": {"python": "int", "hypothesis": "integers(min_value=0, max_value=36500)"},
}
