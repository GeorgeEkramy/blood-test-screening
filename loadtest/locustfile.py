"""Capacity test: every simulated client sends its next request as soon as the last one returns.

    HEMOSCOPE_ADMIN_PASSWORD=... locust -f loadtest/locustfile.py --headless \\
        --users 30 --spawn-rate 10 --run-time 60s --host http://localhost:8080

Raise the rate limits for the run (see .github/workflows/load-test.yml), or you measure the limiter.
"""

# ruff: noqa: S311 - made-up results for load, nothing secret
import os
import random

import requests
from locust import HttpUser, constant, events, task

SESSION: dict = {}


def blood_test(chemistry: bool) -> dict:
    values = {
        "hgb": random.uniform(8, 17),
        "mcv": random.uniform(65, 105),
        "rbc": random.uniform(3.5, 6),
        "wbc": random.uniform(3, 12),
        "platelets": random.uniform(120, 480),
    }
    if chemistry:
        values |= {
            "glucose": random.uniform(70, 180),
            "creatinine": random.uniform(0.5, 1.4),
            "alt": random.uniform(8, 90),
            "ast": random.uniform(10, 80),
            "albumin": random.uniform(3.4, 5),
            "cholesterol": random.uniform(130, 280),
        }
    return {
        "age": random.randint(18, 80),
        "sex": random.choice(["male", "female"]),
        "values": {key: {"value": round(value, 1)} for key, value in values.items()},
    }


@events.test_start.add_listener
def sign_in(environment, **_):
    # One shared token: this measures the reading of tests, not the sign-in limit.
    credentials = {"username": "admin", "password": os.environ["HEMOSCOPE_ADMIN_PASSWORD"]}
    response = requests.post(f"{environment.host}/api/v1/auth/login", json=credentials, timeout=15)
    response.raise_for_status()
    SESSION["headers"] = {"Authorization": f"Bearer {response.json()['access_token']}"}


class Client(HttpUser):
    wait_time = constant(0)

    @task(10)
    def count_only(self):
        self.client.post("/api/v1/assess", json=blood_test(False))

    @task(6)
    def with_chemistry(self):
        self.client.post("/api/v1/assess", json=blood_test(True))

    @task(2)
    def save(self):
        body = blood_test(True) | {"person": "load", "taken_on": "2026-01-15"}
        self.client.post("/api/v1/reports", json=body, headers=SESSION["headers"])

    @task(2)
    def history(self):
        self.client.get("/api/v1/reports?limit=25", headers=SESSION["headers"], name="/api/v1/reports")

    @task(1)
    def reference(self):
        self.client.get("/api/v1/reference")
