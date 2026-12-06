from nexusai.chat.service import UnifiedChatService


def test_scope_document_ids_prefers_attachments_unless_older_files_requested():
    service = UnifiedChatService.__new__(UnifiedChatService)
    authorized = ["doc-old-1", "doc-old-2", "doc-new-3"]
    attachments = [{"document_id": "doc-new-3", "filename": "afffff.png"}]

    # With attachment and normal query -> only attached doc
    assert (
        service._scope_document_ids(
            query="what name of the character in the image",
            attachments=attachments,
            authorized_doc_ids=authorized,
        )
        == ["doc-new-3"]
    )

    # No attachment and casual query -> no retrieval
    assert (
        service._scope_document_ids(
            query="what are u doing",
            attachments=None,
            authorized_doc_ids=authorized,
        )
        == []
    )

    # Explicit request for older/uploaded files -> search all authorized docs
    assert (
        service._scope_document_ids(
            query="check my previous uploaded file for the movie title",
            attachments=None,
            authorized_doc_ids=authorized,
        )
        == authorized
    )
