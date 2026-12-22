"""手动 / cron 触发一次到期提醒扫描：

    cd backend && python scripts/run_reminders.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.db import Base  # noqa: E402
from app.db.session import SessionLocal, engine  # noqa: E402
from app.services.compliance.reminders import run_reminders  # noqa: E402

if __name__ == "__main__":
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        print(run_reminders(db))
    finally:
        db.close()
