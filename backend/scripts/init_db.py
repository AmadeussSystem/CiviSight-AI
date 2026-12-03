"""
One-off DB bootstrap: creates all tables and seeds demo users for each role
(operator / reviewer / admin) so the frontend login screen has something to
use immediately after cloning the repo.

Run:  python scripts/init_db.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.database import init_db, SessionLocal
from app.models import User
from app.auth import hash_password

DEMO_USERS = [
    {"name": "Operator Demo", "email": "operator@civisight.ai", "password": "operator123", "role": "operator"},
    {"name": "Reviewer Demo", "email": "reviewer@civisight.ai", "password": "reviewer123", "role": "reviewer"},
    {"name": "Admin Demo", "email": "admin@civisight.ai", "password": "admin123", "role": "admin"},
]


def main():
    init_db()
    db = SessionLocal()
    try:
        for u in DEMO_USERS:
            if db.query(User).filter(User.email == u["email"]).first():
                continue
            db.add(User(name=u["name"], email=u["email"], role=u["role"],
                         password_hash=hash_password(u["password"])))
        db.commit()
        print("Database initialized. Demo accounts:")
        for u in DEMO_USERS:
            print(f"  {u['role']:<9} -> {u['email']} / {u['password']}")
    finally:
        db.close()


if __name__ == "__main__":
    main()
