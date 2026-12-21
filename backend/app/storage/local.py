
import hashlib
import logging
import os
import re
import stat
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import BinaryIO, Iterator
from uuid import uuid4

from app.models.enums import EvidenceType


logger = logging.getLogger(__name__)

MAX_UPLOAD_SIZE = 20 * 1024 * 1024
CHUNK_SIZE = 64 * 1024

_ALLOWED_MIME_TYPES = {
    EvidenceType.IMAGE: {
        ".jpg": {"image/jpeg"},
        ".jpeg": {"image/jpeg"},
        ".png": {"image/png"},
    },
    EvidenceType.AUDIO: {
        ".mp3": {"audio/mpeg", "audio/mp3"},
        ".wav": {"audio/wav", "audio/wave", "audio/x-wav"},
        ".ogg": {"audio/ogg"},
    },
    EvidenceType.VIDEO: {
        ".mp4": {"video/mp4"},
    },
    EvidenceType.DOCUMENT: {
        ".pdf": {"application/pdf"},
    },
}

_REFERENCE_PATTERN = re.compile(
    r"^[0-9a-f]{32}\.(?:jpg|jpeg|png|mp3|wav|ogg|mp4|pdf)$"
)


class EvidenceStorageError(Exception):
    """Base error for evidence storage operations."""


class EvidenceValidationError(EvidenceStorageError):
    """Base error for invalid evidence upload content or metadata."""


class UnsupportedEvidenceFormatError(EvidenceValidationError):
    """The evidence type, filename extension, or MIME type is unsupported."""


class EmptyEvidenceFileError(EvidenceValidationError):
    """The uploaded file contains no bytes."""


class EvidenceTooLargeError(EvidenceValidationError):
    """The uploaded file exceeds the configured size limit."""


class InvalidEvidenceFileError(EvidenceValidationError):
    """The uploaded file signature does not match its declared format."""


class InvalidStorageReferenceError(EvidenceStorageError):
    """A storage reference is not a valid generated evidence filename."""


@dataclass(frozen=True, slots=True)
class StoredEvidenceFile:
    reference: str
    original_filename: str
    mime_type: str
    file_size: int
    sha256: str


