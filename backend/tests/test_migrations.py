import os
import sqlite3
import subprocess
import sys


def test_weight_order_preserves_existing_values(tmp_path):
    database = tmp_path / "legacy.sqlite"
    env = {**os.environ, "DATABASE_URL": f"sqlite:///{database}"}

    def upgrade(revision):
        subprocess.run(
            [sys.executable, "-m", "alembic", "upgrade", revision],
            env=env,
            check=True,
        )

    upgrade("001")
    with sqlite3.connect(database) as db:
        db.executemany(
            "INSERT INTO weights (id, date, kg) VALUES (?, ?, ?)",
            [
                ("a-legacy", "2026-10-15", 73),
                ("initial-profile", "2026-10-15", 74),
                ("b-legacy", "2026-10-15", 72),
            ],
        )
    upgrade("head")
    with sqlite3.connect(database) as db:
        rows = db.execute(
            "SELECT id, date, kg, created_order FROM weights ORDER BY date, created_order"
        ).fetchall()
    assert rows == [
        ("initial-profile", "2026-10-15", 74, 1),
        ("a-legacy", "2026-10-15", 73, 2),
        ("b-legacy", "2026-10-15", 72, 3),
    ]
