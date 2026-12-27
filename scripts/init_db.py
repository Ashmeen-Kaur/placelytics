"""Create all tables directly from the models (quick alternative to `alembic upgrade head`)."""
from app.core.database import Base, engine
import app.models  # noqa: F401  (register models)


def main():
    Base.metadata.create_all(bind=engine)
    print("Tables created on", engine.url.render_as_string(hide_password=True))


if __name__ == "__main__":
    main()
