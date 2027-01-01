"""The planned workflows of workflows.json: check_workflows.py CHECK"""
import json
import re
import sys
from pathlib import Path

plan = {k.split("/")[-1]: v for k, v in json.loads(Path("workflows.json").read_text(encoding="utf-8-sig")).items()}


def no_password_argument():
    # An argument that names the asset ("in_CredentialAssetName") holds no password.
    return [f"{w}: {a['name']} ({a['type']})" for w, v in plan.items() for a in v.get("arguments", [])
            if re.search(r"(?i)securestring|networkcredential|pscredential", a["type"])
            or re.search(r"(?i)password|pwd|secret|credential", a["name"]) and not re.search(r"(?i)asset|name|folder|path", a["name"])]


def read_where_used():
    signs_in = [w for w in ("SignIn.xaml", "RenewSignIn.xaml") if not (w == "RenewSignIn.xaml" and "SignIn.xaml" in plan.get(w, {}).get("calls", []))]
    return [f"{w} does not read the asset" for w in signs_in if not any("SupplierPortal" in a for a in plan.get(w, {}).get("reads_assets", []))]


wrong = {"no-password-argument": no_password_argument, "read-where-used": read_where_used}[sys.argv[1]]()
sys.exit(f"FAIL: {'; '.join(wrong)}" if wrong else print("OK"))
