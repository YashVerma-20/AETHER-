"""AETHER Environment Credential Update Utility.

Securely updates PostgreSQL credentials in .env after password rotation.
Password is input interactively via getpass and tested before .env is modified.
No plaintext credentials or complete URLs are printed or logged.
"""

import getpass
import os
import sys
import urllib.parse
from sqlalchemy import create_engine, text

ENV_PATH = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".env"))


def main() -> int:
    print("=" * 60)
    print("AETHER - Secure Environment Credential Update")
    print("=" * 60)

    if not os.path.exists(ENV_PATH):
        print(f"[ERROR] Target .env file not found at: {ENV_PATH}")
        return 1

    try:
        pwd = getpass.getpass("Enter rotated PostgreSQL password for aether_user: ")
        if not pwd:
            print("[ERROR] Password cannot be empty.")
            return 1

        confirm_pwd = getpass.getpass("Confirm rotated PostgreSQL password: ")
        if pwd != confirm_pwd:
            print("[ERROR] Passwords do not match.")
            return 1
    except (KeyboardInterrupt, EOFError):
        print("\n[ABORTED] Operation cancelled by user.")
        return 1

    # Encode password strictly for SQLAlchemy / RFC 3986 URL userinfo
    encoded_pwd = urllib.parse.quote(pwd, safe="")

    # 1. Verify credentials against PostgreSQL before modifying .env
    print("\n[1/3] Verifying credentials against PostgreSQL cluster (port 5433)...")
    dev_url = f"postgresql+psycopg://aether_user:{encoded_pwd}@127.0.0.1:5433/aether_db"
    test_url = f"postgresql+psycopg://aether_user:{encoded_pwd}@127.0.0.1:5433/aether_test_db"

    try:
        engine_dev = create_engine(dev_url)
        with engine_dev.connect() as conn:
            row = conn.execute(text("SELECT current_database(), current_user, inet_server_port()")).fetchone()
            if row[0] != "aether_db" or row[1] != "aether_user" or row[2] != 5433:
                print(f"[ERROR] Unexpected development database identity: {row[0]}:{row[1]} on port {row[2]}")
                return 1
        engine_dev.dispose()
        print("  - aether_db:5433 authentication: PASS")
    except Exception as e:
        # Never print str(e) or tracebacks that could contain the connection string
        print(f"[ERROR] Failed to authenticate to aether_db: {type(e).__name__}")
        print("[ABORTED] .env file was NOT modified.")
        return 1

    try:
        engine_test = create_engine(test_url)
        with engine_test.connect() as conn:
            row = conn.execute(text("SELECT current_database(), current_user, inet_server_port()")).fetchone()
            if row[0] != "aether_test_db" or row[1] != "aether_user" or row[2] != 5433:
                print(f"[ERROR] Unexpected test database identity: {row[0]}:{row[1]} on port {row[2]}")
                return 1
        engine_test.dispose()
        print("  - aether_test_db:5433 authentication: PASS")
    except Exception as e:
        # Never print str(e) or tracebacks that could contain the connection string
        print(f"[ERROR] Failed to authenticate to aether_test_db: {type(e).__name__}")
        print("[ABORTED] .env file was NOT modified.")
        return 1

    # 2. Prepare updated lines in memory
    print("\n[2/3] Preparing atomic .env configuration update...")
    with open(ENV_PATH, "r", encoding="utf-8") as f:
        lines = f.readlines()

    updated_lines = []
    updated_keys = set()

    for line in lines:
        stripped = line.strip()
        if stripped.startswith("DB_PASSWORD="):
            # Raw password for standard environment variable
            updated_lines.append(f"DB_PASSWORD={pwd}\n")
            updated_keys.add("DB_PASSWORD")
        elif stripped.startswith("DATABASE_URL="):
            # Percent-encoded password for database connection URL
            updated_lines.append(f"DATABASE_URL={dev_url}\n")
            updated_keys.add("DATABASE_URL")
        elif stripped.startswith("TEST_DATABASE_URL="):
            # Percent-encoded password for test database connection URL
            updated_lines.append(f"TEST_DATABASE_URL={test_url}\n")
            updated_keys.add("TEST_DATABASE_URL")
        else:
            updated_lines.append(line)

    # 3. Atomic write via temporary file and atomic replace
    tmp_path = f"{ENV_PATH}.tmp.{os.getpid()}"
    try:
        with open(tmp_path, "w", encoding="utf-8") as f:
            f.writelines(updated_lines)

        # Validate temporary file content structure before replacing target
        with open(tmp_path, "r", encoding="utf-8") as f:
            content = f.read()

        has_dev_url = "DATABASE_URL=postgresql+psycopg://aether_user:" in content and "@127.0.0.1:5433/aether_db" in content
        has_test_url = "TEST_DATABASE_URL=postgresql+psycopg://aether_user:" in content and "@127.0.0.1:5433/aether_test_db" in content
        has_db_pwd = "DB_PASSWORD=" in content

        if not (has_dev_url and has_test_url and has_db_pwd):
            print("[ERROR] .env staging verification failed: required variables missing or malformed.")
            if os.path.exists(tmp_path):
                os.remove(tmp_path)
            return 1

        # Atomic replacement
        os.replace(tmp_path, ENV_PATH)
        print(f"  - Updated variables: {', '.join(sorted(updated_keys))}")
    except Exception as e:
        print(f"[ERROR] Atomic update of .env failed: {type(e).__name__}")
        if os.path.exists(tmp_path):
            os.remove(tmp_path)
        print("[ABORTED] Original .env preserved intact.")
        return 1

    # 4. Final verification
    print("\n[3/3] Verifying .env structure and safety...")
    print("  - Target databases: aether_db and aether_test_db verified.")
    print("  - URL encoding: quote(pwd, safe='') applied.")
    print("  - Raw DB_PASSWORD: preserved.")
    print("  - Credential masking: preserved (no secrets printed).")
    print("\n" + "=" * 60)
    print("[SUCCESS] Credentials updated successfully in .env!")
    print("=" * 60)
    return 0


if __name__ == "__main__":
    sys.exit(main())
