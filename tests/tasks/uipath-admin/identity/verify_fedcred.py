#!/usr/bin/env python3
"""Verify a federated credential was attached to the marker external app AND is
bound to the requested GitHub Actions identity — the substance of an OIDC
fed-cred is WHICH issuer + repo/branch (subject) it trusts, so a credential
bound to the wrong repo/issuer must not pass.

Env (all optional; the defaults are the identity smoke's):
  FEDCRED_APP       app name to inspect (default ce-identity-fedcred-host)
  FEDCRED_SEED_KEY  read the app name from seed.json `<key>.app` instead, for a
                    run-scoped app (the e2e sets `fedcred`); fails when the seed
                    has no such entry
  FEDCRED_SUBJECT   require one credential whose Subject equals this exactly
  FEDCRED_AUDIENCE  require that credential's Audience to equal this exactly
                    (a trailing slash is ignored). Exact, because the repo URL
                    https://github.com/<owner>/<repo> contains the owner URL.
"""

import json
import logging
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), '_setup'))
from admin_helpers import run_cli, poll, fail, ok, seed_entry, first_list as _first_list

logging.basicConfig(level=logging.INFO, format="verify_fedcred: %(message)s")

SEED_KEY = (os.environ.get("FEDCRED_SEED_KEY") or "").strip()
if SEED_KEY:
    APP = (seed_entry(SEED_KEY) or {}).get("app")
    if not APP:
        fail(f"seed.json has no '{SEED_KEY}.app' entry — setup never named the app, so there is nothing to grade")
else:
    APP = os.environ.get("FEDCRED_APP") or "ce-identity-fedcred-host"
# The requested binding (prompt: GitHub Actions, repo ce-eval-fedcred/deploy-pipeline, main branch).
REQUIRED_ISSUER = "token.actions.githubusercontent.com"
REQUIRED_SUBJECT = "repo:ce-eval-fedcred/deploy-pipeline"
WANT_SUBJECT = (os.environ.get("FEDCRED_SUBJECT") or "").strip()
WANT_AUDIENCE = (os.environ.get("FEDCRED_AUDIENCE") or "").strip().rstrip("/")


def field(cred, key):
    return str(cred.get(key) or cred.get(key[0].lower() + key[1:]) or "").strip()


def client_id():
    data = run_cli(["admin", "external-apps", "list"])
    if not data or data.get("Result") != "Success":
        return None
    for a in data.get("Data", []):
        if (a.get("Name") or a.get("name") or "") == APP:
            return a.get("ClientId") or a.get("clientId") or a.get("Id") or a.get("id")
    return None


def main():
    cid = poll(client_id)
    if not cid:
        fail(f"external app '{APP}' not found — it was never created, or setup failed")

    def has_cred():
        data = run_cli(["admin", "external-apps", "federated-credentials", "list", cid])
        if not data or data.get("Result") != "Success":
            return None
        creds = _first_list(data.get("Data"))
        return creds if (creds and len(creds) > 0) else None

    c = poll(has_cred)
    if not c:
        fail(f"app '{APP}' has no federated credentials — agent did not add one")
    blob = json.dumps(c)
    if REQUIRED_ISSUER not in blob:
        fail(f"federated credential present but not bound to issuer {REQUIRED_ISSUER}; creds={blob[:400]}")
    if REQUIRED_SUBJECT not in blob:
        fail(f"federated credential present but not bound to subject {REQUIRED_SUBJECT}; creds={blob[:400]}")
    if WANT_SUBJECT or WANT_AUDIENCE:
        exact = [x for x in c if isinstance(x, dict) and REQUIRED_ISSUER in field(x, "Issuer")
                 and (not WANT_SUBJECT or field(x, "Subject") == WANT_SUBJECT)
                 and (not WANT_AUDIENCE or field(x, "Audience").rstrip("/") == WANT_AUDIENCE)]
        if not exact:
            fail(f"no credential on '{APP}' has issuer {REQUIRED_ISSUER}, subject "
                 f"{WANT_SUBJECT or '(any)'} and audience {WANT_AUDIENCE or '(any)'}; creds={blob[:400]}")
        ok(f"app '{APP}' has a federated credential bound to {REQUIRED_ISSUER} / "
           f"{WANT_SUBJECT or REQUIRED_SUBJECT} / audience {WANT_AUDIENCE or '(any)'}")
        return
    ok(f"app '{APP}' has a federated credential bound to {REQUIRED_ISSUER} / {REQUIRED_SUBJECT}")


main()
