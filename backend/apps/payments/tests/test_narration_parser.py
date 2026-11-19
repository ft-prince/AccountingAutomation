"""HDFC narration → channel, counterparty, UTR. Narrations copied in shape from real
HDFC statements (names and numbers changed)."""

import pytest

from apps.payments.domain.narration import Narration, parse_narration


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (
            "UPI-AMAZON WEB SERVICES-AWS.PAY@ICICI-ICIC0DC0099-612345678901-AWS AUG",
            Narration("upi", "AMAZON WEB SERVICES", "612345678901"),
        ),
        (
            "NEFT CR-ICIC0000104-ACME WIDGETS PVT LTD-NEXREN AI PVT LTD-CITIN26081234",
            Narration("neft", "ACME WIDGETS PVT LTD", "CITIN26081234"),
        ),
        (
            "NEFT DR-SBIN0001234-ZETA CLOUD LLP-NETBANK, MUM-N215260012345678-INV 77",
            Narration("neft", "ZETA CLOUD LLP", "N215260012345678"),
        ),
        (
            "RTGS CR-HDFC0000001-BETA STEEL LTD-NEXREN AI-HDFCR52026081900012345",
            Narration("rtgs", "BETA STEEL LTD", "HDFCR52026081900012345"),
        ),
        (
            "IMPS-612398765432-GAMMA TECH-KKBK-XXXXXXXX1234-SETTLEMENT",
            Narration("imps", "GAMMA TECH", "612398765432"),
        ),
        ("POS 416021XXXXXX1234 MAKEMYTRIP INDIA", Narration("card", "MAKEMYTRIP INDIA", "")),
        ("ME DC SI 416021XXXXXX1234 GOOGLE CLOUD", Narration("card", "GOOGLE CLOUD", "")),
        ("CHQ PAID-MICR CTS-MU-OMEGA RENTALS", Narration("cheque", "OMEGA RENTALS", "")),
        ("CHQ DEP - MICR 4 - CLEARING", Narration("cheque", "", "")),
        ("ACH D- TP ACH ICICIPRULIFE-1234567", Narration("ach", "ICICIPRULIFE", "")),
        ("NWD-416021XXXXXX1234-S1ANMU12-MUMBAI", Narration("cash", "", "")),
        ("ATW-416021XXXXXX1234-S1ANMU12-MUMBAI", Narration("cash", "", "")),
        ("CASH DEP ANDHERI EAST", Narration("cash", "", "")),
        ("IGST-VPS2605XXXX-RATE 18.0 -27 (Ref# 1234)", Narration("charges", "", "")),
        ("NEFT CHGS INCL GST 2.36", Narration("charges", "", "")),
        ("CREDIT INTEREST CAPITALISED", Narration("interest", "", "")),
        ("FT - CR - 50200012345678 - NEXREN AI", Narration("transfer", "NEXREN AI", "")),
        ("SOMETHING UNUSUAL", Narration("other", "", "")),
        ("", Narration("other", "", "")),
        # older/short form without the IFSC segment
        (
            "NEFT CR-ACME WIDGETS PVT LTD-HDFCN0123456789012",
            Narration("neft", "ACME WIDGETS PVT LTD", "HDFCN0123456789012"),
        ),
        ("NEFT DR-ZETA CLOUD LLP", Narration("neft", "ZETA CLOUD LLP", "")),
        # malformed: channel recognised, fields absent
        ("UPI-", Narration("upi", "", "")),
        ("NEFT CR-ICIC0000104", Narration("neft", "", "")),
        ("IMPS-ABC-GAMMA TECH", Narration("imps", "GAMMA TECH", "")),
        ("NEFT CR-ICIC0000104-ACME LTD-NEXREN-REF", Narration("neft", "ACME LTD", "")),
    ],
)
def test_parse_hdfc_narration(text: str, expected: Narration) -> None:
    assert parse_narration(text) == expected
