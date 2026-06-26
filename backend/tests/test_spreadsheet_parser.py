"""Tests for spreadsheet_parser.py — no LLM calls, pure pandas logic."""
import csv
import io
import tempfile
import os
import pytest

from app.services.spreadsheet_parser import parse_spreadsheet


def _write_csv(rows: list[list], header: list) -> str:
    f = tempfile.NamedTemporaryFile(mode="w", suffix=".csv", delete=False, encoding="utf-8")
    writer = csv.writer(f)
    writer.writerow(header)
    writer.writerows(rows)
    f.close()
    return f.name


def test_hdfc_style_debit_credit():
    """HDFC-style: separate Withdrawal and Deposit columns."""
    path = _write_csv(
        [
            ["01/06/2025", "Swiggy order", "", "01/06/2025", "450.00", "", "12000.00"],
            ["05/06/2025", "Salary credit", "", "05/06/2025", "", "50000.00", "62000.00"],
        ],
        ["Date", "Narration", "Chq/Ref", "Value Dt", "Withdrawal Amt.(INR)", "Deposit Amt.(INR)", "Closing Balance(INR)"],
    )
    try:
        txns = parse_spreadsheet(path)
        assert len(txns) == 2
        # Expense: negative
        swiggy = next(t for t in txns if "Swiggy" in t["description"])
        assert swiggy["amount"] == -450.0
        assert swiggy["balance_after"] == 12000.0
        # Income: positive
        salary = next(t for t in txns if "Salary" in t["description"])
        assert salary["amount"] == 50000.0
    finally:
        os.unlink(path)


def test_sbi_style():
    """SBI-style: Debit and Credit as separate columns."""
    path = _write_csv(
        [
            ["15/06/2025", "ZOMATO", "", "", "299.00", "", "9800.00"],
            ["20/06/2025", "ATM WITHDRAWAL", "", "", "5000.00", "", "4800.00"],
        ],
        ["Txn Date", "Description", "Ref No./Cheque No.", "Value Date", "Debit", "Credit", "Balance"],
    )
    try:
        txns = parse_spreadsheet(path)
        assert len(txns) == 2
        zomato = next(t for t in txns if "ZOMATO" in t["description"])
        assert zomato["amount"] == -299.0
    finally:
        os.unlink(path)


def test_single_amount_column():
    """Single signed Amount column."""
    path = _write_csv(
        [
            ["2025-06-01", "Amazon Pay", "-1200.00", ""],
            ["2025-06-15", "Freelance income", "25000.00", ""],
        ],
        ["Transaction Date", "Transaction Details", "Amount", "Balance"],
    )
    try:
        txns = parse_spreadsheet(path)
        assert len(txns) == 2
        amazon = next(t for t in txns if "Amazon" in t["description"])
        assert amazon["amount"] == -1200.0
        income = next(t for t in txns if "Freelance" in t["description"])
        assert income["amount"] == 25000.0
    finally:
        os.unlink(path)


def test_rows_with_missing_date_skipped():
    path = _write_csv(
        [
            ["", "Mystery entry", "-100"],
            ["2025-06-10", "Valid entry", "-200"],
        ],
        ["Date", "Description", "Amount"],
    )
    try:
        txns = parse_spreadsheet(path)
        assert len(txns) == 1
        assert txns[0]["description"] == "Valid entry"
    finally:
        os.unlink(path)


def test_all_currencies_default_inr():
    path = _write_csv(
        [["2025-06-01", "Coffee shop", "-150"]],
        ["Date", "Description", "Amount"],
    )
    try:
        txns = parse_spreadsheet(path)
        assert txns[0]["currency"] == "INR"
    finally:
        os.unlink(path)


def test_parse_returns_required_keys():
    path = _write_csv(
        [["2025-06-01", "Test merchant", "-500"]],
        ["Date", "Description", "Amount"],
    )
    try:
        txns = parse_spreadsheet(path)
        required = {"date", "time", "description", "merchant_detail", "amount", "currency"}
        assert required.issubset(txns[0].keys())
    finally:
        os.unlink(path)


def test_commas_in_amounts():
    """Amounts formatted with thousands commas."""
    path = _write_csv(
        [["01/07/2025", "Rent payment", "25,000.00", ""]],
        ["Date", "Particulars", "Debit", "Balance"],
    )
    try:
        txns = parse_spreadsheet(path)
        assert txns[0]["amount"] == -25000.0
    finally:
        os.unlink(path)
