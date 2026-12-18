"""One-stall pilot tally: reads local private CSVs, prints aggregates only."""
import argparse
import csv
import re
from collections import Counter
from datetime import datetime, timedelta
from decimal import Decimal

ENROLL = "buyer_code,visit_end_uae,consent,kept,coverage"
ORDERS = "order_code,buyer_code,paid_at_uae,awda_source,status,amount_aed"
WINDOW = timedelta(days=30)

def rows(stream, header):
    reader = csv.DictReader(stream, strict=True)
    if reader.fieldnames != header.split(","):
        raise ValueError("wrong CSV header")
    for pos, row in enumerate(reader, 2):
        if None in row or None in row.values():
            raise ValueError(f"wrong number of fields at row {pos}")
        yield pos, row

def stamp(value):
    if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}", value):
        raise ValueError("time must be YYYY-MM-DDTHH:MM (UAE local)")
    try:
        dt = datetime.fromisoformat(value)
    except ValueError:
        raise ValueError("invalid calendar date or time") from None
    if dt.year > 9998:
        raise ValueError("date out of range")
    return dt

def check(test, line, msg):
    if not test:
        raise ValueError(f"row {line}: {msg}")

def tally(enroll, orders, cutoff):
    buyers, seen, converted = {}, set(), set()
    unresolved, exclusions = set(), Counter()
    amount, count = Decimal("0.00"), 0
    for n, r in rows(enroll, ENROLL):
        b = r["buyer_code"]
        check(re.fullmatch(r"B-[0-9A-F]{12}", b) and b not in buyers, n,
              "invalid or repeated buyer code")
        dt = stamp(r["visit_end_uae"])
        check(dt <= cutoff, n, "visit is after cutoff")
        check(r["consent"] == "yes", n, "delete rows without active consent")
        check(r["kept"] in ("yes", "no", "unknown"), n, "invalid Keep choice")
        check(r["coverage"] in ("open", "complete", "unknown"), n, "invalid coverage")
        mature = cutoff >= dt + WINDOW
        check(mature or r["coverage"] != "complete", n, "complete before day 30")
        buyers[b] = (dt, mature)
        if mature and r["coverage"] != "complete":
            unresolved.add(b)
    for n, r in rows(orders, ORDERS):
        b, o = r["buyer_code"], r["order_code"]
        check(re.fullmatch(r"O-[0-9A-F]{12}", o) and o not in seen, n,
              "invalid or repeated order code")
        seen.add(o)
        check(b in buyers, n, "unknown buyer; remove unmatched or withdrawn rows")
        dt = stamp(r["paid_at_uae"])
        check(dt <= cutoff, n, "payment is after cutoff")
        source, status = r["awda_source"], r["status"]
        check(source in ("yes","no","unknown"), n, "invalid AWDA source")
        check(status in ("settled","refunded","partial_refund","unresolved"), n, "invalid status")
        a = r["amount_aed"]
        check(re.fullmatch(r"[0-9]{1,9}(?:\.[0-9]{1,2})?", a) and Decimal(a) > 0
              if a else status == "unresolved", n, "invalid amount or amount missing")
        start, mature = buyers[b]
        if not start < dt <= start + WINDOW:
            exclusions["outside_window"] += 1
        elif not mature:
            exclusions["pending_buyer"] += 1
        elif status in ("refunded","partial_refund") or source == "no":
            exclusions["not_eligible"] += 1
        elif source == "unknown" or status == "unresolved":
            unresolved.add(b)
            exclusions["uncertain"] += 1
        else:
            converted.add(b)
            count += 1
            amount += Decimal(a)
    y = sum(m for _, m in buyers.values())
    pending = len(buyers) - y
    state = ("no active enrollments" if not buyers else "pending or incomplete"
             if pending or unresolved else "reconciled")
    return dict(state=state, enrolled=len(buyers), mature=y, pending=pending,
                incomplete_mature=len(unresolved), confirmed_buyers=len(converted),
                confirmed_orders=count, confirmed_aed=format(amount, ".2f"),
                final_ratio=f"{len(converted)}/{y}" if state == "reconciled" else "not reportable",
                excluded_rows=dict(sorted(exclusions.items())))

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--as-of", required=True, help="UAE local YYYY-MM-DDTHH:MM")
    p.add_argument("--enrollments", default="enrollments.csv")
    p.add_argument("--orders", default="orders.csv")
    args = p.parse_args()
    try:
        with open(args.enrollments, encoding="utf-8-sig", newline="") as e, \
             open(args.orders, encoding="utf-8-sig", newline="") as o:
            result = tally(e, o, stamp(args.as_of))
    except (ValueError, csv.Error) as exc:
        p.exit(2, f"No report: {exc}\n")
    except OSError:
        p.exit(2, "No report: could not open the two local CSV files.\n")
    for k, v in result.items():
        print(f"{k}: {v}")

if __name__ == "__main__":
    main()
