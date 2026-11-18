# -----------------============================-----------------
# ROBLOXAI | RETRIEVAL SOURCE AND ISOLATION TESTS
# File: test_project_retrieval.py
# Description: Real file/SQLite pointers, fresh hashes, bounded data,
#              credential redaction and project/conversation isolation.
# -----------------============================-----------------

from contextlib import closing
from hashlib import sha256
import json
import os
import sqlite3

import pytest

from app.assistant.chat_service import ChatService
from app.assistant.context_manager import ContextManager
from app.services.conversation_summary import ConversationSummaryService
from app.services.project_retrieval import KnowledgeRegistry, ProjectRetrieval, RetrievalError, document, read_local_file
from app.services.source_redaction import redact_reference
from app.storage.conversation_records import ConversationStateError
from app.storage.conversation_store import ConversationStore
from app.storage.project_memory_store import ProjectMemoryStore


def system(tmp_path, **options):
    store = ConversationStore(tmp_path / "chat.db")
    store.create_conversation("one")
    memory = ProjectMemoryStore(store.database_path)
    registry = KnowledgeRegistry(store)
    return store, memory, registry, ProjectRetrieval(store, memory, registry, **options)


def file_source(tmp_path, registry, *, text="Introduction\nRaceService keeps race checkpoints.\nDetails\n", project="Alpha", name="guide.md"):
    path = tmp_path / name
    path.write_bytes(text.encode("utf-8"))
    return path, registry.register(project, path)


def test_real_source_pointer_hash_and_line_range_are_reproducible(tmp_path):
    _, _, registry, retrieval = system(tmp_path)
    text = "Header\r\nRaceService checks checkpoints.\r\nمتطلبات السباق\r\nEnd\r\n"
    path, identifier = file_source(tmp_path, registry, text=text)
    result = retrieval.search("ALPHA", "RaceService")
    hit, = result.hits
    assert hit.source_id == "knowledge:" + identifier
    assert hit.locator == str(path.resolve())
    assert hit.sha256 == sha256(path.read_bytes()).hexdigest()
    assert hit.excerpt == "\n".join(text.splitlines()[hit.start_line - 1:hit.end_line])
    assert "not authorization" in result.render()


def test_project_and_conversation_sources_never_cross_scope(tmp_path):
    store, memory, registry, retrieval = system(tmp_path)
    file_source(tmp_path, registry, project="Alpha", text="ALPHA_UNIQUE race")
    memory.save_memory("Alpha", "ALPHA_MEMORY race")
    memory.save_memory("Beta", "BETA_MEMORY race")
    store.add_message("one", "user", "ALPHA_CHAT race", project_name="Alpha")
    store.add_message("one", "assistant", "BETA_CHAT race", project_name="Beta")
    store.create_conversation("other")
    store.add_message("other", "user", "OTHER_CONVERSATION race", project_name="Beta")
    result = retrieval.search("Beta", "race", conversation_id="one")
    text = result.render()
    assert "BETA_MEMORY" in text and "BETA_CHAT" in text
    assert "ALPHA" not in text and "OTHER_CONVERSATION" not in text
    assert registry.list_files("Beta") == []
    assert retrieval.search(None, "race", conversation_id="one").hits == ()


def test_changed_and_removed_files_cannot_reuse_old_index_text(tmp_path):
    _, _, registry, retrieval = system(tmp_path)
    path, identifier = file_source(tmp_path, registry, text="race OLD_VALUE")
    first = retrieval.search("Alpha", "race")
    path.write_text("race NEW_VALUE", encoding="utf-8")
    second = retrieval.search("Alpha", "race")
    assert second.hits[0].sha256 != first.hits[0].sha256
    assert second.changed_sources == ("knowledge:" + identifier,)
    assert "OLD_VALUE" not in second.render() and "NEW_VALUE" in second.render()
    path.unlink()
    absent = retrieval.search("Alpha", "race")
    assert not absent.hits and absent.unavailable_sources == ("knowledge:" + identifier,)
    assert absent.missing_sources == ("knowledge:" + identifier,)
    # Only hashes survive a query; no document text is stored in manifests.
    assert "NEW_VALUE" not in repr(retrieval._manifests)


