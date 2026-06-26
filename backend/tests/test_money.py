from app.utils.money import rupees_to_paise, paise_to_rupees


def test_rupees_to_paise():
    assert rupees_to_paise(10.0) == 1000
    assert rupees_to_paise(0.5) == 50
    assert rupees_to_paise(1234.56) == 123456


def test_paise_to_rupees():
    assert paise_to_rupees(1000) == 10.0
    assert paise_to_rupees(50) == 0.5


def test_round_trip():
    assert paise_to_rupees(rupees_to_paise(999.99)) == 999.99
