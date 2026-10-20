
# -----------------============================-----------------
# File: test_project_memory_store.py
# Description: Tests ProjectMemoryStore's ability to save, retrieve,
#              update, list, and delete project summaries. Also
#              checks persistence, case-insensitive names, and
#              rejection of empty project names and summaries.
# -----------------============================-----------------

# Import pytest for test discovery, reusable fixtures, and
# assertions about expected exceptions.
import pytest

# Import the real project memory storage implementation.
# These tests exercise the actual SQLite-backed class.
from app.storage.project_memory_store import ProjectMemoryStore


# Register a reusable fixture named "memory_store".
# Pytest prepares this fixture whenever a test requests it.
@pytest.fixture
def memory_store(tmp_path):
    # tmp_path is provided by pytest and points to a temporary
    # directory for the current test.
    #
    # Construct a path for a database named project_memory.db
    # inside that temporary directory.
    #
    # Create a ProjectMemoryStore using this path. Its constructor
    # initializes the project_memories table if necessary.
    return ProjectMemoryStore(tmp_path / "project_memory.db")


# Verify that a project summary can be saved and then retrieved.
def test_save_and_get_memory(memory_store):
    # Save a summary for a project named "Neon Arena".
    memory_store.save_memory(
        "Neon Arena",
        "A mysterious neon arena with shifting geometry.",
    )

    # Retrieve the saved summary and verify that it exactly matches
    # the expected string, including punctuation and capitalization.
    assert memory_store.get_memory("Neon Arena") == (
        "A mysterious neon arena with shifting geometry."
    )


# Verify that saving a second summary for the same project updates
# the existing row instead of creating a duplicate project entry.
def test_update_existing_memory(memory_store):
    # Insert the initial summary.
    memory_store.save_memory("Neon Arena", "Initial design.")

    # Save a new summary under the same project name.
    # The SQL upsert should replace the existing summary.
    memory_store.save_memory("Neon Arena", "Updated design.")

    # The latest summary should now be returned.
    assert memory_store.get_memory("Neon Arena") == "Updated design."

    # Only one project entry should exist for this name.
    assert memory_store.list_projects() == ["Neon Arena"]


# Verify that project lookup ignores differences in ASCII letter case.
def test_project_name_is_case_insensitive(memory_store):
    # Save a memory using this capitalization.
    memory_store.save_memory("Neon Arena", "Persistent summary.")

    # Look up the same project using lowercase letters.
    # SQLite's NOCASE collation should allow the lookup to succeed.
    assert memory_store.get_memory("neon arena") == "Persistent summary."


# Verify that saved data remains available when a new store object
# is created using the same file-based database path.
def test_memory_survives_store_restart(tmp_path):
    # Build a path to the database file in the temporary directory.
    database_path = tmp_path / "project_memory.db"

    # Create the first store instance and save a summary.
    first_store = ProjectMemoryStore(database_path)
    first_store.save_memory("Neon Arena", "Remember this project.")

    # Create a separate store instance using the same database file.
    # Table initialization should preserve the existing row.
    second_store = ProjectMemoryStore(database_path)

    # Retrieve the summary through the second instance.
    assert second_store.get_memory("Neon Arena") == (
        "Remember this project."
    )


# Verify that list_projects() returns project names in the expected
# case-insensitive alphabetical order.
def test_list_projects(memory_store):
    # Insert the project whose name sorts later alphabetically.
    memory_store.save_memory("Zeta", "Second project.")

    # Insert the project whose name sorts earlier alphabetically.
    memory_store.save_memory("Neon Arena", "First project.")

    # The returned list should be sorted, not simply reflect
    # the order in which the save calls were made.
    assert memory_store.list_projects() == ["Neon Arena", "Zeta"]


# Verify that deleting an existing memory reports success and that
# deleting the same memory again reports that nothing was removed.
def test_delete_memory(memory_store):
    # Create the memory that will be deleted.
    memory_store.save_memory("Neon Arena", "Project summary.")

    # The first deletion should remove the row and return True.
    assert memory_store.delete_memory("Neon Arena") is True

    # A subsequent lookup should find no matching memory.
    assert memory_store.get_memory("Neon Arena") is None

    # The second deletion should find no row and return False.
    assert memory_store.delete_memory("Neon Arena") is False


# Verify that a project name containing only whitespace is rejected.
def test_reject_empty_project_name(memory_store):
    # pytest.raises expects save_memory() to raise ValueError.
    # The name "   " becomes an empty string after strip().
    with pytest.raises(ValueError):
        memory_store.save_memory("   ", "Some summary.")


# Verify that a summary containing only whitespace is rejected.
def test_reject_empty_summary(memory_store):
    # The project name is valid, but the summary "   " becomes
    # empty after strip(), so save_memory() should raise ValueError.
    with pytest.raises(ValueError):
        memory_store.save_memory("Neon Arena", "   ")
