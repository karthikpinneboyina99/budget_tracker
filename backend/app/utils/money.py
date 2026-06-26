def rupees_to_paise(rupees: float) -> int:
    return round(rupees * 100)


def paise_to_rupees(paise: int) -> float:
    return paise / 100


def format_inr(paise: int) -> str:
    rupees = paise / 100
    return f"₹{rupees:,.2f}"
