from nexusai.retrieval.query_rewriter import QueryRewriter


def test_normalize_phonetic_terms():
    assert QueryRewriter.normalize_terms("what is langline") == "what is LangChain"
    assert QueryRewriter.normalize_terms("explain quadrant vector db") == "explain Qdrant vector db"


def test_detect_ambiguous_term():
    candidates = QueryRewriter.detect_ambiguity("how does langline work")
    assert candidates == ["LangChain", "LangGraph"]
    assert QueryRewriter.detect_ambiguity("what is photosynthesis") == []
