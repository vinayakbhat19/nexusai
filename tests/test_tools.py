"""Unit tests for tool registry and controlled tools."""

import csv
from pathlib import Path

import pytest

from nexusai.embeddings import MockEmbeddings
from nexusai.retrieval.hybrid_search import BM25Index, HybridRetriever
from nexusai.retrieval.vector_store import QdrantVectorStore
from nexusai.schemas import Chunk, ToolCall
from nexusai.tools import (
    CalculatorTool,
    CodebaseSearchTool,
    CSVAnalysisTool,
    DocumentSearchTool,
    ToolRegistry,
)


@pytest.fixture
def temp_csv_file(tmp_path: Path) -> Path:
    p = tmp_path / "sales.csv"
    with open(p, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["region", "rep", "revenue"])
        writer.writerow(["North", "Alice", "100.5"])
        writer.writerow(["North", "Bob", "150.0"])
        writer.writerow(["South", "Charlie", "200.0"])
    return p


@pytest.fixture
def sample_retriever():
    vstore = QdrantVectorStore("tool_doc_test", in_memory=True, embeddings=MockEmbeddings(64))
    retriever = HybridRetriever(vector_store=vstore, bm25_index=BM25Index())
    retriever.index_chunks(
        [
            Chunk(
                document_id="1",
                content="NexusAI implements bounded tool calling.",
                chunk_index=0,
                metadata={"source": "manual.md"},
            )
        ]
    )
    return retriever


def test_calculator_basic():
    calc = CalculatorTool()
    res = calc.execute(expression="10 + 5 * 2")
    assert res.success is True
    assert res.output == 20

    res2 = calc.execute(expression="sqrt(144) + abs(-10)")
    assert res2.success is True
    assert res2.output == 22


def test_calculator_safety():
    calc = CalculatorTool()
    # Unsafe identifier / function call
    res = calc.execute(expression="__import__('os').system('ls')")
    assert res.success is False
    assert "Unsupported" in res.error or "whitelist" in res.error

    # Exponent threshold
    res2 = calc.execute(expression="2 ** 5000")
    assert res2.success is False
    assert "exceeds maximum allowed threshold" in res2.error


def test_document_search_tool(sample_retriever):
    tool = DocumentSearchTool(retriever=sample_retriever)
    res = tool.execute(query="bounded tool calling", top_k=1)
    assert res.success is True
    assert "NexusAI implements bounded tool calling" in res.output
    assert "manual.md" in res.output


def test_csv_analysis_tool(temp_csv_file: Path, tmp_path: Path):
    tool = CSVAnalysisTool(allowed_dir=tmp_path)

    # Summary
    res_summary = tool.execute(file_name="sales.csv", operation="summary")
    assert res_summary.success is True
    assert res_summary.output["total_rows"] == 3

    # Stats
    res_stats = tool.execute(file_name="sales.csv", operation="stats", column="revenue")
    assert res_stats.success is True
    assert res_stats.output["sum"] == 450.5
    assert res_stats.output["max"] == 200.0

    # Filter
    res_filter = tool.execute(file_name="sales.csv", operation="filter", column="region", operator="==", value="North")
    assert res_filter.success is True
    assert res_filter.output["matching_rows_count"] == 2

    # Aggregate
    res_agg = tool.execute(
        file_name="sales.csv", operation="aggregate", column="revenue", group_by="region", agg_func="sum"
    )
    assert res_agg.success is True
    assert res_agg.output["results"]["North"] == 250.5
    assert res_agg.output["results"]["South"] == 200.0


def test_csv_analysis_prevents_directory_traversal(tmp_path: Path):
    tool = CSVAnalysisTool(allowed_dir=tmp_path)
    res = tool.execute(file_name="../../etc/passwd", operation="summary")
    assert res.success is False
    assert "Access denied" in res.error or "traversal" in res.error.lower()


def test_codebase_search_tool(tmp_path: Path):
    repo = tmp_path / "my_repo"
    repo.mkdir()
    (repo / "main.py").write_text("def hello():\n    return 'world'\n", encoding="utf-8")
    (repo / "test.txt").write_text("sample documentation", encoding="utf-8")

    tool = CodebaseSearchTool(repo_root=repo)

    # find_files
    res_files = tool.execute(operation="find_files", pattern="*.py")
    assert res_files.success is True
    assert "main.py" in res_files.output["files"]

    # search_text
    res_search = tool.execute(operation="search_text", pattern="def hello")
    assert res_search.success is True
    assert len(res_search.output["matches"]) == 1
    assert res_search.output["matches"][0]["line"] == 1

    # read_file
    res_read = tool.execute(operation="read_file", file_path="main.py", start_line=1, end_line=2)
    assert res_read.success is True
    assert "def hello():" in res_read.output["content"]


def test_tool_registry():
    calc = CalculatorTool()
    registry = ToolRegistry()
    registry.register(calc)

    assert registry.get("calculator") is not None
    assert len(registry.list_tools()) == 1

    call = ToolCall(name="calculator", arguments={"expression": "100 / 4"})
    result = registry.execute(call)
    assert result.success is True
    assert result.output == 25

    # Unknown tool
    unknown_result = registry.execute("unregistered_tool")
    assert unknown_result.success is False
    assert "not registered" in unknown_result.error
