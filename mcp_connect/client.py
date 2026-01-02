from langchain_mcp_adapters.client import MultiServerMCPClient

MCP_SERVERS = {
    "RemoteServer1": {
        "transport": "streamable_http",
        "url" : "https://n8n.ppj-international.com/mcp/Sale-report"
    },
}

async def get_client_connect2_MultiServerMCP(servers : dict = MCP_SERVERS) -> MultiServerMCPClient:
    """ 
    **servers**: dictionary about setting with multi servers\n
    {
        sv_1: {"transport": ..., "url": ...},
        ...
        sv_N: {"transport": ..., "url": ...}
    }
    """
    if not servers:
        raise ValueError("No servers-setting provided.")
    
    client = MultiServerMCPClient(servers)
    return client

## Init