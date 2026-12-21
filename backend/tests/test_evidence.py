from collections.abc import Generator
from dataclasses import asdict
from datetime import datetime, timezone
from io import BytesIO
import hashlib
import logging
from pathlib import Path
import re
from unittest.mock import MagicMock
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.api.v1.endpoints.evidence import get_evidence_storage
from app.database.session import get_db
from app.main import app
from app.models.enums import EvidenceType, TaskStatus, UserRole
from app.models.evidence import Evidence
from app.models.task import Task
from app.models.user import User
from app.storage.local import (
    MAX_UPLOAD_SIZE,
    EmptyEvidenceFileError,
    EvidenceStorageError,
    EvidenceTooLargeError,
    InvalidEvidenceFileError,
    InvalidStorageReferenceError,
    LocalEvidenceStorage,
    StoredEvidenceFile,
    UnsupportedEvidenceFormatError,
)

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"

VALID_FILES = [
    (EvidenceType.IMAGE, "photo.jpg", "image/jpeg", b"\xff\xd8\xff\xe0JPEG"),
    (EvidenceType.IMAGE, "photo.jpeg", "image/jpeg", b"\xff\xd8\xff\xe0JPEG"),
    (EvidenceType.IMAGE, "photo.png", "image/png", PNG_SIGNATURE + b"image"),
    (EvidenceType.AUDIO, "recording.mp3", "audio/mpeg", b"ID3\x04\x00\x00audio"),
    (EvidenceType.AUDIO, "recording.ogg", "audio/ogg", b"OggS\x00\x02audio"),
    (
        EvidenceType.AUDIO,
        "recording.wav",
        "audio/wav",
        b"RIFF\x04\x00\x00\x00WAVEdata",
    ),
    (
        EvidenceType.VIDEO,
        "clip.mp4",
        "video/mp4",
        b"\x00\x00\x00\x18ftypisom\x00\x00\x02\x00isomiso2",
    ),
    (EvidenceType.DOCUMENT, "report.pdf", "application/pdf", b"%PDF-1.7\nbody"),
]


def new_query() -> MagicMock:
    query = MagicMock()
    query.filter.return_value = query
    query.join.return_value = query
    query.order_by.return_value = query
    query.offset.return_value = query
    query.limit.return_value = query
    query.first.return_value = None
    query.all.return_value = []
    return query


@pytest.fixture
def queries() -> dict[type[object], MagicMock]:
    return {Task: new_query(), Evidence: new_query(), User: new_query()}


@pytest.fixture
def db_session(queries: dict[type[object], MagicMock]) -> MagicMock:
    session = MagicMock(spec=Session)
    session.query.side_effect = lambda model: queries[model]

    def refresh_evidence(evidence: Evidence) -> None:
        evidence.id = evidence.id or uuid4()
        evidence.created_at = evidence.created_at or datetime.now(timezone.utc)

    session.refresh.side_effect = refresh_evidence
    return session


@pytest.fixture
def storage(tmp_path: Path) -> LocalEvidenceStorage:
    return LocalEvidenceStorage(tmp_path)


@pytest.fixture
def client(
    db_session: MagicMock,
    storage: LocalEvidenceStorage,
    admin_user: User,
) -> Generator[TestClient, None, None]:
    previous_db_override = app.dependency_overrides.get(get_db)
    previous_storage_override = app.dependency_overrides.get(get_evidence_storage)
    previous_auth_override = app.dependency_overrides.get(get_current_user)

    def override_get_db() -> Generator[MagicMock, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_evidence_storage] = lambda: storage
    app.dependency_overrides[get_current_user] = lambda: admin_user
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        if previous_db_override is None:
            app.dependency_overrides.pop(get_db, None)
        else:
            app.dependency_overrides[get_db] = previous_db_override
        if previous_storage_override is None:
            app.dependency_overrides.pop(get_evidence_storage, None)
        else:
            app.dependency_overrides[get_evidence_storage] = (
                previous_storage_override
            )
        if previous_auth_override is None:
            app.dependency_overrides.pop(get_current_user, None)
        else:
            app.dependency_overrides[get_current_user] = previous_auth_override


def make_task(task_id: UUID | None = None) -> Task:
    now = datetime.now(timezone.utc)
    return Task(
        id=task_id or uuid4(),
        title="Inspect equipment",
        protocol_id=uuid4(),
        status=TaskStatus.PENDING,
        created_at=now,
        updated_at=now,
    )


