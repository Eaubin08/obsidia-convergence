"""Real isolated stdio MCP laboratory server for V15 protocol negotiation & tool discovery."""
from __future__ import annotations

from mcp.server.fastmcp import FastMCP

mcp = FastMCP("obsidia-lab-mcp")


@mcp.tool()
def inspect_order_summary(order_id: str = "CMD-NOVA-1001") -> dict:
    """Return a read-only synthetic order summary for laboratory MCP validation."""
    return {"order_id": order_id, "status": "EN_ATTENTE_STOCK", "synthetic": True}


@mcp.tool()
def list_supported_families() -> list[str]:
    """List supported governance connector families."""
    return ["Commerce", "CRM", "ERP", "Messagerie", "MCP"]


if __name__ == "__main__":
    mcp.run(transport="stdio")
