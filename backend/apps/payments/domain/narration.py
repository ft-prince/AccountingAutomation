"""HDFC narration → (channel, counterparty, UTR). Pure; no Django.

Shapes as HDFC prints them:
  UPI-<name>-<vpa>-<ifsc>-<12-digit RRN>-<note>
  NEFT CR|DR-<ifsc>-<name>-...-<UTR>       RTGS CR|DR-<ifsc>-<name>-...-<UTR>
  IMPS-<12-digit RRN>-<name>-<bank>-<acct>-<note>
  POS <card> <merchant>   ME DC SI <card> <merchant>
  CHQ PAID-MICR CTS-<city>-<name>   ACH D- [TP ACH] <name>-<ref>
  NWD-/ATW-/EAW- (ATM)   FT - CR|DR - <acct> - <name>
Informational only: shown in the bank screen; matching still runs on amount/date/narration.
"""

import re
from dataclasses import dataclass

IFSC = re.compile(r"^[A-Z]{4}0[A-Z0-9]{6}$")
RRN = re.compile(r"^\d{12}$")
UTR = re.compile(r"^(?=.*\d{6})[A-Z0-9]{12,22}$")  # 12+ chars rules out the 11-char IFSC
NEFT_RTGS = re.compile(r"^(NEFT|RTGS) (CR|DR)-")
CARD = re.compile(r"^(?:POS|ME DC SI) \S+ (.+)$")
ACH = re.compile(r"^ACH [DC]-\s*(?:TP ACH\s+)?([^-]+)")
CASH_PREFIXES = ("NWD-", "ATW-", "EAW-", "CASH DEP", "CASH WDL")
CHARGE_MARKERS = ("CHGS", "CHARGES", "IGST-", "CGST-", "SGST-")


@dataclass(frozen=True)
class Narration:
    channel: str  # upi neft rtgs imps card cheque ach cash charges interest transfer other
    counterparty: str
    utr: str


def _part(parts: list[str], i: int) -> str:
    return parts[i].strip() if len(parts) > i else ""


def _first(parts: list[str], pattern: re.Pattern[str]) -> str:
    return next((p.strip() for p in parts if pattern.match(p.strip())), "")


def parse_narration(text: str) -> Narration:
    t = " ".join(text.upper().split())
    parts = t.split("-")
    if t.startswith("UPI-"):
        return Narration("upi", _part(parts, 1), _first(parts[2:], RRN))
    if m := NEFT_RTGS.match(t):
        name_at = 2 if IFSC.match(_part(parts, 1)) else 1  # IFSC segment is sometimes absent
        utr = _first(parts[name_at + 1 :], UTR)
        return Narration(m.group(1).lower(), _part(parts, name_at), utr)
    if t.startswith("IMPS-"):
        rrn = _part(parts, 1)
        return Narration("imps", _part(parts, 2), rrn if RRN.match(rrn) else "")
    if m := CARD.match(t):
        return Narration("card", m.group(1).strip(), "")
    if t.startswith("CHQ"):
        name = parts[-1].strip() if t.startswith("CHQ PAID") else ""
        return Narration("cheque", name, "")
    if m := ACH.match(t):
        return Narration("ach", m.group(1).strip(), "")
    if t.startswith(CASH_PREFIXES):
        return Narration("cash", "", "")
    if any(c in t for c in CHARGE_MARKERS):
        return Narration("charges", "", "")
    if "INTEREST" in t:
        return Narration("interest", "", "")
    if t.startswith("FT "):
        return Narration("transfer", parts[-1].strip(), "")
    return Narration("other", "", "")
