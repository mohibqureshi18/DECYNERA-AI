"""Create all tables. Week 1 convenience; switch to Alembic migrations in Week 2."""

from app.database.base import Base
from app.database.session import engine
import app.models  # noqa: F401  (registers models on Base.metadata)


def init_db() -> None:
    Base.metadata.create_all(bind=engine)


if __name__ == "__main__":
    init_db()
    print("Tables created.")
