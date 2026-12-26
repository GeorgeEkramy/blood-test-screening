# Threat model

## What is protected

| Asset | Harm if lost |
|---|---|
| Saved blood tests | Somebody's health is disclosed |
| Accounts, sessions and API keys | An attacker reads or changes another person's results |
| Rules and model files | A reading is manipulated, or loading a file runs code |
| Availability | Tests cannot be read |

A blood test read without saving is not stored or logged: request bodies never reach the logs.

## Trust boundaries

```mermaid
flowchart LR
    internet([Internet]) ==>|untrusted| proxy[proxy]
    subgraph private[private network]
        proxy --> api[API]
        api --> data[(database, cache)]
    end
    registry([build pipeline]) ==>|images and models| api
```

The database and cache are on an internal network. The API publishes no port; only the proxy does.

## Threats and defences

| Threat | Defence | Test |
|---|---|---|
| SQL injection | SQLAlchemy bound parameters only; typed, bounded input | `test_sql_injection_in_login` |
| Cross-site scripting | React renders text only; strict Content-Security-Policy | `test_security_headers`, `test_pages_and_deep_links_come_with_the_page_policy` |
| Cross-site request forgery | Bearer tokens; the refresh cookie is `SameSite=Strict` and needs a custom header | `test_refresh_needs_the_csrf_header`, `test_refresh_cookie_flags` |
| Spreadsheet formula injection | Risky cells are prefixed on export | `test_a_spreadsheet_cannot_be_made_to_run_a_persons_name` |
| Forged or altered tokens | Fixed algorithm, issuer, audience and expiry checked | `test_forged_tokens_are_rejected` |
| Stolen refresh token | Single use, stored hashed; reuse ends every session | `test_reusing_a_refresh_token_ends_every_session` |
| Password guessing | Argon2id; limits per address; identical errors | `test_login_is_rate_limited`, `test_unknown_user_and_wrong_password_look_the_same` |
| Stolen password | Optional authenticator code (TOTP), each used once; secret encrypted at rest | `test_sign_in_asks_for_a_code_and_takes_each_once`, `test_the_secret_is_encrypted_at_rest_and_the_demo_cannot_use_it` |
| Leaked API key | Can only read blood tests; stored as a keyed hash; deletable at once | `test_a_key_is_shown_once_and_cannot_manage_the_account` |
| Reading another account's results, administrators included | Every query is filtered by owner on the server | `test_each_account_sees_only_its_own_blood_tests_administrators_included` |
| A stolen database | Values are encrypted at rest; dates and names are not | `test_health_values_are_not_readable_in_the_database` |
| Privilege escalation | Role checked on the server; unknown fields refused | `test_analyst_cannot_use_admin_routes`, `test_mass_assignment_is_rejected` |
| Floods and huge requests | Proxy and per-user limits; 1 MB body cap, checked again after unpacking | `test_oversized_bodies_are_refused`, `test_a_small_body_that_unpacks_to_a_huge_one_is_refused`, `test_sign_ups_are_rate_limited` |
| A pasted report crafted to stall the reader | It is read in the browser, line by line, never sent; a stall harms only its own tab | code review |
| Tampered model file | LightGBM text files only, SHA-256 verified, no upload route | `test_a_changed_model_file_is_refused` |
| Path traversal | Static files are served only from inside the web folder | `test_nothing_outside_the_web_folder_or_internal_is_served` |
| Information leaks | Errors never repeat the input or show a stack trace; `/metrics` private; docs off in production | `test_validation_problems_are_sentences_that_never_repeat_the_input`, end-to-end checks |
| Server-side request forgery | The server fetches no user-supplied address | code review |
| Vulnerable or malicious dependencies | Audits, CodeQL, Bandit, Trivy, ZAP; actions and images pinned by hash; secret scanning | CI |
| Container escape and lateral movement | Non-root, read-only filesystem, no capabilities, no new privileges | CI container checks |
| Repudiation | Audit log of sign-ins and account changes | `test_security_events_are_audited` |

## Accepted risks and gaps

| Risk | Why accepted | Before real use |
|---|---|---|
| One LightGBM advisory with no fixed release (CVE-2026-92786) | It needs a crafted model file, and only checksummed own files are loaded | Upgrade when a fix ships |
| The checksum sits beside the model file | Detects corruption and partial tampering, not an attacker who can rewrite both | Sign the files and verify the signature |
| No single sign-on | Out of scope for a reference project | Use the company identity provider |
| An access token stays valid until it expires (15 minutes) | No session lookup on each request | Add a revocation list |
| Names and dates of saved tests are stored as typed | They are needed to list and sort | Encrypt them and sort in memory, or use database encryption |
| Not certified as a medical device, and no data protection assessment | A reference project | Both, before any patient use |
| No independent penetration test | Automated scanning only | Commission one |
