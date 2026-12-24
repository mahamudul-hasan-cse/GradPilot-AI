"""The reviewed catalogue file, and the import that applies it."""

import os
import subprocess
import sys
from collections import Counter
from datetime import date
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import pytest
from sqlalchemy import create_engine, select, text, update
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from app.models.application import Application
from app.models.saved_scholarship_deadline import SavedScholarshipDeadline
from app.models.scholarship import Scholarship
from app.models.user import User
from app.repositories.scholarship import ScholarshipRepository
from app.services.public_catalog_stats import SEED_SCHOLARSHIP_COUNT
from app.services.scholarship_catalogue import load_catalogue, sync_catalogue
from app.services.scholarship_recommendation.eligibility import nationality_is_eligible
from app.services.scholarship_verification import scholarship_status, scholarship_status_label
from scripts.seed_universities_scholarships import SCHOLARSHIPS as LEGACY_ROWS

CHECK_DAY = date(2026, 12, 24)
CLOSED_TO_BANGLADESH = {"rhodes", "mastercard-foundation", "manaaki-nz"}


@pytest.fixture(scope="module")
def shown():
    return {e.external_id: SimpleNamespace(**e.values) for e in load_catalogue() if e.action == "show"}


def test_every_legacy_row_is_accounted_for():
    titles = {e.match_title for e in load_catalogue() if e.match_title}
    assert titles == {row["title"] for row in LEGACY_ROWS}


def test_status_counts_on_the_day_checked(shown):
    counts = Counter(scholarship_status(row, reference=CHECK_DAY) for row in shown.values())
    assert counts == {"open": 28, "upcoming": 12, "not_announced": 9}
    assert len(shown) == SEED_SCHOLARSHIP_COUNT


def test_discontinued_duplicate_and_nomination_only_rows_are_hidden():
    hidden = {e.external_id for e in load_catalogue() if e.action == "hide"}
    assert hidden == {
        "wellcome-doctoral",
        "vanier-canada",
        "orange-knowledge",
        "endeavour-leadership",
        "mit-presidential",
        "berkeley-fellowship",
        "kgsp",
    }


def test_nationality_matching_covers_awards_closed_to_bangladeshis(shown):
    refused = {
        key for key, row in shown.items() if nationality_is_eligible("Bangladeshi", row.eligible_nationalities) is False
    }
    assert refused == CLOSED_TO_BANGLADESH
    for key in CLOSED_TO_BANGLADESH:
        assert "Bangladesh" in shown[key].eligibility
        assert "cannot" in shown[key].eligibility
        assert shown[key].description.startswith("Not open to Bangladeshi students")


def test_uncertain_rows_say_so(shown):
    label = {key: scholarship_status_label(row, reference=CHECK_DAY) for key, row in shown.items()}
    assert label["singa"] == label["edinburgh-global"] == "Dates not announced"
    assert "could not confirm" in shown["singa"].dates_note
    assert "withdrawn" in shown["edinburgh-global"].dates_note
    assert "2027 not confirmed" in label["turkiye-scholarships"]
    assert "not confirmed" in label["australia-awards"]
    assert "could not confirm Bangladesh's eligibility" in shown["daad-epos"].eligibility


def test_eiffel_has_no_apply_link_and_explains_who_applies(shown):
    eiffel = shown["eiffel"]
    assert eiffel.application_url is None
    assert eiffel.deadline is None
    assert "French institutions apply for you" in eiffel.dates_note


@pytest.fixture(scope="module")
def database_url():
    """A throwaway database built by the real migrations, so the whole chain is checked too."""
    server = os.environ.get("TEST_DATABASE_URL")
    if not server:
        pytest.skip("TEST_DATABASE_URL is not set")
    server = server.replace("+asyncpg", "")
    name = f"gradpilot_catalogue_{uuid4().hex[:12]}"
    admin = create_engine(server, isolation_level="AUTOCOMMIT")
    with admin.connect() as connection:
        connection.execute(text(f"CREATE DATABASE {name}"))
    url = make_url(server).set(database=name).render_as_string(hide_password=False)
    try:
        subprocess.run(
            [sys.executable, "-m", "alembic", "upgrade", "head"],
            cwd=Path(__file__).resolve().parent.parent,
            env={**os.environ, "DATABASE_URL": url},
            check=True,
            capture_output=True,
        )
        yield url.replace("postgresql://", "postgresql+asyncpg://")
    finally:
        with admin.connect() as connection:
            connection.execute(text(f"DROP DATABASE {name} WITH (FORCE)"))
        admin.dispose()


@pytest.fixture
async def session(database_url):
    engine = create_async_engine(database_url)
    async with engine.connect() as connection:
        transaction = await connection.begin()
        async with AsyncSession(bind=connection, expire_on_commit=False) as db:
            for row in LEGACY_ROWS:
                values = {**row, "deadline": date.fromisoformat(row["deadline"]) if row.get("deadline") else None}
                db.add(Scholarship(id=uuid4(), is_active=True, **values))
            await db.flush()
            yield db
        await transaction.rollback()
    await engine.dispose()


async def _user(db):
    user = User(email=f"{uuid4()}@example.com", hashed_password="x", full_name="Student")
    db.add(user)
    await db.flush()
    return user.id


async def test_import_updates_in_place_and_second_run_changes_nothing(session):
    before = {row.title: row.id for row in (await session.execute(select(Scholarship))).scalars()}

    first = await sync_catalogue(session, load_catalogue())
    assert [len(first.inserted), len(first.updated), len(first.hidden)] == [15, 34, 7]
    assert first.unmanaged == []

    rows = {row.external_id: row for row in (await session.execute(select(Scholarship))).scalars()}
    assert set(before.values()) <= {row.id for row in rows.values()}
    assert rows["nl-scholarship"].id == before["Holland Scholarship"]
    assert len(await ScholarshipRepository(session).list_visible(reference=CHECK_DAY)) == 49

    session.expire_all()
    second = await sync_catalogue(session, load_catalogue())
    assert second.inserted == second.updated == second.hidden == second.moved == []
    assert len(second.unchanged) == 56


async def test_kgsp_records_move_to_gks_without_losing_any(session):
    ids = {row.title: row.id for row in (await session.execute(select(Scholarship))).scalars()}
    kgsp, gks = ids["Korean Government Scholarship (KGSP)"], ids["Global Korea Scholarship (GKS)"]
    only_kgsp, saved_both = await _user(session), await _user(session)
    session.add(Application(user_id=only_kgsp, scholarship_id=kgsp))
    for user, scholarship in ((only_kgsp, kgsp), (saved_both, kgsp), (saved_both, gks)):
        session.add(
            SavedScholarshipDeadline(user_id=user, scholarship_id=scholarship, title="Saved", due_date=CHECK_DAY)
        )
    await session.flush()

    await sync_catalogue(session, load_catalogue())

    assert (await session.scalar(select(Application.scholarship_id).where(Application.user_id == only_kgsp))) == gks
    saved = (
        await session.execute(select(SavedScholarshipDeadline.user_id, SavedScholarshipDeadline.scholarship_id))
    ).all()
    assert sorted(saved, key=str) == sorted([(only_kgsp, gks), (saved_both, kgsp), (saved_both, gks)], key=str)


async def test_ambiguous_titles_stop_the_import(session):
    await session.execute(
        update(Scholarship).where(Scholarship.title == "Rhodes Scholarship").values(title="Chevening Scholarships")
    )
    session.expire_all()
    with pytest.raises(ValueError, match="more than one"):
        await sync_catalogue(session, load_catalogue())
