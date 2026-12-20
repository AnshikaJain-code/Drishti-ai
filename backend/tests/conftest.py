import os

# Health tests do not connect to PostgreSQL; provide a syntactically valid test URL.
os.environ["DATABASE_URL"] = (
    "postgresql+psycopg://test:test@localhost:5432/drishti_test"
)
