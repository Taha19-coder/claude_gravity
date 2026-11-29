"""Budget enforcement for tasks."""

from dataclasses import dataclass
from typing import Optional


@dataclass
class BudgetCheck:
    """Result of a budget check."""
    within_budget: bool
    reason: Optional[str] = None
    token_usage: int = 0
    token_budget: int = 0
    estimated_cost: float = 0.0
    cost_budget: float = 0.0


def check_token_budget(
    actual_usage: int,
    budget: int,
) -> BudgetCheck:
    """Check if token usage is within budget.

    Args:
        actual_usage: Current token usage.
        budget: Maximum allowed tokens.

    Returns:
        BudgetCheck with result.
    """
    if budget <= 0:
        return BudgetCheck(within_budget=True, token_usage=actual_usage, token_budget=budget)

    if actual_usage >= budget:
        return BudgetCheck(
            within_budget=False,
            reason=f"Token budget exceeded: {actual_usage} / {budget}",
            token_usage=actual_usage,
            token_budget=budget,
        )

    return BudgetCheck(
        within_budget=True,
        token_usage=actual_usage,
        token_budget=budget,
    )


def check_cost_budget(
    estimated_cost: float,
    budget: float,
) -> BudgetCheck:
    """Check if estimated cost is within budget.

    Args:
        estimated_cost: Current estimated cost.
        budget: Maximum allowed cost.

    Returns:
        BudgetCheck with result.
    """
    if budget <= 0:
        return BudgetCheck(
            within_budget=True,
            estimated_cost=estimated_cost,
            cost_budget=budget,
        )

    if estimated_cost >= budget:
        return BudgetCheck(
            within_budget=False,
            reason=f"Cost budget exceeded: ${estimated_cost:.2f} / ${budget:.2f}",
            estimated_cost=estimated_cost,
            cost_budget=budget,
        )

    return BudgetCheck(
        within_budget=True,
        estimated_cost=estimated_cost,
        cost_budget=budget,
    )


def check_retry_limit(
    retry_count: int,
    max_retries: int,
) -> BudgetCheck:
    """Check if retry count is within limit.

    Args:
        retry_count: Current number of retries.
        max_retries: Maximum allowed retries.

    Returns:
        BudgetCheck with result.
    """
    if retry_count >= max_retries:
        return BudgetCheck(
            within_budget=False,
            reason=f"Max retries exceeded: {retry_count} / {max_retries}",
        )

    return BudgetCheck(within_budget=True)
