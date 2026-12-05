import anyio
from mcp import Client

from mcp_server import mcp


async def main():
    async with Client(mcp) as client:
        print([t.name for t in (await client.list_tools()).tools])
        for name, args in [
            ("get_my_appointments", {}),
            ("search_knowledge", {"question": "What time do you open?"}),
        ]:
            result = await client.call_tool(name, args)
            print(name, result.content[0].text)


anyio.run(main)