class LocalEvidenceStorage:
    """Chunked, local-filesystem storage for development evidence uploads."""

    max_upload_size = MAX_UPLOAD_SIZE
    chunk_size = CHUNK_SIZE

    def __init__(self, root: str | Path | None = None) -> None:
        if root is None:
            configured_root = os.getenv("DRISHTI_EVIDENCE_STORAGE_DIR")
            root = (
                Path(configured_root)
                if configured_root
                else Path(__file__).resolve().parents[2]
                / "storage"
                / "evidence"
            )

        self.root = Path(root).expanduser().resolve()

    def store(
        self,
        source: BinaryIO,
        *,
        original_filename: str | None,
        mime_type: str | None,
        evidence_type: EvidenceType,
    ) -> StoredEvidenceFile:
        filename = self._safe_original_filename(original_filename)
        extension = Path(filename).suffix.lower()

        normalized_mime_type = (
            mime_type.split(";", maxsplit=1)[0].strip().lower()
            if mime_type
            else ""
        )

        allowed_types = _ALLOWED_MIME_TYPES.get(evidence_type, {})

        if normalized_mime_type not in allowed_types.get(extension, set()):
            raise UnsupportedEvidenceFormatError(
                "Evidence type, filename extension, and MIME type must match "
                "a supported format."
            )

        try:
            source.seek(0)
            self.root.mkdir(
                parents=True,
                exist_ok=True,
                mode=0o700,
            )
        except OSError as error:
            raise EvidenceStorageError(
                "Could not prepare evidence storage."
            ) from error

        storage_id = uuid4().hex
        temporary_path = self.root / f".{storage_id}.part"
        final_path = self.root / f"{storage_id}{extension}"

        temp_created = False
        final_created = False
        succeeded = False

        try:
            descriptor = os.open(
                temporary_path,
                os.O_CREAT | os.O_EXCL | os.O_WRONLY,
                0o600,
            )
            temp_created = True

            file_size = 0
            signature = bytearray()
            checksum = hashlib.sha256()

            with os.fdopen(descriptor, "wb") as destination:
                while True:
                    chunk = source.read(self.chunk_size)

                    if not chunk:
                        break

                    if not isinstance(chunk, bytes):
                        raise EvidenceStorageError(
                            "Evidence source must provide binary data."
                        )

                    file_size += len(chunk)

                    if file_size > self.max_upload_size:
                        raise EvidenceTooLargeError(
                            "Evidence files must not exceed 20 MB."
                        )

                    if len(signature) < 16:
                        signature.extend(chunk[: 16 - len(signature)])

                    checksum.update(chunk)
                    destination.write(chunk)

            if file_size == 0:
                raise EmptyEvidenceFileError(
                    "Evidence files cannot be empty."
                )

            if not self._has_valid_signature(
                extension,
                bytes(signature),
            ):
                raise InvalidEvidenceFileError(
                    "File signature does not match the declared format."
                )

            os.link(temporary_path, final_path)
            final_created = True

            temporary_path.unlink()
            temp_created = False
            succeeded = True

            return StoredEvidenceFile(
                reference=final_path.name,
                original_filename=filename,
                mime_type=normalized_mime_type,
                file_size=file_size,
                sha256=checksum.hexdigest(),
            )

        except OSError as error:
            raise EvidenceStorageError(
                "Could not store the evidence file."
            ) from error

        finally:
            if not succeeded:
                if temp_created:
                    self._cleanup_path(temporary_path, "temporary")

                if final_created:
                    self._cleanup_path(
                        final_path,
                        "partially stored",
                    )

    @contextmanager
    def open(self, reference: str) -> Iterator[BinaryIO]:
        """Safely open a stored evidence file for binary reading."""

        if not isinstance(reference, str) or not _REFERENCE_PATTERN.fullmatch(
            reference
        ):
            raise InvalidStorageReferenceError(
                "Invalid evidence storage reference."
            )

        path = self.root / reference
        descriptor = None

        try:
            if path.is_symlink():
                raise InvalidStorageReferenceError(
                    "Invalid evidence storage reference."
                )

            if path.resolve(strict=True).parent != self.root:
                raise InvalidStorageReferenceError(
                    "Invalid evidence storage reference."
                )

            flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
            descriptor = os.open(path, flags)

            file_stat = os.fstat(descriptor)

            if not stat.S_ISREG(file_stat.st_mode):
                raise InvalidStorageReferenceError(
                    "Evidence reference must point to a regular file."
                )

            source = os.fdopen(descriptor, "rb")
            descriptor = None

        except InvalidStorageReferenceError:
            raise

        except OSError as error:
            raise InvalidStorageReferenceError(
                "Evidence file does not exist or cannot be opened."
            ) from error

        finally:
            if descriptor is not None:
                os.close(descriptor)

        try:
            yield source
        finally:
            source.close()

    def remove(self, reference: str) -> bool:
        if not isinstance(reference, str) or not _REFERENCE_PATTERN.fullmatch(
            reference
        ):
            raise InvalidStorageReferenceError(
                "Invalid evidence storage reference."
            )

        path = self.root / reference

        if (
            path.resolve(strict=False).parent != self.root
            or path.is_symlink()
        ):
            raise InvalidStorageReferenceError(
                "Invalid evidence storage reference."
            )

        try:
            path.unlink()
        except FileNotFoundError:
            return False
        except OSError as error:
            raise EvidenceStorageError(
                "Could not remove the evidence file."
            ) from error

        return True

    @staticmethod
    def _cleanup_path(
        path: Path,
        file_description: str,
    ) -> None:
        try:
            path.unlink(missing_ok=True)
        except OSError as error:
            logger.error(
                "Could not remove %s evidence file after a failed storage "
                "operation (%s).",
                file_description,
                type(error).__name__,
            )

    @staticmethod
    def _safe_original_filename(
        filename: str | None,
    ) -> str:
        if not filename:
            raise UnsupportedEvidenceFormatError(
                "An original filename with a supported extension is required."
            )

        basename = PurePosixPath(
            filename.replace("\\", "/")
        ).name

        if (
            not basename
            or basename in {".", ".."}
            or len(basename) > 1024
        ):
            raise UnsupportedEvidenceFormatError(
                "Invalid original filename."
            )

        return basename

    @staticmethod
    def _has_valid_signature(
        extension: str,
        signature: bytes,
    ) -> bool:
        if extension in {".jpg", ".jpeg"}:
            return signature.startswith(b"\xff\xd8\xff")

        if extension == ".png":
            return signature.startswith(b"\x89PNG\r\n\x1a\n")

        if extension == ".mp3":
            has_id3_header = signature.startswith(b"ID3")

            has_mpeg_frame = (
                len(signature) >= 2
                and signature[0] == 0xFF
                and signature[1] & 0xE0 == 0xE0
            )

            return has_id3_header or has_mpeg_frame

        if extension == ".wav":
            return (
                len(signature) >= 12
                and signature[:4] == b"RIFF"
                and signature[8:12] == b"WAVE"
            )

        if extension == ".ogg":
            return signature.startswith(b"OggS")

        if extension == ".mp4":
            return (
                len(signature) >= 8
                and signature[4:8] == b"ftyp"
            )

        if extension == ".pdf":
            return signature.startswith(b"%PDF-")

        return False
