from mcp_servers.local_support import read_sample
from mcp_servers.portfolio.tools import EvidenceFilters, EvidenceItem, keyword_search


def test_keyword_search_filters_and_unknown_requirement():
    items = [EvidenceItem.model_validate(item) for item in read_sample("portfolio_items.json")]
    matched = keyword_search("churn classification", 1, EvidenceFilters(skills=["PYTHON"]), items)
    assert [item.evidence_id for item in matched] == ["evidence-001"]
    assert keyword_search("churn", 5, EvidenceFilters(type="proposal"), items) == []
    assert keyword_search("translation", 5, EvidenceFilters(), items) == []
