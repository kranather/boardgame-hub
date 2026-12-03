from abc import ABC, abstractmethod
import uuid

from app.repositories.models.import_job_repo import ImportJobDb, ImportJobProgress


class ImportJobRepository(ABC):
    """The BGG collection import of each user (F4-06)."""

    @abstractmethod
    async def get(self, user_id: uuid.UUID) -> ImportJobDb | None:
        pass

    @abstractmethod
    async def start(self, user_id: uuid.UUID) -> ImportJobDb | None:
        """A new running job for the user, replacing a finished one. None if
        one is already running (atomic: two clicks cannot start two)."""
        pass

    @abstractmethod
    async def update(self, user_id: uuid.UUID, progress: ImportJobProgress) -> None:
        pass

    @abstractmethod
    async def remove_finished(self, user_id: uuid.UUID) -> ImportJobDb | None:
        """Delete the job and return it, unless it is still running (None,
        and the row stays)."""
        pass

    @abstractmethod
    async def interrupt_running(self, message: str) -> int:
        """Mark every running job as failed: at startup, when no import task
        can be alive any more (one worker). Returns how many."""
        pass
