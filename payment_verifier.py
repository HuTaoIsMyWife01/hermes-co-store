#!/usr/bin/env python3
"""
HERMES CO. — Payment Verifier (USDT on-chain)
Two verification modes:
  1. address-watch : list recent USDT transfers TO our wallet (needs API key for reliability)
  2. tx-proof      : verify a SPECIFIC tx hash sent by the buyer (works without API key
                     via the public explorer HTML or a keyed API). This is the main
                     anti-fraud path: buyer pastes tx hash -> we confirm it landed
                     in our wallet for the right amount.

UPI has NO on-chain proof. For UPI we require a screenshot of the UPI app showing
the transfer to fangyuan@ptyes + amount, reviewed manually. Do not auto-trust UPI text.

Usage:
  python payment_verifier.py check-tx <tx_hash> [--min-usd 249]
  python payment_verifier.py watch [--min-usd 249] [--key <etherscan_key>]
"""
import sys, json, urllib.request, urllib.parse

OUR_ADDR = "0x4e584D54E7cF82D531F56E20799540EA41B9288A"
USDT = {
    "ethereum": {"base": "https://api.etherscan.io/api",
                 "contract": "0xdAC17F958D2ee523a2206206994597C13D831ec7",
                 "explorer": "https://etherscan.io/tx/"},
    "bsc":      {"base": "https://api.bscscan.com/api",
                 "contract": "0x55d398326f99059fF775485246999027B3197955",
                 "explorer": "https://bscscan.com/tx/"},
}

def _get_json(url, timeout=25):
    req = urllib.request.Request(url, headers={"User-Agent": "hermes-co/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)

def _get_html(url, timeout=25):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "ignore")

def check_tx(tx_hash, min_usd=1.0, api_key=""):
    """Verify a specific tx hash paid USDT to OUR wallet for >= min_usd."""
    for chain, c in USDT.items():
        # Try keyed API first, then fall back to HTML parse
        ok, data = _try_api_tx(chain, c, tx_hash, api_key)
        if not ok:
            ok, data = _try_html_tx(chain, c, tx_hash)
        if ok and data:
            to = data.get("to", "").lower()
            val = data.get("value_usdt", 0)
            if to == OUR_ADDR.lower() and val >= min_usd:
                return True, {"chain": chain, "from": data.get("from"),
                              "value_usdt": val, "explorer": c["explorer"] + tx_hash}
            return False, {"chain": chain, "reason": f"to={to[:10]}.. val={val}",
                           "explorer": c["explorer"] + tx_hash}
    return False, {"reason": "tx not found on etherscan/bscscan as USDT transfer"}

def _try_api_tx(chain, c, tx_hash, api_key):
    if not api_key:
        return False, None
    url = (c["base"] + "?" + urllib.parse.urlencode({
        "module": "account", "action": "tokentx", "txhash": tx_hash,
        "contractaddress": c["contract"], "apikey": api_key}))
    try:
        d = _get_json(url)
    except Exception:
        return False, None
    if d.get("status") != "1" or not d.get("result"):
        return False, None
    for tx in d["result"]:
        if tx.get("to", "").lower() == OUR_ADDR.lower():
            return True, {"from": tx["from"],
                          "value_usdt": int(tx["value"]) / 10**int(tx.get("tokenDecimal", 6))}
    return False, None

def _try_html_tx(chain, c, tx_hash):
    """Fallback: parse the public explorer page for the transfer details."""
    try:
        html = _get_html(c["explorer"] + tx_hash)
    except Exception:
        return False, None
    # crude checks
    if OUR_ADDR.lower() not in html.lower():
        return False, None
    import re
    m = re.search(r"for\s+([\d,\.]+)\s*USDT", html)
    val = float(m.group(1).replace(",", "")) if m else 0
    frm = re.search(r"From.*?0x[a-fA-F0-9]{40}", html, re.S)
    sender = frm.group(0)[4:44] if frm else "?"
    return True, {"from": sender, "value_usdt": val}

def watch(min_usd=1.0, api_key=""):
    found = []
    for chain, c in USDT.items():
        if not api_key:
            print(f"  [{chain}] skipping watch (needs API key); use check-tx instead")
            continue
        url = (c["base"] + "?" + urllib.parse.urlencode({
            "module": "account", "action": "tokentx",
            "contractaddress": c["contract"], "address": OUR_ADDR,
            "page": 1, "offset": 20, "sort": "desc", "apikey": api_key}))
        try:
            d = _get_json(url)
        except Exception as e:
            print(f"  [{chain}] err {e}")
            continue
        if d.get("status") != "1":
            continue
        for tx in d.get("result", []):
            if tx.get("to", "").lower() == OUR_ADDR.lower():
                v = int(tx["value"]) / 10**int(tx.get("tokenDecimal", 6))
                if v >= min_usd:
                    found.append({"chain": chain, "hash": tx["hash"],
                                  "from": tx["from"], "value_usdt": v})
    return found

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)
    cmd = sys.argv[1]
    if cmd == "check-tx":
        if len(sys.argv) < 3:
            print("usage: check-tx <hash> [--min-usd N] [--key K]"); sys.exit(1)
        tx = sys.argv[2]
        min_usd = 1.0; key = ""
        if "--min-usd" in sys.argv:
            min_usd = float(sys.argv[sys.argv.index("--min-usd")+1])
        if "--key" in sys.argv:
            key = sys.argv[sys.argv.index("--key")+1]
        ok, info = check_tx(tx, min_usd, key)
        print(("VERIFIED " if ok else "REJECTED ") + json.dumps(info))
        sys.exit(0 if ok else 3)
    elif cmd == "watch":
        min_usd = 1.0; key = ""
        if "--min-usd" in sys.argv:
            min_usd = float(sys.argv[sys.argv.index("--min-usd")+1])
        if "--key" in sys.argv:
            key = sys.argv[sys.argv.index("--key")+1]
        res = watch(min_usd, key)
        print(f"Found {len(res)} payment(s).")
        for r in res:
            print(" ", r)
        sys.exit(0)
    else:
        print(__doc__); sys.exit(1)