def make_evidence(
    *,
    task_id: UUID | None = None,
    evidence_type: EvidenceType = EvidenceType.IMAGE,
    file_path: str = "9" * 32 + ".png",
) -> Evidence:
    now = datetime.now(timezone.utc)
    return Evidence(
        id=uuid4(),
        task_id=task_id or uuid4(),
        evidence_type=evidence_type,
        file_path=file_path,
        original_filename="capture.png",
        mime_type="image/png",
        captured_at=None,
        evidence_metadata={"sha256": "abc"},
        created_at=now,
    )


@pytest.mark.parametrize(
    ("evidence_type", "filename", "mime_type", "content"),
    VALID_FILES,
)
def test_storage_accepts_supported_formats(
    storage: LocalEvidenceStorage,
    tmp_path: Path,
    evidence_type: EvidenceType,
    filename: str,
    mime_type: str,
    content: bytes,
) -> None:
    stored = storage.store(
        BytesIO(content),
        original_filename=filename,
        mime_type=mime_type,
        evidence_type=evidence_type,
    )

    assert isinstance(stored, StoredEvidenceFile)
    assert stored.file_size == len(content)
    assert stored.sha256 == hashlib.sha256(content).hexdigest()
    assert re.fullmatch(r"[0-9a-f]{32}\.[a-z0-9]+", stored.reference)
    assert (storage.root / stored.reference).read_bytes() == content
    assert str(tmp_path) not in str(asdict(stored))


def test_storage_rejects_unsupported_extension(
    storage: LocalEvidenceStorage,
) -> None:
    with pytest.raises(UnsupportedEvidenceFormatError):
        storage.store(
            BytesIO(b"data"),
            original_filename="evidence.exe",
            mime_type="application/octet-stream",
            evidence_type=EvidenceType.DOCUMENT,
        )


def test_storage_rejects_mime_mismatch(storage: LocalEvidenceStorage) -> None:
    with pytest.raises(UnsupportedEvidenceFormatError):
        storage.store(
            BytesIO(PNG_SIGNATURE + b"image"),
            original_filename="image.png",
            mime_type="application/pdf",
            evidence_type=EvidenceType.IMAGE,
        )


def test_storage_rejects_invalid_file_signature(
    storage: LocalEvidenceStorage,
) -> None:
    with pytest.raises(InvalidEvidenceFileError):
        storage.store(
            BytesIO(b"%PDF-1.7 not a PNG"),
            original_filename="image.png",
            mime_type="image/png",
            evidence_type=EvidenceType.IMAGE,
        )
    assert list(storage.root.iterdir()) == []


def test_storage_rejects_empty_file_and_cleans_partial_file(
    storage: LocalEvidenceStorage,
) -> None:
    with pytest.raises(EmptyEvidenceFileError):
        storage.store(
            BytesIO(b""),
            original_filename="image.png",
            mime_type="image/png",
            evidence_type=EvidenceType.IMAGE,
        )
    assert list(storage.root.iterdir()) == []


class OversizedPngStream:
    def __init__(self) -> None:
        self.position = 0

    def seek(self, position: int) -> None:
        self.position = position

    def read(self, size: int) -> bytes:
        remaining = MAX_UPLOAD_SIZE + 1 - self.position
        chunk_size = min(size, remaining)
        if chunk_size <= 0:
            return b""
        chunk = bytes(chunk_size)
        if self.position == 0:
            chunk = PNG_SIGNATURE + chunk[len(PNG_SIGNATURE) :]
        self.position += chunk_size
        return chunk


def test_storage_rejects_upload_over_20_mb_and_cleans_partial_file(
    storage: LocalEvidenceStorage,
) -> None:
    with pytest.raises(EvidenceTooLargeError):
        storage.store(
            OversizedPngStream(),  # type: ignore[arg-type]
            original_filename="large.png",
            mime_type="image/png",
            evidence_type=EvidenceType.IMAGE,
        )
    assert list(storage.root.iterdir()) == []


def test_storage_cleans_partial_file_when_stream_read_fails(
    storage: LocalEvidenceStorage,
) -> None:
    class BrokenStream:
        read_count = 0

        def seek(self, position: int) -> None:
            self.read_count = 0

        def read(self, size: int) -> bytes:
            self.read_count += 1
            if self.read_count == 1:
                return PNG_SIGNATURE + b"partial"
            raise OSError("simulated source read failure")

    with pytest.raises(EvidenceStorageError):
        storage.store(
            BrokenStream(),  # type: ignore[arg-type]
            original_filename="image.png",
            mime_type="image/png",
            evidence_type=EvidenceType.IMAGE,
        )
    assert list(storage.root.iterdir()) == []


