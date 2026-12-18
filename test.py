import asyncio

from mcp_client import get_all_tools, tavily_mcp_search

if __name__ == "__main__":
    query ="5 days trvel plan to dubai fromm india"
    asyncio.run(get_all_tools())
