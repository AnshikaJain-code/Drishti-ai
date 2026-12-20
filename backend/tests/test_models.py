from sqlalchemy.orm import configure_mappers

from app.database.base import Base
import app.models  # noqa: F401


EXPECTED_TABLES = {
    "users",
    "task_protocols",
    "tasks",
    "evidence",
    "observations",
    "validation_rules",
    "validation_findings",
    "validation_finding_observations",
    "reviews",
    "task_reports",
    "evidence_relationships",
}


def test_model_metadata_registers_all_tables() -> None:
    configure_mappers()

    assert EXPECTED_TABLES.issubset(set(Base.metadata.tables))
