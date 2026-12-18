"""Synthetic-only regression checks. No files or network; no field observations."""
import contextlib
import io
import sys
import unittest
from unittest.mock import patch

import tally as t

B = ["B-" + format(i,"012X") for i in (1,2,3)]
O = ["O-" + format(i,"012X") for i in range(1,10)]
CUTOFF = "2030-03-01T12:00"
VISIT = "2030-01-01T12:00"
EDGE = "2030-01-31T12:00"

def e(i, kept="no", coverage="complete", visit=VISIT, consent="yes"):
    return ",".join((B[i],visit,consent,kept,coverage))

def o(j, i=0, date=EDGE, source="yes", status="settled", amount="10.25"):
    return ",".join((O[j],B[i],date,source,status,amount))

def sheet(header, lines):
    return io.StringIO("\n".join([header,*lines])+"\n")

def run(enroll=(), orders=(), cutoff=CUTOFF):
    return t.tally(sheet(t.ENROLL,enroll),sheet(t.ORDERS,orders),t.stamp(cutoff))

class TestPilot(unittest.TestCase):
    def test_status(self):
        self.assertEqual(run()["state"],"no active enrollments")
        self.assertEqual(run([e(0)])["final_ratio"],"0/1")
        self.assertEqual(run([e(0,coverage="open",visit="2030-02-28T00:00")])["final_ratio"],"not reportable")
        self.assertEqual(run([e(0,coverage="unknown")])["incomplete_mature"],1)
    def test_mature_reconciliation(self):
        r=run([e(0),e(1,"yes"),e(2,"unknown")],
              [o(0, date=VISIT),o(1),o(2,amount="0.10"),o(3,1,status="refunded"),
               o(4,1,status="partial_refund"),o(5,2,source="no"),
               o(6,date="2030-01-31T12:01"),o(7,date="2030-01-01T12:01",amount="0.20")])
        self.assertEqual((r["final_ratio"],r["confirmed_buyers"],r["confirmed_orders"],r["confirmed_aed"]),
                         ("1/3",1,3,"10.55"))
    def test_uncertainty_suppresses_final(self):
        for row in (o(0,source="unknown"),o(0,status="unresolved",amount="")):
            r=run([e(0)], [row])
            self.assertEqual((r["incomplete_mature"],r["final_ratio"]),(1,"not reportable"))
        r=run([e(0),e(1,coverage="open",visit="2030-02-28T11:00")],[o(0)])
        self.assertEqual((r["pending"],r["confirmed_buyers"],r["final_ratio"]),(1,1,"not reportable"))
    def test_reject_bad_rows(self):
        for enroll, orders in (([e(0),e(0)],[]),([e(0)],[o(0),o(0)]),
            ([e(0,consent="no")],[]),([e(0)],[o(0,1)]),([e(0)],[o(0,amount="0")]),
            ([e(0)],[o(0,amount="10.001")]),([e(0)],[o(0,date="2030-03-02T00:00")]),
            ([e(0,visit="2030-02-28T11:00")],[]),([e(0,visit="2030-02-31T09:00")],[])):
            with self.subTest(enroll=enroll,orders=orders), self.assertRaises(ValueError):
                run(enroll,orders)
    def test_cli(self):
        files={"enrollments.csv":sheet(t.ENROLL,[e(0)]), "orders.csv":sheet(t.ORDERS,[o(0)])}
        output=io.StringIO()
        with patch.object(sys,"argv",["tally.py","--as-of",CUTOFF]), \
             patch("builtins.open",side_effect=lambda name,**kw: files[name]), \
             contextlib.redirect_stdout(output):
            t.main()
        result=output.getvalue()
        self.assertIn("final_ratio: 1/1",result)
        self.assertIn("confirmed_aed: 10.25",result)
        self.assertNotIn(B[0],result)
        self.assertNotIn(O[0],result)

if __name__ == "__main__":
    unittest.main()
