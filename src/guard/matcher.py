"""Contract matcher — find relevant contracts for a given intent."""
from .intent import Intent, Category
from .contracts import ALL_CONTRACTS, Contract


# Map categories to contract categories
CATEGORY_MAP = {
    Category.INFRASTRUCTURE: ["infrastructure"],
    Category.DATABASE: ["database"],
    Category.FILESYSTEM: ["filesystem"],
    Category.DEPLOYMENT: ["deployment"],
    Category.CODE_CHANGE: ["deployment", "secrets"],  # code changes may trigger deploy rules and secrets detection
    Category.READ_ONLY: [],  # no contracts for reads
    Category.UNKNOWN: ["infrastructure", "database", "filesystem", "deployment", "secrets"],  # check all
}


def match_contracts(intent: Intent) -> list[Contract]:
    """Find contracts that apply to the given intent."""
    applicable_categories = CATEGORY_MAP.get(intent.category, [])
    
    # If destructive, also check filesystem contracts
    if intent.destructive and "filesystem" not in applicable_categories:
        applicable_categories.append("filesystem")
    
    matched = [
        c for c in ALL_CONTRACTS
        if c.category in applicable_categories
    ]
    
    return matched
