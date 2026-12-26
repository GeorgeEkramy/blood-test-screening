"""End-to-end and security checks against a running stack.

    HEMOSCOPE_ADMIN_PASSWORD=... python deploy/smoke_test.py http://localhost:8080

The last check uses up the sign-in rate limit, so wait a minute before running it again.
"""

import http.client
import json
import os
import re
import secrets
import sys
import urllib.error
import urllib.parse
import urllib.request

BASE = sys.argv[1].rstrip("/") if len(sys.argv) > 1 else "http://localhost:8080"
PASSWORD = os.environ["HEMOSCOPE_ADMIN_PASSWORD"]
CSRF = {"X-Requested-With": "hemoscope"}


def request(method: str, path: str, body=None, headers: dict | None = None, raw: bytes | None = None):
    data = raw if raw is not None else None if body is None else json.dumps(body).encode()
    req = urllib.request.Request(  # noqa: S310 - the base URL is given by the operator
        BASE + path, data, {"Content-Type": "application/json", **(headers or {})}, method=method
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as response:  # noqa: S310
            return response.status, response.headers, response.read()
    except urllib.error.HTTPError as error:
        return error.code, error.headers, error.read()


def status_for_size(path: str, size: int, headers: dict) -> int:
    """Announce a body of this size: a server that refuses it answers without reading it.

    Some hosts take the whole body before they answer, so it is then really sent.
    """
    url = urllib.parse.urlsplit(BASE)
    kind = http.client.HTTPSConnection if url.scheme == "https" else http.client.HTTPConnection
    for body, patience in ((None, 20), (b"x" * size, 180)):
        connection = kind(url.netloc, timeout=patience)
        try:
            connection.putrequest("POST", path)
            for name, value in (headers | {"Content-Length": str(size)}).items():
                connection.putheader(name, value)
            connection.endheaders(body)
            return connection.getresponse().status
        except TimeoutError:
            if body:
                raise
        finally:
            connection.close()


def check(name: str, passed: bool) -> None:
    print(("ok    " if passed else "FAIL  ") + name)
    if not passed:
        sys.exit(1)


check("health check", request("GET", "/healthz")[0] == 200)

status, headers, page = request("GET", "/about")  # a client-side route
check("console is served, including deep links", status == 200 and b'id="root"' in page)


def first(pattern: str, path: str) -> str:
    """The first match in a page or script: the build gives its files new names every time."""
    found = re.search(pattern, request("GET", path)[2].decode()) if path else None
    return found[0] if found else ""


entry = first(r"/assets/index-[\w-]+\.js", "/")
front = first(r"Check-[\w-]+\.js", entry)
worker = first(r"pdf\.worker[\w.-]*\.mjs", front and f"/assets/{front}")
kind = request("GET", f"/assets/{worker}")[1].get("Content-Type", "") if worker else ""
check("the PDF reader's worker is served as a script", "javascript" in kind)
check("content security policy", "script-src 'self'" in headers.get("Content-Security-Policy", ""))
sniffing = headers["X-Content-Type-Options"]
check("no framing, no sniffing", headers["X-Frame-Options"] == "DENY" and sniffing == "nosniff")
check("server version is hidden", not any(c.isdigit() for c in headers.get("Server", "")))
check("metrics are not public", b"http_requests_total" not in request("GET", "/metrics")[2])
check("saved results need a session", request("GET", "/api/v1/reports")[0] == 401)
check("the list of tests is public", len(json.loads(request("GET", "/api/v1/reference")[2])) > 40)

values = {"hgb": {"value": 102, "unit": "g/L"}, "mcv": {"value": 68}, "rbc": {"value": 5.6}}
person = {"age": 30, "sex": "female", "values": values}
status, headers, body = request("POST", "/api/v1/assess", person)
found = json.loads(body)
check(
    "a blood count is read without an account",
    status == 200 and found["findings"][0]["code"] == "anaemia_small",
)
check("iron deficiency is screened for", any(s["target"] == "iron" for s in found["screens"]))
check("nothing personal may be cached", headers.get("Cache-Control") == "no-store")
typo = person | {"values": {"hgb": {"value": 900}}}
status, _, body = request("POST", "/api/v1/assess", typo)
check("an impossible number is refused in words", status == 422 and "does not look right" in body.decode())

credentials = {"username": "admin", "password": PASSWORD}
status, headers, body = request("POST", "/api/v1/auth/login", credentials)
check("sign in", status == 200)
cookie = headers.get("Set-Cookie", "").lower()
check(
    "refresh cookie is locked down", all(flag in cookie for flag in ("httponly", "secure", "samesite=strict"))
)
auth = {"Authorization": f"Bearer {json.loads(body)['access_token']}"}

report = person | {"person": "=1+1", "taken_on": "2026-01-15"}
status, _, body = request("POST", "/api/v1/reports", report, auth)
check("a blood test is saved", status == 201)
saved = json.loads(body)["id"]
status, _, body = request("GET", "/api/v1/reports/export.csv", headers=auth)
check("spreadsheet formulas are disarmed", status == 200 and b",'=1+1," in body)

bundle = {
    "resourceType": "Bundle",
    "entry": [
        {"resource": {"resourceType": "Patient", "gender": "female", "birthDate": "1996-01-01"}},
        {
            "resource": {
                "resourceType": "Observation",
                "code": {"coding": [{"system": "http://loinc.org", "code": "718-7"}]},
                "valueQuantity": {"value": 10.2, "unit": "g/dL", "code": "g/dL"},
            }
        },
    ],
}
status, _, body = request("POST", "/api/v1/fhir/assess", bundle, auth)
check("a FHIR bundle is read", status == 200 and json.loads(body)["resourceType"] == "Bundle")

for _ in range(10):  # spread requests over the replicas
    status = request("GET", f"/api/v1/reports/{saved}", headers=auth)[0]
    check("every replica reads the saved test", status == 200)
check("and it can be deleted", request("DELETE", f"/api/v1/reports/{saved}", headers=auth)[0] == 204)

if json.loads(request("GET", "/api/v1/auth/options")[2])["signup"]:
    account = {"username": f"smoke-{secrets.token_hex(4)}", "password": secrets.token_urlsafe(18)}
    status, _, body = request("POST", "/api/v1/auth/register", account, CSRF)
    check("anyone can sign up", status == 201 and json.loads(body)["recovery_code"])
    mine = {"Authorization": f"Bearer {json.loads(body)['access_token']}"}
    theirs = json.loads(request("GET", "/api/v1/reports", headers=mine)[2])
    check("a new account sees nobody else's records", theirs["total"] == 0)
    gone = request("POST", "/api/v1/auth/delete", {"password": account["password"]}, mine)[0]
    check("and can be deleted", gone == 204)

heart = {
    "country": "EG",
    "age": 60,
    "sex": "male",
    "pressure": 150,
    "cholesterol": {"value": 5.5, "unit": "mmol/L"},
}
status, _, body = request("POST", "/api/v1/heart", heart)
check("heart risk is worked out", status == 200 and 0 < json.loads(body)["risk"] < 1)

check("oversized body is refused", status_for_size("/api/v1/assess", 2_000_000, {}) == 413)

# A new forged address on every attempt must not reset the limit, on any replica.
attempts = [
    request(
        "POST",
        "/api/v1/auth/login",
        {"username": "admin", "password": "wrong-password"},
        {"X-Forwarded-For": f"203.0.113.{n}"},
    )[0]
    for n in range(12)
]
check("password guessing is rate limited", 429 in attempts)
print("all checks passed")
