from tools.tavily_tool import tavily_search


def test_tavily_search():
    results = tavily_search("Latest Ai Updates 2027!")
    assert results.strip(), "Expected at least one Tavily search result"
