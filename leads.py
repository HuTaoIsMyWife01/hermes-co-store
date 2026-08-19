#!/usr/bin/env python3
"""
HERMES CO. — Lead capture logger (local, no external service)
Appends inbound lead inquiries to a CSV. Used when someone requests the free
Local AI Starter Kit or the setup service.

Usage:
  python leads.py add --email someone@example.com --source reddit --intent kit
  python leads.py list
  python leads.py export   (prints CSV)

Fields: timestamp, email, source, intent(kit|service|unknown), note, status(new)
"""
import sys, csv, os, datetime

LEADS_CSV = os.path.join(os.path.dirname(__file__), "leads.csv")
FIELDS = ["timestamp", "email", "source", "intent", "note", "status"]

def _ensure():
    if not os.path.exists(LEADS_CSV):
        with open(LEADS_CSV, "w", newline="") as f:
            csv.DictWriter(f, fieldnames=FIELDS).writeheader()

def add(email, source="", intent="unknown", note=""):
    _ensure()
    row = {"timestamp": datetime.datetime.now().isoformat(timespec="seconds"),
           "email": email, "source": source, "intent": intent,
           "note": note, "status": "new"}
    with open(LEADS_CSV, "a", newline="") as f:
        csv.DictWriter(f, fieldnames=FIELDS).writerow(row)
    print(f"logged lead: {email} ({source}/{intent})")

def list_all():
    _ensure()
    with open(LEADS_CSV) as f:
        for r in csv.DictReader(f):
            print(f"  {r['timestamp']}  {r['email']:<28} {r['source']:<10} {r['intent']:<8} {r['status']}")

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(__doc__); sys.exit(1)
    cmd = sys.argv[1]
    if cmd == "add":
        import argparse
        ap = argparse.ArgumentParser(); ap.add_argument("--email", required=True)
        ap.add_argument("--source", default=""); ap.add_argument("--intent", default="unknown")
        ap.add_argument("--note", default="")
        a = ap.parse_args(sys.argv[2:])
        add(a.email, a.source, a.intent, a.note)
    elif cmd == "list":
        list_all()
    elif cmd == "export":
        _ensure(); print(open(LEADS_CSV).read())
    else:
        print(__doc__)