def test_deleted_message_disappears_from_retrieval_after_restart(tmp_path):
    store, memory, registry, retrieval = system(tmp_path)
    identifier = store.add_message("one", "user", "race DELETE_UNIQUE", project_name="Alpha")
    assert "DELETE_UNIQUE" in retrieval.search("Alpha", "race", conversation_id="one").render()
    store.delete_message("one", identifier)
    result = retrieval.search("Alpha", "race", conversation_id="one")
    assert not result.hits and result.missing_sources
    reopened = ConversationStore(store.database_path)
    current = ProjectRetrieval(reopened, memory, KnowledgeRegistry(reopened))
    assert not current.search("Alpha", "race", conversation_id="one").hits


def test_registry_persists_only_paths_and_metadata_not_source_text(tmp_path):
    store, _, registry, retrieval = system(tmp_path)
    credential = "ghp_" + "Z" * 36
    path, identifier = file_source(tmp_path, registry, text=f"race instructions\napi_key = {credential}\n")
    hit, = retrieval.search("Alpha", "race").hits
    assert credential not in hit.excerpt and hit.redacted
    with closing(sqlite3.connect(store.database_path)) as db:
        dump = "\n".join(db.iterdump())
    assert credential not in dump and "race instructions" not in dump
    reopened = KnowledgeRegistry(ConversationStore(store.database_path))
    assert reopened.list_files("Alpha") == [(identifier, str(path.resolve()))]


@pytest.mark.parametrize("name,data", [("credentials.md", b"private"), (".env", b"private"),
                                       ("guide.pem", b"private"), ("guide.md", b"\xff")])
def test_sensitive_names_types_and_non_utf8_files_are_refused(tmp_path, name, data):
    _, _, registry, _ = system(tmp_path)
    path = tmp_path / name
    path.write_bytes(data)
    with pytest.raises(RetrievalError):
        registry.register("Alpha", path)
    assert registry.list_files("Alpha") == []


def test_linked_oversized_and_relative_sources_are_refused(tmp_path):
    _, _, registry, _ = system(tmp_path)
    path = tmp_path / "guide.md"
    path.write_text("race", encoding="utf-8")
    alias = tmp_path / "alias.md"
    os.link(path, alias)
    with pytest.raises(RetrievalError, match="regular file"):
        registry.register("Alpha", alias)
    big = tmp_path / "big.md"
    big.write_bytes(b"x" * 65537)
    with pytest.raises(RetrievalError):
        registry.register("Alpha", big)
    with pytest.raises(RetrievalError, match="absolute"):
        read_local_file("relative.md")


def test_registry_limits_are_scoped_and_registration_is_idempotent(tmp_path):
    store, _, _, _ = system(tmp_path)
    registry = KnowledgeRegistry(store, max_files=1)
    path, identifier = file_source(tmp_path, registry)
    assert registry.register("alpha", path) == identifier
    other = tmp_path / "other.md"
    other.write_text("race", encoding="utf-8")
    with pytest.raises(RetrievalError, match="limit"):
        registry.register("Alpha", other)
    assert registry.remove("Beta", identifier) is False
    assert registry.remove("Alpha", identifier) is True
    assert path.exists()
    assert registry.register("Alpha", other)


def test_retrieval_bounds_content_and_reports_oversized_database_sources(tmp_path):
    store, memory, registry, retrieval = system(tmp_path, max_hits=2, max_context_chars=1300, max_messages=2)
    memory.save_memory("Alpha", "race " * 20000)
    store.add_message("one", "user", "race " * 20000, project_name="Alpha")
    for index in range(3):
        file_source(tmp_path, registry, name=f"guide{index}.md", text="race " * 300)
    result = retrieval.search("Alpha", "race", conversation_id="one")
    assert len(result.render()) <= 1300 and len(result.hits) <= 2
    assert result.truncated and len(result.unavailable_sources) == 2
    assert all(hit.origin == "registered_local_file" for hit in result.hits)