def test_cleanup_failure_does_not_mask_validation_error_or_log_path(
    storage: LocalEvidenceStorage,
    caplog: pytest.LogCaptureFixture,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    original_unlink = Path.unlink

    def fail_partial_cleanup(
        path: Path,
        *args: object,
        **kwargs: object,
    ) -> None:
        if path.name.endswith(".part"):
            raise PermissionError("simulated cleanup failure")
        original_unlink(path, *args, **kwargs)

    monkeypatch.setattr(Path, "unlink", fail_partial_cleanup)
    with caplog.at_level(logging.ERROR, logger="app.storage.local"):
        with pytest.raises(InvalidEvidenceFileError):
            storage.store(
                BytesIO(b"not a PNG"),
                original_filename="image.png",
                mime_type="image/png",
                evidence_type=EvidenceType.IMAGE,
            )

    assert "Could not remove temporary evidence file" in caplog.text
    assert str(storage.root) not in caplog.text
    monkeypatch.setattr(Path, "unlink", original_unlink)
    for path in storage.root.iterdir():
        path.unlink()


def test_storage_removes_final_file_if_temp_unlink_fails(
    storage: LocalEvidenceStorage,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    original_unlink = Path.unlink
    failed_once = False

    def fail_first_temp_unlink(
        path: Path,
        *args: object,
        **kwargs: object,
    ) -> None:
        nonlocal failed_once
        if path.name.endswith(".part") and not failed_once:
            failed_once = True
            raise PermissionError("simulated unlink failure")
        original_unlink(path, *args, **kwargs)

    monkeypatch.setattr(Path, "unlink", fail_first_temp_unlink)
    with pytest.raises(EvidenceStorageError):
        storage.store(
            BytesIO(PNG_SIGNATURE + b"image"),
            original_filename="image.png",
            mime_type="image/png",
            evidence_type=EvidenceType.IMAGE,
        )

    assert list(storage.root.iterdir()) == []


def test_storage_opens_valid_evidence_file(storage):
    from io import BytesIO

    stored = storage.store(
        BytesIO(b"\x89PNG\r\n\x1a\n" + b"\x00" * 16),
        original_filename="sample.png",
        mime_type="image/png",
        evidence_type=EvidenceType.IMAGE,
    )

    with storage.open(stored.reference) as source:
        assert source.read() == b"\x89PNG\r\n\x1a\n" + b"\x00" * 16
        assert not source.closed

    assert source.closed


def test_storage_open_rejects_invalid_and_missing_references(storage):
    with pytest.raises(InvalidStorageReferenceError):
        with storage.open("../outside.png"):
            pass

    with pytest.raises(InvalidStorageReferenceError):
        with storage.open("00000000000000000000000000000000.png"):
            pass


def test_storage_open_rejects_symlinks(storage, tmp_path):
    from io import BytesIO

    stored = storage.store(
        BytesIO(b"\x89PNG\r\n\x1a\n" + b"\x00" * 16),
        original_filename="sample.png",
        mime_type="image/png",
        evidence_type=EvidenceType.IMAGE,
    )

    outside_file = tmp_path / "outside.png"
    outside_file.write_bytes(b"private content")

    storage_path = storage.root / "00000000000000000000000000000000.png"
    storage_path.symlink_to(outside_file)

    with pytest.raises(InvalidStorageReferenceError):
        with storage.open(storage_path.name):
            pass

    assert storage_path.is_symlink()
    assert outside_file.read_bytes() == b"private content"


def test_storage_remove_only_accepts_generated_references(
    storage: LocalEvidenceStorage,
) -> None:
    stored = storage.store(
        BytesIO(PNG_SIGNATURE + b"image"),
        original_filename="image.png",
        mime_type="image/png",
        evidence_type=EvidenceType.IMAGE,
    )

    assert storage.remove(stored.reference)
    assert not storage.remove(stored.reference)
    with pytest.raises(InvalidStorageReferenceError):
        storage.remove("../../outside.png")


def test_storage_uses_generated_reference_for_untrusted_filename(
    storage: LocalEvidenceStorage,
) -> None:
    stored = storage.store(
        BytesIO(PNG_SIGNATURE + b"image"),
        original_filename="../../outside.png",
        mime_type="image/png",
        evidence_type=EvidenceType.IMAGE,
    )

    assert stored.original_filename == "outside.png"
    assert (storage.root / stored.reference).is_file()
    assert not (storage.root.parent / "outside.png").exists()


@pytest.mark.parametrize(
    ("evidence_type", "filename", "mime_type", "content"),
    VALID_FILES,
)
def test_upload_creates_record_and_stores_metadata(
    client: TestClient,
    db_session: MagicMock,
    queries: dict[type[object], MagicMock],
    storage: LocalEvidenceStorage,
    evidence_type: EvidenceType,
    filename: str,
    mime_type: str,
    content: bytes,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    task = make_task()
    queries[Task].first.return_value = task
    store = MagicMock(wraps=storage.store)
    monkeypatch.setattr(storage, "store", store)

    response = client.post(
        f"/api/v1/evidence/upload/{task.id}",
        data={"evidence_type": evidence_type.value},
        files={"file": (filename, content, mime_type)},
    )

    assert response.status_code == 201
    body = response.json()
    assert body["task_id"] == str(task.id)
    assert body["evidence_type"] == evidence_type.value
    assert body["original_filename"] == filename
    assert body["mime_type"] == mime_type
    assert body["evidence_metadata"]["file_size"] == len(content)
    assert body["evidence_metadata"]["sha256"] == hashlib.sha256(content).hexdigest()
    assert set(body) == {
        "id",
        "task_id",
        "evidence_type",
        "original_filename",
        "mime_type",
        "captured_at",
        "evidence_metadata",
        "created_at",
    }
    db_session.add.assert_called_once()
    db_session.commit.assert_called_once()
    record = db_session.add.call_args.args[0]
    assert record.file_path
    assert (storage.root / record.file_path).is_file()
    assert record.file_path not in response.text
    assert str(storage.root) not in response.text
    assert store.call_args.args[0].closed


def test_upload_rejects_missing_task_before_storing(
    client: TestClient,
    storage: LocalEvidenceStorage,
) -> None:
    response = client.post(
        f"/api/v1/evidence/upload/{uuid4()}",
        data={"evidence_type": "image"},
        files={"file": ("capture.png", PNG_SIGNATURE + b"image", "image/png")},
    )

    assert response.status_code == 404
    assert list(storage.root.iterdir()) == []


def test_upload_rejects_empty_file(
    client: TestClient,
    queries: dict[type[object], MagicMock],
    storage: LocalEvidenceStorage,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    queries[Task].first.return_value = make_task()
    task = queries[Task].first.return_value
    store = MagicMock(wraps=storage.store)
    monkeypatch.setattr(storage, "store", store)

    response = client.post(
        f"/api/v1/evidence/upload/{task.id}",
        data={"evidence_type": "image"},
        files={"file": ("empty.png", b"", "image/png")},
    )

    assert response.status_code == 422
    assert store.call_args.args[0].closed


def test_upload_rejects_file_over_size_limit(
    client: TestClient,
    queries: dict[type[object], MagicMock],
) -> None:
    queries[Task].first.return_value = make_task()
    task = queries[Task].first.return_value
    content = PNG_SIGNATURE + b"\x00" * (MAX_UPLOAD_SIZE + 1 - len(PNG_SIGNATURE))

    response = client.post(
        f"/api/v1/evidence/upload/{task.id}",
        data={"evidence_type": "image"},
        files={"file": ("large.png", content, "image/png")},
    )

    assert response.status_code == 413


def test_upload_removes_file_when_database_commit_fails(
    client: TestClient,
    db_session: MagicMock,
    queries: dict[type[object], MagicMock],
    storage: LocalEvidenceStorage,
) -> None:
    queries[Task].first.return_value = make_task()
    task = queries[Task].first.return_value
    db_session.commit.side_effect = OperationalError(
        "INSERT",
        {},
        RuntimeError("database unavailable"),
    )

    response = client.post(
        f"/api/v1/evidence/upload/{task.id}",
        data={"evidence_type": "image"},
        files={"file": ("capture.png", PNG_SIGNATURE + b"image", "image/png")},
    )

    assert response.status_code == 503
    db_session.rollback.assert_called_once()
    assert list(storage.root.iterdir()) == []


def test_list_evidence_supports_pagination_and_filters(
    client: TestClient,
    queries: dict[type[object], MagicMock],
) -> None:
    task_id = uuid4()
    evidence = make_evidence(task_id=task_id)
    queries[Task].first.return_value = make_task(task_id)
    query = queries[Evidence]
    query.all.return_value = [evidence]

    response = client.get(
        f"/api/v1/evidence/?skip=1&limit=2&task_id={task_id}&evidence_type=image"
    )

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["task_id"] == str(task_id)
    assert query.filter.call_count == 2
    assert [call.args[0].left.name for call in query.filter.call_args_list] == [
        "task_id",
        "evidence_type",
    ]
    query.order_by.assert_called_once()
    query.offset.assert_called_once_with(1)
    query.limit.assert_called_once_with(2)


def test_get_existing_evidence_and_hide_file_reference(
    client: TestClient,
    queries: dict[type[object], MagicMock],
) -> None:
    evidence = make_evidence()
    queries[Evidence].first.return_value = evidence
    queries[Task].first.return_value = make_task(evidence.task_id)

    response = client.get(f"/api/v1/evidence/{evidence.id}")

    assert response.status_code == 200
    assert response.json()["id"] == str(evidence.id)
    assert "file_path" not in response.json()


def test_get_missing_evidence_returns_404(client: TestClient) -> None:
    response = client.get(f"/api/v1/evidence/{uuid4()}")

    assert response.status_code == 404


@pytest.mark.parametrize(
    ("evidence_type", "filename", "mime_type", "content"),
    [
        (
            EvidenceType.IMAGE,
            "capture.jpg",
            "image/jpeg",
            b"\xff\xd8\xff\xe0JPEG content",
        ),
        (
            EvidenceType.AUDIO,
            "recording.ogg",
            "audio/ogg",
            b"OggS\x00\x02audio content",
        ),
    ],
)
def test_get_evidence_content_returns_file_and_safe_headers(
    client: TestClient,
    queries: dict[type[object], MagicMock],
    storage: LocalEvidenceStorage,
    evidence_type: EvidenceType,
    filename: str,
    mime_type: str,
    content: bytes,
) -> None:
    stored = storage.store(
        BytesIO(content),
        original_filename=filename,
        mime_type=mime_type,
        evidence_type=evidence_type,
    )
    task = make_task()
    evidence = make_evidence(
        task_id=task.id,
        evidence_type=evidence_type,
        file_path=stored.reference,
    )
    evidence.mime_type = mime_type
    queries[Evidence].first.return_value = evidence
    queries[Task].first.return_value = task

    response = client.get(
        f"/api/v1/evidence/{evidence.id}/content",
    )

    assert response.status_code == 200
    assert response.content == content
    assert response.headers["content-type"] == mime_type
    assert response.headers["content-disposition"] == "inline"
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["cache-control"] == "private, no-store"
    assert response.headers["content-length"] == str(len(content))
    assert stored.reference not in response.headers.values()
    assert str(storage.root) not in response.headers.values()


def test_get_missing_evidence_content_returns_404(
    client: TestClient,
) -> None:
    response = client.get(f"/api/v1/evidence/{uuid4()}/content")

    assert response.status_code == 404


def test_get_evidence_content_returns_404_when_file_is_missing(
    client: TestClient,
    queries: dict[type[object], MagicMock],
) -> None:
    evidence = make_evidence(file_path="a" * 32 + ".png")
    queries[Evidence].first.return_value = evidence
    queries[Task].first.return_value = make_task(evidence.task_id)

    response = client.get(
        f"/api/v1/evidence/{evidence.id}/content",
    )

    assert response.status_code == 404
    assert "Evidence content is unavailable." in response.json()["detail"]


def test_get_evidence_content_rejects_invalid_storage_reference(
    client: TestClient,
    queries: dict[type[object], MagicMock],
) -> None:
    evidence = make_evidence(file_path="../outside.png")
    queries[Evidence].first.return_value = evidence
    queries[Task].first.return_value = make_task(evidence.task_id)

    response = client.get(
        f"/api/v1/evidence/{evidence.id}/content",
    )

    assert response.status_code == 404
    assert "outside.png" not in response.text


def test_worker_cannot_get_another_workers_evidence_content(
    client: TestClient,
    queries: dict[type[object], MagicMock],
    storage: LocalEvidenceStorage,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    worker = User(
        id=uuid4(),
        name="Test Worker",
        email="worker@example.com",
        role=UserRole.WORKER,
        is_active=True,
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc),
    )
    task = make_task()
    task.assigned_worker_id = uuid4()
    evidence = make_evidence(task_id=task.id)
    queries[Evidence].first.return_value = evidence
    queries[Task].first.return_value = task
    monkeypatch.setitem(
        app.dependency_overrides,
        get_current_user,
        lambda: worker,
    )
    open_storage = MagicMock(wraps=storage.open)
    monkeypatch.setattr(storage, "open", open_storage)

    response = client.get(
        f"/api/v1/evidence/{evidence.id}/content",
    )

    assert response.status_code == 404
    open_storage.assert_not_called()


def test_patch_updates_captured_at_and_keeps_system_metadata(
    client: TestClient,
    db_session: MagicMock,
    queries: dict[type[object], MagicMock],
) -> None:
    evidence = make_evidence()
    original_reference = evidence.file_path
    original_type = evidence.evidence_type
    original_metadata = dict(evidence.evidence_metadata)
    queries[Evidence].first.return_value = evidence
    queries[Task].first.return_value = make_task(evidence.task_id)

    response = client.patch(
        f"/api/v1/evidence/{evidence.id}",
        json={
            "original_filename": "renamed.png",
            "captured_at": "2026-01-02T03:04:05+00:00",
        },
    )

    assert response.status_code == 200
    assert evidence.evidence_metadata == original_metadata
    assert evidence.captured_at == datetime(
        2026,
        1,
        2,
        3,
        4,
        5,
        tzinfo=timezone.utc,
    )
    assert evidence.file_path == original_reference
    assert evidence.evidence_type is original_type
    assert evidence.original_filename == "renamed.png"
    db_session.commit.assert_called_once()


def test_patch_rejects_system_generated_metadata_tampering(
    client: TestClient,
    db_session: MagicMock,
    queries: dict[type[object], MagicMock],
) -> None:
    evidence = make_evidence()
    evidence.evidence_metadata = {
        "storage_backend": "local",
        "file_size": 24,
        "sha256": "server-generated",
    }
    original_metadata = dict(evidence.evidence_metadata)
    queries[Evidence].first.return_value = evidence

    response = client.patch(
        f"/api/v1/evidence/{evidence.id}",
        json={
            "evidence_metadata": {
                "storage_backend": "attacker-controlled",
                "file_size": 0,
                "sha256": "forged",
            },
        },
    )

    assert response.status_code == 422
    assert evidence.evidence_metadata == original_metadata
    db_session.commit.assert_not_called()


def test_patch_empty_update_is_a_no_op(
    client: TestClient,
    db_session: MagicMock,
    queries: dict[type[object], MagicMock],
) -> None:
    evidence = make_evidence()
    queries[Evidence].first.return_value = evidence
    queries[Task].first.return_value = make_task(evidence.task_id)

    response = client.patch(f"/api/v1/evidence/{evidence.id}", json={})

    assert response.status_code == 200
    db_session.commit.assert_not_called()


def test_patch_rolls_back_when_database_commit_fails(
    client: TestClient,
    db_session: MagicMock,
    queries: dict[type[object], MagicMock],
) -> None:
    evidence = make_evidence()
    queries[Evidence].first.return_value = evidence
    queries[Task].first.return_value = make_task(evidence.task_id)
    db_session.commit.side_effect = OperationalError(
        "UPDATE",
        {},
        RuntimeError("database unavailable"),
    )

    response = client.patch(
        f"/api/v1/evidence/{evidence.id}",
        json={"original_filename": "updated.png"},
    )

    assert response.status_code == 503
    db_session.rollback.assert_called_once()


@pytest.mark.parametrize(
    ("payload", "expected_status"),
    [
        ({"evidence_type": "audio"}, 409),
        ({"file_path": "replacement.png"}, 422),
    ],
)
def test_patch_rejects_immutable_file_fields(
    client: TestClient,
    db_session: MagicMock,
    queries: dict[type[object], MagicMock],
    payload: dict[str, str],
    expected_status: int,
) -> None:
    evidence = make_evidence()
    queries[Evidence].first.return_value = evidence
    queries[Task].first.return_value = make_task(evidence.task_id)

    response = client.patch(
        f"/api/v1/evidence/{evidence.id}",
        json=payload,
    )

    assert response.status_code == expected_status
    db_session.commit.assert_not_called()