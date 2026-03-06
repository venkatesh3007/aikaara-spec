"""Correct implementation of payment processing."""
from decimal import Decimal, ROUND_HALF_UP


def process_payment(amount, currency, fee_rate):
    """Process a payment with fee calculation.
    
    Returns (total, fee, net) as Decimals.
    """
    amount = Decimal(str(amount))
    fee_rate = Decimal(str(fee_rate))
    
    fee = (amount * fee_rate).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    net = amount - fee
    total = amount
    
    return (total, fee, net)
