"""Shared metering for local and hosted hybrid runs."""
from traceability import budget

RERANKER = "claude-haiku-5-5"


class HybridBudget(budget.Budget):
    """Include Haiku and assessment calls in the same soft limit."""

    def __init__(self, model, max_usd, prices=None):
        super().__init__(model, max_usd, prices)
        self.rerank_usd = 0.0

    def add_rerank(self, usage, model):
        if model != RERANKER:
            raise ValueError(f"Unexpected reranking model {model}")
        call = budget.Budget(model, prices=(0.10, 0.50, 0.01))
        call.add(usage)
        with self.lock:
            self.spent += call.spent
            self.rerank_usd += call.spent

    def report(self):
        return {**super().report(), "reranking_usd": round(self.rerank_usd, 6)}
