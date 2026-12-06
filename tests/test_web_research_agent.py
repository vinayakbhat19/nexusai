from datetime import datetime
from nexusai.agents.web_research import WebResearchAgent


def test_web_research_agent_recency_and_scrape():
    class FakeSearch:
        def __init__(self):
            self.calls = []

        def run(self, query: str, max_results: int = 5, timelimit: str | None = None):
            self.calls.append((query, max_results, timelimit))
            return [
                {
                    "title": "Latest AI Internships",
                    "url": "https://example.com/internships",
                    "snippet": "Openings for winter/spring.",
                }
            ]

    class FakeFetch:
        def run(self, url: str):
            return {"url": url, "title": "Latest AI Internships", "content": "Apply by Dec 2026."}

    search = FakeSearch()
    fetch = FakeFetch()
    agent = WebResearchAgent(search_tool=search, fetch_tool=fetch)

    res = agent.research("latest AI/ML internship openings")
    assert search.calls, "Expected search_tool.run to be called"
    q_sent, _, tl = search.calls[0]
    assert str(datetime.now().year) in q_sent
    assert tl in ("m", "w")
    assert len(res["results"]) == 1
    assert "Apply by Dec 2026." in res["results"][0]["scraped_content"]
    assert "<untrusted_web_content" in res["context_block"]
