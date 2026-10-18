
import pytest

from app.storage.project_memory_store import ProjectMemoryStore


@pytest.fixture
def memory_store(tmp_path):
    return ProjectMemoryStore(tmp_path / "project_memory.db")


def test_save_and_get_memory(memory_store):
    memory_store.save_memory(
        "Neon Arena",
        "A mysterious neon arena with shifting geometry.",
    )

    assert memory_store.get_memory("Neon Arena") == (
        "A mysterious neon arena with shifting geometry."
    )


def test_update_existing_memory(memory_store):
    memory_store.save_memory("Neon Arena", "Initial design.")
    memory_store.save_memory("Neon Arena", "Updated design.")

    assert memory_store.get_memory("Neon Arena") == "Updated design."
    assert memory_store.list_projects() == ["Neon Arena"]


def test_project_name_is_case_insensitive(memory_store):
    memory_store.save_memory("Neon Arena", "Persistent summary.")

    assert memory_store.get_memory("neon arena") == "Persistent summary."


def test_memory_survives_store_restart(tmp_path):
    database_path = tmp_path / "project_memory.db"

    first_store = ProjectMemoryStore(database_path)
    first_store.save_memory("Neon Arena", "Remember this project.")

    second_store = ProjectMemoryStore(database_path)

    assert second_store.get_memory("Neon Arena") == (
        "Remember this project."
    )


def test_list_projects(memory_store):
    memory_store.save_memory("Zeta", "Second project.")
    memory_store.save_memory("Neon Arena", "First project.")

    assert memory_store.list_projects() == ["Neon Arena", "Zeta"]


def test_delete_memory(memory_store):
    memory_store.save_memory("Neon Arena", "Project summary.")

    assert memory_store.delete_memory("Neon Arena") is True
    assert memory_store.get_memory("Neon Arena") is None
    assert memory_store.delete_memory("Neon Arena") is False


def test_reject_empty_project_name(memory_store):
    with pytest.raises(ValueError):
        memory_store.save_memory("   ", "Some summary.")


def test_reject_empty_summary(memory_store):
    with pytest.raises(ValueError):
        memory_store.save_memory("Neon Arena", "   ")
