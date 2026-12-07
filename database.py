
from sqlmodel import SQLModel, create_engine, Session

# SQLite database file
sqlite_file_name = "database.db"

# SQLite connection URL
sqlite_url = f"sqlite:///{sqlite_file_name}"

# SQLite connection arguments
connect_args = {"check_same_thread": False}

# Create database engine
engine = create_engine(
    sqlite_url,
    echo=True,
    connect_args=connect_args
)


# Create all database tables
def create_db_and_tables():
    SQLModel.metadata.create_all(engine)


# Provide one database session per request
def get_session():
    with Session(engine) as session:
        yield session
