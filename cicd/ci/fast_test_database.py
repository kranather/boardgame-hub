"""Make the throwaway PostgreSQL of the pipeline fast (F9-04).

The test-suite commits thousands of times (one transaction per API request,
a TRUNCATE before every test). With the default settings every commit waits
for the disk (fsync), which on the CI machine makes the tests ten times
slower than on a PC. The service lives only for one run, so durability is
worth nothing: switch it off. All three settings apply on reload.

    python cicd/ci/fast_test_database.py      # uses TEST_DATABASE_URL

Refuses a database whose name does not end in "_test", like tests/conftest.py:
never point it at a real server.
"""
import asyncio
import os
import sys
from urllib.parse import urlsplit

import asyncpg

SETTINGS = {"fsync": "off", "synchronous_commit": "off", "full_page_writes": "off"}


async def tune(url: str) -> None:
    conn = await asyncpg.connect(url)
    try:
        for name, value in SETTINGS.items():
            # ALTER SYSTEM takes no bind parameters; names and values are constants
            await conn.execute(f"ALTER SYSTEM SET {name} = '{value}'")
        await conn.execute("SELECT pg_reload_conf()")
        for _ in range(20):
            current = {name: await conn.fetchval(f"SHOW {name}") for name in SETTINGS}
            if current == SETTINGS:
                break
            await asyncio.sleep(0.25)
        print("test database:", ", ".join(f"{k}={v}" for k, v in current.items()))
    finally:
        await conn.close()


def main() -> None:
    url = os.environ.get("TEST_DATABASE_URL", "")
    database = urlsplit(url).path.lstrip("/")
    if not database.endswith("_test"):
        sys.exit("TEST_DATABASE_URL must point to a database whose name ends in _test")
    asyncio.run(tune(url))


if __name__ == "__main__":
    main()
