from types import SimpleNamespace

from nexusai.chat.service import UnifiedChatService


def _make_result(chunk_id: str, content: str, metadata: dict) -> SimpleNamespace:
    return SimpleNamespace(
        chunk=SimpleNamespace(
            id=chunk_id,
            content=content,
            metadata=metadata,
        )
    )


def test_extract_citations_skips_unreferenced_lookup_and_uses_clean_filename():
    service = UnifiedChatService.__new__(UnifiedChatService)
    lookup = {
        1: _make_result(
            "chunk-1",
            "def main(): return 'hello'",
            {
                "source": "/app/data/uploads/cf83a854_app.py",
                "filename": "cf83a854_app.py",
                "display_filename": "app.py",
                "page": 1,
            },
        )
    }

    # Casual message without [Source N] should not attach fallback citations
    assert service._extract_citations("Nice to meet you, Vineg!", lookup) == []

    # Referenced source should use clean display_filename instead of /app/data/uploads/...
    cited = service._extract_citations("Here is the entrypoint [Source 1].", lookup)
    assert len(cited) == 1
    assert cited[0].source == "app.py"
    assert cited[0].page == 1


def test_extract_citations_strips_uuid_prefix_when_only_source_path_exists():
    service = UnifiedChatService.__new__(UnifiedChatService)
    lookup = {
        1: _make_result(
            "chunk-2",
            "Sample content",
            {
                "source": "/app/data/uploads/cf83a854_app.py",
            },
        )
    }

    cited = service._extract_citations("See [Source 1].", lookup)
    assert len(cited) == 1
    assert cited[0].source == "app.py"
