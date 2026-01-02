# #------------------------------------------------ Package imports ------------------------------------------------#
# from time import time
# import asyncio
# import hashlib
# import json
# from typing import List, Optional, Any, Dict, Set
# from langchain_core.tools import BaseTool
# from collections import OrderedDict
# from dataclasses import dataclass

# from tools.tool_list import internal_tools
# from mcp_connect.client import get_client_connect2_MultiServerMCP

# #------------------------------------------------- Defined / Cache -------------------------------------------------------
# # 1. Define
# ROUTE_TOOL_BUNDLE: Dict[str, List[str]] = {
#     "culture": ["retrieve_CultureQA"],
#     "manual": ["retrieve_ManualQA"],
#     "hr": ["HR_QA"],
#     "news": ["NewsRead"],
#     "meet": ["MeetRecord"],
#     "report": ["ReportSearch"],
#     "sales": ["Sales_tool", "Achievement_tool", "Cancellation_tool", "Correction_tool", "Visualize_tool"],
#     "mail": ["Mailing_tool"],
#     "general": [],
# }

# DEFAULT_TOOLS_ALLOWED : List[str] = ["retrieve_CultureQA"]
# DEFAULT_ROLE : str = "user"

# # 2. Cache
# ##-- tool
# _TOOLS_REGISTRY: Dict[str, BaseTool] = {}
# _TOOLS_SCHEMA_HASH: Dict[str, str] = {}
# _TOOLS_REGISTRY_READY: asyncio.Event = asyncio.Event()
# _TOOLS_REGISTRY_LOCK: asyncio.Lock = asyncio.Lock()

# _TOOLS_LAST_LOAD_TS: float = 0.0
# _TOOLS_REFRESH_TTL_SEC: float = 60 * 60 * 12

# ##-- executor
# @dataclass
# class CacheEntry:
#     value: object
#     expired_at: float
    
# _EXECUTOR_CACHE: "OrderedDict[str, CacheEntry]" = OrderedDict()
# _EXECUTOR_CACHE_LOCK: asyncio.Lock = asyncio.Lock()
# _EXECUTOR_CACHE_MAX = 512
# _EXECUTOR_CACHE_TTL = 60 * 60 

# #----------------------------------------------- Tools ---------------------------------------------------#
# async def getTools():
#     """Get list of available tools for runtime use."""
    
#     mcp_client = await get_client_connect2_MultiServerMCP()
#     try:
#         mcp_tools = await mcp_client.get_tools()
#     except Exception:
#         mcp_tools = []
        
#     return internal_tools + mcp_tools

# def _hash_text(text: str) -> str:
#     return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]

# def _tools_schema_fp(tool: BaseTool) -> str:
#     """ 
#     Make fingerprint for tool schema to invalidate "executor cache" when schema changes.
#     - Prefer tool.args_scheme : if available
#     - Fallback : tool.name+description
#     """
#     payload = {
#         "name": getattr(tool, "name", ""),
#         "description": getattr(tool, "description", "")
#     }
    
#     args_schema = getattr(tool, "args_schema", None)
#     if args_schema is not None:
#         try:
#             payload["args_schema"] = args_schema.model_json_schema()
#         except Exception:
#             payload["args_schema"] = str(args_schema)
    
#     text = json.dumps(payload, sort_keys=True, ensure_ascii=False)
#     return _hash_text(text) 

# async def init_tools_registry_once(force_reload: bool = False) -> None:
#     """Load tools once (or reload if forced/expired)."""
    
#     global _TOOLS_LAST_LOAD_TS
#     now = time()
    
#     if _TOOLS_REGISTRY_READY.is_set() and not force_reload:
#         if (now - _TOOLS_LAST_LOAD_TS) < _TOOLS_REFRESH_TTL_SEC:
#             return
        
#     async with _TOOLS_REGISTRY_LOCK:
#         now = time()
#         if _TOOLS_REGISTRY_READY.is_set() and not force_reload:
#             if (now - _TOOLS_LAST_LOAD_TS) < _TOOLS_REFRESH_TTL_SEC:
#                 return
            
#         tools = await getTools()
        
#         new_registry: Dict[str, BaseTool] = {}
#         new_hashes: Dict[str, str] = {}

#         for t in tools:
#             name = getattr(t, "name", None)
#             if not name:
#                 continue
#             new_registry[name] = t
#             new_hashes[name] = _tools_schema_fp(t)

#         _TOOLS_REGISTRY.clear()
#         _TOOLS_REGISTRY.update(new_registry)
#         _TOOLS_SCHEMA_HASH.clear()
#         _TOOLS_SCHEMA_HASH.update(new_hashes)

#         _TOOLS_LAST_LOAD_TS = time()
#         _TOOLS_REGISTRY_READY.set()
    
# async def wait_tools_ready() -> None:
    
#     if not _TOOLS_REGISTRY_READY.is_set():
#         await init_tools_registry_once()
#     await _TOOLS_REGISTRY_READY.wait()
    
# def resolve_route_tools(route: str, tools_allow: Set[str]) -> List[str]:
#     route_tools = ROUTE_TOOL_BUNDLE.get(route, [])
#     return [t for t in route_tools if t in tools_allow]

# async def get_tools_object(tool_names: List[str]) -> List[BaseTool]:
#     """Lookup actual tool objects from names."""
    
#     await wait_tools_ready()
#     tools: List[BaseTool] = []
    
#     for name in tool_names:
#         t = _TOOLS_REGISTRY.get(name, None)
#         if t is not None:
#             tools.append(t)
#     return tools

# async def get_cached_executor(fingerprint: str) -> Optional[object]:
#     async with _EXECUTOR_CACHE_LOCK:
#         ent = _EXECUTOR_CACHE.get(fingerprint, None)
        
#         if not ent:
#             return None
        
#         if ent.expired_at < time():
#             _EXECUTOR_CACHE.pop(fingerprint, None)
#             return None
        
#         _EXECUTOR_CACHE.move_to_end(fingerprint)
#         return ent.value
    
# async def set_cached_executor(fingerprint: str, executor: object) -> None:
#     async with _EXECUTOR_CACHE_LOCK:
#         _EXECUTOR_CACHE[fingerprint] = CacheEntry(executor, time() + _EXECUTOR_CACHE_TTL)
#         _EXECUTOR_CACHE.move_to_end(fingerprint)
        
#         while len(_EXECUTOR_CACHE) > _EXECUTOR_CACHE_MAX:
#             _EXECUTOR_CACHE.popitem(last = False)
            
# def _executor_fp(route: str, tool_name)
            
# async def getOrBuild_executor(route: str):
#     pass