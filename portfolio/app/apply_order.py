from sqlalchemy import delete, select, update
from sqlalchemy.dialects.mysql import insert
from app.models import Azioni, Portfolio


def apply_order(session, order):
    """Restituisce (applicato, motivo). Il commit lo fa chi chiama."""
    pid, sym, q, p = order["portfolio_id"], order["symbol"].upper(), order["quantity"], order["price_cents"]
    cost = q * p
    mine = (Portfolio.id == pid) & (Portfolio.email == order["email"].lower())
    if session.scalar(select(Portfolio.id).where(mine)) is None:
        return False, "portfolio not found"
    if order["side"] == "BUY":

        res = session.execute(update(Portfolio).where(mine, Portfolio.capital_cents >= cost)
                              .values(capital_cents=Portfolio.capital_cents - cost))
        if res.rowcount == 0:
            return False, "insufficient cash"
        stmt = insert(Azioni).values(portfolio_id=pid, symbol=sym, amount=q, avg_cost_cents=p)
        session.execute(stmt.on_duplicate_key_update([
            ("avg_cost_cents", (Azioni.avg_cost_cents * Azioni.amount + q * p) / (Azioni.amount + q)),
            ("amount", Azioni.amount + q),
        ]))
    else:
        res = session.execute(update(Azioni).where(Azioni.portfolio_id == pid, Azioni.symbol == sym,
                                                   Azioni.amount >= q)
                              .values(amount=Azioni.amount - q))
        if res.rowcount == 0:
            return False, "insufficient shares"

        session.execute(delete(Azioni).where(Azioni.portfolio_id == pid, Azioni.symbol == sym,
                                             Azioni.amount == 0))
        session.execute(update(Portfolio).where(mine)
                        .values(capital_cents=Portfolio.capital_cents + cost))

    return True, ""
