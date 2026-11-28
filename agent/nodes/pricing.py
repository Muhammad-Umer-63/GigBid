"""Price the sample job from its budget band, the configured floor and mock balance."""

from agent.handoffs import PriceQuote
from agent.marketplace_port import ConnectsBalance, Job
from agent.state import GigBidState, event


async def quote_price(state: GigBidState, services, floor_usd: float) -> dict:
    job = Job.model_validate(state["job"])
    result = await services.read("pricing", "get_connects_balance", {}, call_id="pricing-balance")
    balance = ConnectsBalance.model_validate(result["balance"]).available
    supported_currency = job.budget.currency == "USD"
    amount = round(max(floor_usd, (job.budget.min + job.budget.max) / 2), 2) if supported_currency else None
    feasible = amount is not None and amount <= job.budget.max and job.connects_cost <= balance
    quote = PriceQuote(amount=amount, currency=job.budget.currency, connects_required=job.connects_cost,
                       connects_available=balance, feasible=feasible,
                       rationale="Use the client budget midpoint or configured USD floor, whichever is higher. "
                                 "The mock Connects balance must cover the quoted cost.")
    return {"price_quote": quote.model_dump(),
            "trace": event("pricing", tool="get_connects_balance", amount=amount, feasible=feasible)}
