"""NexusAI Code Intelligence Engine: Tree-sitter AST parsing, incremental indexing, and safe patching."""

from nexusai.code.analyzer import CodeAnalyzer
from nexusai.code.indexer import RepositoryIndexer
from nexusai.code.parser import CodeParser
from nexusai.code.patcher import CodePatcher
from nexusai.code.secret_filter import contains_secret, mask_secrets

__all__ = [
    "CodeAnalyzer",
    "CodeParser",
    "CodePatcher",
    "RepositoryIndexer",
    "contains_secret",
    "mask_secrets",
]

