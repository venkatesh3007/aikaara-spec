"""Buggy implementation of payment processing — subtle errors."""
from decimal import Decimal, ROUND_HALF_UP


def process_payment(amount, currency, fee_rate):
    """Process a payment with fee calculation.
    
    BUG 1: Uses float rounding instead of Decimal quantize
    BUG 2: Adds fee instead of subtracting (net = amount + fee)
    """
    amount = Decimal(str(amount))
    fee_rate = Decimal(str(fee_rate))
    
    # BUG: round() with float loses precision on edge cases
    fee = round(float(amount * fee_rate), 2)
    fee = Decimal(str(fee))
    
    # BUG: addition instead of subtraction
    net = amount + fee
    total = amount
    
    return (total, fee, net)
