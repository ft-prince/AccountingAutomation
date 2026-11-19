"""Writes a binary HDFC NetBanking-style .xls statement for the demo (Nov 2026).
Credits pay real open invoices in the demo org so auto-match has something to find."""
import sys
from decimal import Decimal as D

import xlwt

OPENING = D("90586823.00")
ROWS = [  # date, narration (list = wrapped onto a 2nd row), ref, debit, credit
    ("03/11/26", "NEFT CR-ICIC0000104-ADANI PORTS SYSTEMS-NEXREN AI-CITIN26110312345", "CITIN26110312345", "", "370048.00"),
    ("04/11/26", "UPI-ZOHO CORPORATION-ZOHO@ICICI-ICIC0DC0099-631511112222-ZOH-00072", "0000631511112222", "5055.00", ""),
    ("05/11/26", "IMPS-631512345678-GODREJ FACTORY CLOUD-HDFC-XXXXXXXX9911-NX 0312", "0000631512345678", "", "85845.00"),
    ("06/11/26", ["RTGS CR-UTIB0000004-TATA STEEL DIGITAL LIMITED-NEXREN AI PRIVATE", "LIMITED-UTIBR52026110600112233"], "UTIBR52026110600112233", "", "552240.00"),
    ("07/11/26", "POS 416021XXXXXX4321 MAKEMYTRIP INDIA", "0000000000006081", "18450.00", ""),
    ("10/11/26", "NEFT DR-ICIC0000001-AMAZON WEB SERVICES INDIA-NETBANK, MUM-N314260098765432-AMA-00029", "N314260098765432", "73892.00", ""),
    ("11/11/26", "UPI-RELIANCE INDUSTRIAL IOT-RIL.AP@HDFCBANK-HDFC0000001-631598765432-INV 0086", "0000631598765432", "", "336300.00"),
    ("12/11/26", "CHQ PAID-MICR CTS-MU-PRIME WORKSPACE RENT LLP", "0000000000412233", "99297.00", ""),
    ("13/11/26", "ACH D- TP ACH ICICIPRULIFE-8811223344", "0000008811223344", "4500.00", ""),
    ("14/11/26", "NEFT CR-SBIN0000300-ASHOK LEYLAND TELEMETRY-NEXREN AI-SBIN426318009876", "SBIN426318009876", "", "137824.00"),
    ("17/11/26", "NEFT CHGS INCL GST", "", "5.90", ""),
    # v2 take: rows above were imported in v1 and dedupe; these are new
    ("18/11/26", "NEFT CR-HDFC0000240-HINDALCO SENSORS-NEXREN AI-HDFCN52026111800451", "HDFCN52026111800451", "", "154344.00"),
    ("18/11/26", "UPI-BHARAT FORGE ANALYTICS-BFA.PAY@AXISBANK-UTIB0000100-632211223344-INV 0227", "0000632211223344", "", "140125.00"),
    ("19/11/26", ["RTGS CR-DEUT0784PBC-SIEMENS INDIA PARTNER PRIVATE LIMITED-NEXREN", "AI-DEUTR52026111900987654"], "DEUTR52026111900987654", "", "519200.00"),
    ("19/11/26", "NEFT DR-CITI0100000-ELEMENT14 INDIA-NETBANK, MUM-N323260077665544-ELE-00111", "N323260077665544", "102424.00", ""),
    ("19/11/26", "IMPS-632398765401-MAHINDRA AUTOMATION-MAHB-XXXXXXXX2201-NX 0113", "0000632398765401", "", "276120.00"),
]

wb = xlwt.Workbook()
ws = wb.add_sheet("Sheet 1")
r = 0
def put(*cells):
    global r
    for c, v in enumerate(cells):
        ws.write(r, c, v)
    r += 1

put("HDFC BANK Ltd.", "", "", "", "Page No .: 1")
put("NEXREN AI PRIVATE LIMITED", "", "", "", "Statement of accounts")
put("Account Branch :", "ANDHERI EAST, MUMBAI")
put("Account No :", "50200012344321", "", "", "A/C Open Date :", "03/07/2025")
put("Account Type :", "CURRENT ACCOUNT", "", "", "RTGS/NEFT IFSC :", "HDFC0000060")
put("From :", "01/11/2026", "To :", "19/11/2026")
put()
put("Date", "Narration", "Chq./Ref.No.", "Value Dt", "Withdrawal Amt.", "Deposit Amt.", "Closing Balance")
put(*["*" * 12] * 7)
bal = OPENING
for d, narr, ref, dr, cr in ROWS:
    bal += D(cr or "0") - D(dr or "0")
    first, *rest = narr if isinstance(narr, list) else [narr]
    put(d, first, ref, d, float(dr) if dr else "", float(cr) if cr else "", float(bal))
    for line in rest:
        put("", line)
put(*["*" * 12] * 7)
put("STATEMENT SUMMARY :-")
put("Opening Balance", "Dr Count", "Cr Count", "Debits", "Credits", "Closing Bal")
wb.save(sys.argv[1])
print("closing", bal)
