from app.db.session import SessionLocal
from app.seed.seeder import seed_database


def main() -> None:
    db = SessionLocal()
    try:
        summary = seed_database(db)
        print("Idea2Proof seed completed:", summary)
    finally:
        db.close()


if __name__ == "__main__":
    main()
