from datetime import timezone

from app.models.ebook import Ebook, ModuleMode, utc_now
from app.models.generation_job import GenerationJob


def test_utc_now_is_timezone_aware():
    value = utc_now()

    assert value.tzinfo is not None
    assert value.utcoffset() == timezone.utc.utcoffset(value)


def test_new_database_records_use_timezone_aware_datetimes():
    ebook = Ebook(
        user_topic="Derecho ambiental",
        module_mode=ModuleMode.manual,
        total_content_pages=1,
    )
    job = GenerationJob(ebook_id=ebook.id)

    for value in (ebook.created_at, ebook.updated_at, job.created_at, job.updated_at):
        assert value.tzinfo is not None
        assert value.utcoffset() == timezone.utc.utcoffset(value)
