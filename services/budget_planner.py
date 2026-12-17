
from typing import Any

# Initial allocation proportions.
# These are percentages, not fixed rupee budgets.
DEFAULT_ALLOCATIONS = {
    "venue": 150000,
    "catering": 250000,
    "decoration": 120000,
    "photography": 70000,
    "makeup": 30000,
    "transport": 50000,
}

CATEGORIES = list(DEFAULT_ALLOCATIONS.keys())

BASE_ALLOCATED = sum(DEFAULT_ALLOCATIONS.values())
DEFAULT_CONTINGENCY_RATIO = 0.1625


def create_budget_plan(
    total_budget: float,
    allocations: dict[str, float] | None = None,
) -> dict[str, Any]:

    if total_budget <= 0:
        raise ValueError("Total budget must be positive.")

    if allocations is None:
        # Scale category proportions to the user's actual budget.
        available_for_categories = (
            total_budget * (1 - DEFAULT_CONTINGENCY_RATIO)
        )

        category_budgets = {
            category: round(
                available_for_categories
                * (amount / BASE_ALLOCATED)
            )
            for category, amount in DEFAULT_ALLOCATIONS.items()
        }
    else:
        category_budgets = allocations.copy()

    if set(category_budgets) != set(CATEGORIES):
        raise ValueError("All six service categories are required.")

    if any(value < 0 for value in category_budgets.values()):
        raise ValueError("Category budgets cannot be negative.")

    allocated = sum(category_budgets.values())

    if allocated > total_budget:
        raise ValueError("Category allocations exceed total budget.")

    contingency = total_budget - allocated

    return {
        "total_budget": total_budget,
        "category_budgets": category_budgets,
        "allocated_budget": allocated,
        "contingency": contingency,
        "remaining_budget": contingency,
    }


def reallocate_budget(
    current_allocations: dict[str, float],
    target_category: str,
    new_target_budget: float,
    compromise_category: str,
) -> dict[str, float]:

    if target_category not in CATEGORIES:
        raise ValueError("Invalid target category.")

    if compromise_category not in CATEGORIES:
        raise ValueError("Invalid compromise category.")

    if target_category == compromise_category:
        raise ValueError("Categories must be different.")

    if new_target_budget < 0:
        raise ValueError("Budget cannot be negative.")

    if set(current_allocations) != set(CATEGORIES):
        raise ValueError("All six service categories are required.")

    if any(value < 0 for value in current_allocations.values()):
        raise ValueError("Existing allocations cannot be negative.")

    updated = current_allocations.copy()

    difference = new_target_budget - updated[target_category]

    if difference <= 0:
        updated[target_category] = new_target_budget
        return updated

    available = updated[compromise_category]

    if difference > available:
        raise ValueError(
            "Selected compromise category does not have enough budget."
        )

    updated[target_category] = new_target_budget
    updated[compromise_category] -= difference

    return updated


def validate_budget_plan(
    total_budget: float,
    allocations: dict[str, float],
) -> bool:

    if total_budget <= 0:
        return False

    if set(allocations) != set(CATEGORIES):
        return False

    if any(value < 0 for value in allocations.values()):
        return False

    return sum(allocations.values()) <= total_budget
