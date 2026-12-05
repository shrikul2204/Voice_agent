import inspect
import os
from pathlib import Path

import yaml
from mcp.server import MCPServer

from agent.knowledge import KnowledgeBase
from agent.tools import Session, build_tools
from backend.db import init_db

folder = Path(__file__).parent / "businesses" / os.getenv("BUSINESS", "glow_clinic")
profile = yaml.safe_load((folder / "profile.yaml").read_text(encoding="utf-8"))
init_db()
session = Session()  # one stdio process serves one client
mcp = MCPServer("voice-agent-tools")


class _Params:
    """Stands in for Pipecat's params: it just captures the tool result."""

    result = None

    async def result_callback(self, result):
        self.result = result


def adapt(fn):
    async def wrapper(**kwargs):
        params = _Params()
        await fn(params, **kwargs)
        return params.result

    # Give MCP the original name, description and arguments, minus `params`
    sig = inspect.signature(fn)
    wrapper.__name__, wrapper.__doc__ = fn.__name__, fn.__doc__
    wrapper.__signature__ = sig.replace(
        parameters=list(sig.parameters.values())[1:], return_annotation=dict
    )
    wrapper.__annotations__ = {k: v for k, v in fn.__annotations__.items() if k != "params"}
    wrapper.__annotations__["return"] = dict
    return wrapper


for tool in build_tools(profile, KnowledgeBase(folder / "kb"), session):
    mcp.tool()(adapt(tool))

if __name__ == "__main__":
    mcp.run(transport="stdio")