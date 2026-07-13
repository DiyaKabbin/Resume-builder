from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client
from dotenv import load_dotenv
import asyncio
import os
import json

load_dotenv()
TAVILY_MCP_URL = f"https://mcp.tavily.com/mcp/?tavilyApiKey={os.getenv('TAVILY_API_KEY')}"

async def main():
    async with streamablehttp_client(TAVILY_MCP_URL) as (read, write, _):
        async with ClientSession(read, write) as session:
            await session.initialize()
            tools = await session.list_tools()
            for tool in tools.tools:
                if tool.name == "tavily_research":
                    print(json.dumps(tool.inputSchema, indent=2))

asyncio.run(main())