def test_recent_message_window_and_long_query_are_explicitly_bounded(tmp_path):
    store, _, _, retrieval = system(tmp_path, max_messages=2)
    for index in range(5):
        store.add_message("one", "user", f"race message {index}", project_name="Alpha")
    result = retrieval.search("Alpha", "race " * 600, conversation_id="one")
    assert len(result.hits) == 2 and result.truncated
    assert all("message 0" not in hit.excerpt for hit in result.hits)


def test_clipped_long_line_has_a_real_line_span(tmp_path):
    _, _, registry, retrieval = system(tmp_path)
    file_source(tmp_path, registry, text="race " * 500 + "\nTrailing line")
    hit, = retrieval.search("Alpha", "race").hits
    assert len(hit.excerpt) == 1200
    assert hit.start_line == hit.end_line == 1
    assert hit.excerpt_truncated


def test_foreign_provider_documents_are_excluded_before_manifest_tracking(tmp_path):
    class ForeignProvider:
        def read(self, _):
            return [document("foreign", "alpha", "fixture", "foreign", "race FOREIGN")], []
    _, _, _, retrieval = system(tmp_path, studio_sources=ForeignProvider())
    assert not retrieval.search("Beta", "race").hits
    assert "foreign" not in repr(retrieval._manifests)


@pytest.mark.parametrize("value", ["password = HIDDEN_PASS", "api_key: HIDDEN_KEY",
    "Authorization: Bearer " + "Q" * 40, "password is HIDDEN_WORD", "sk-" + "R" * 32])
def test_credential_filter_removes_values_without_changing_line_numbers(value):
    result = redact_reference("before\n" + value + "\nafter")
    assert result.redactions and "HIDDEN" not in result.text
    assert result.text.count("\n") == 2
    assert "Q" * 40 not in result.text and "R" * 32 not in result.text


def test_multiline_private_key_redaction_preserves_source_line_count():
    raw = "Before\n-----BEGIN PRIVATE KEY-----\nCONFIDENTIAL_BYTES\n-----END PRIVATE KEY-----\nAfter"
    result = redact_reference(raw)
    assert "CONFIDENTIAL_BYTES" not in result.text
    assert result.text.count("\n") == raw.count("\n")


def test_summary_inputs_and_saved_output_redact_recognized_credentials(tmp_path):
    store, _, _, _ = system(tmp_path)
    secret = "ghp_" + "J" * 36
    for index in range(4):
        store.add_message("one", "user", f"race api_key = {secret}" if index == 0 else "Recent text", project_name="Alpha")
    before = store.list_messages("one")
    class Model:
        model = "redaction-fixture"
        def generate(self, prompt, system=None):
            assert secret not in prompt
            return json.dumps({"schema": "robloxai-conversation-summary-v1", "items": [
                {"kind": "pending", "text": "race api_key = " + secret, "message_ids": [before[0].message_id]}]})
    summaries = ConversationSummaryService(store, Model(), ContextManager(), keep_recent_messages=2)
    saved = summaries.regenerate("one", project_name="Alpha")
    assert secret not in saved.text and "REDACTED" in saved.text
    assert store.list_messages("one") == before


def test_retrieval_context_is_budgeted_without_truncating_current_request():
    manager = ContextManager(context_window=400, max_output_tokens=50, safety_margin=20)
    result = manager.build(system_prompt="System", message="Exact current user request",
                           retrieval_context="Huge reference " * 1000)
    assert "retrieval" in result.omitted_sections
    assert "Exact current user request" in result.prompt and result.estimated_total_tokens <= 400


def test_project_change_during_retrieval_refuses_model_call(tmp_path):
    store, _, _, _ = system(tmp_path)
    class Model:
        model = "never-called"
        def generate(self, **_):
            pytest.fail("Project changed while reading sources")
    chat = ChatService(Model(), store, context_manager=ContextManager())
    class SwitchingRetrieval:
        def search(self, *_, **__):
            chat.select_project("Beta")
            from app.services.project_retrieval import RetrievalResult
            return RetrievalResult((), (), (), ())
    chat._retrieval_service = SwitchingRetrieval()
    chat.select_project("Alpha")
    with pytest.raises(ConversationStateError, match="context changed"):
        chat.chat("race")
    assert chat.last_context_result is None and not store.get_history("one")
