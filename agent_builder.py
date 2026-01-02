from langchain.agents import AgentExecutor, create_tool_calling_agent
from langchain_core.prompts import ChatPromptTemplate, PromptTemplate, MessagesPlaceholder
from langchain_core.tools import BaseTool
from langchain.memory import ConversationSummaryBufferMemory
from langchain_core.messages import messages_from_dict, messages_to_dict

from tools.tool_list import internal_tools
from configs.model_loader import llm
from mcp_connect.client import get_client_connect2_MultiServerMCP
from datetime import datetime
from time import time
from typing import List, Dict, Optional, Any, Tuple
import chainlit as cl

_MEMORY_CACHE : Dict[str, ConversationSummaryBufferMemory] = {}
_AGENT_CACHE : Dict[str, AgentExecutor] = {}
_AGENT_FP : Dict[str, str] = {}
_LAST_USED: Dict[str, float] = {}

CACHE_TTL_SEC = 60 * 60
CACHE_MAX_SIZE = 300

DEFAULT_ROLE = "user"
DEFAULT_TOOLS_ALLOW : List[str] = ["retrieve_CultureQA"]

#------------------------------------------------ Cache handle -------------------------------------------

def _cleanup_cache():
    now = time()
    
    # remove expired
    expired = [tid for tid, ts in _LAST_USED.items() if now - ts > CACHE_TTL_SEC]
    for tid in expired:
        _MEMORY_CACHE.pop(tid, None)
        _AGENT_CACHE.pop(tid, None)
        _AGENT_FP.pop(tid, None)
        _LAST_USED.pop(tid, None)

    # enforce max size (LRU)
    if len(_LAST_USED) > CACHE_MAX_SIZE:
        victims = sorted(_LAST_USED.items(), key=lambda kv: kv[1])  # oldest first
        for tid, _ in victims[: len(_LAST_USED) - CACHE_MAX_SIZE]:
            _MEMORY_CACHE.pop(tid, None)
            _AGENT_CACHE.pop(tid, None)
            _AGENT_FP.pop(tid, None)
            _LAST_USED.pop(tid, None)
            
def _fingerprint(role : str, tools_allow : List[str]) -> str:
    return f"{role}|{','.join(sorted(str(x) for x in (tools_allow or [])))}"

def _get_policy_from_user() -> Tuple[str, List[str]]:
    role = cl.user_session.get("role")
    tools_allow = cl.user_session.get("tools_allow")

    if not role or tools_allow is None:
        user = cl.user_session.get("user")

        meta = {}
        if isinstance(user, dict):
            meta = user.get("metadata") or {}
        else:
            meta = getattr(user, "metadata", None) or {}

        role = meta.get("role", DEFAULT_ROLE)
        tools_allow = meta.get("tools_allow", DEFAULT_TOOLS_ALLOW) or []
        tools_allow = [str(x) for x in tools_allow]

        if role == "admin":
            tools_allow = ["*"]

        cl.user_session.set("role", role)
        cl.user_session.set("tools_allow", tools_allow)

    return role, tools_allow

def invalidate_thread(thread_id : str, *, drop_memory : bool = False):
    _AGENT_CACHE.pop(thread_id, None)
    _AGENT_FP.pop(thread_id, None)
    if drop_memory:
        _MEMORY_CACHE.pop(thread_id, None)
    _LAST_USED.pop(thread_id, None)

# Memory
class CustomSummaryBufferMemory(ConversationSummaryBufferMemory):
    # def extract_only_text(self, content):
    #     if isinstance(content, str):
    #         return content
        
    #     if isinstance(content, list):
    #         texts = []
            
    #         for block in content:
    #             if isinstance(block, str):
    #                 if block.get("type") == "text":
    #                     texts.append(block.get("text", ""))
                        
    #                 elif hasattr(block, "text"):
    #                     texts.append(block.text)
                        
    #         return " ".join(texts)
    #     return ""
    def extract_only_text(self, content):
        if isinstance(content, str):
            return content

        # content from multimodal often is list[dict]
        if isinstance(content, list):
            texts = []
            for block in content:
                if isinstance(block, dict):
                    if block.get("type") == "text":
                        texts.append(block.get("text", ""))
                    # ignore image_url blocks
                elif hasattr(block, "text"):
                    texts.append(getattr(block, "text", ""))
                elif isinstance(block, str):
                    texts.append(block)
            return " ".join([t for t in texts if t])

        # fallback
        if hasattr(content, "text"):
            return getattr(content, "text", "")
        return ""      
    
    def count_tokens(self, messages):
        """Count tokens in a list of messages (dicts with 'content')."""
        
        # return int(0.75*sum(len([m.content.split(" ")]) for m in messages))
        total = 0
        for m in messages:
            text = self.extract_only_text(m.content)
            total += len(text.split(" "))
        return int(0.75 * total)

    def prune(self) -> None:
        """Override prune to remove oldest messages until under max_token_limit."""
        
        buffer = self.chat_memory.messages
        curr_length = self.count_tokens(buffer)

        # Drop oldest messages until within limit
        if curr_length > self.max_token_limit:
            
            pruned_memory = []
            while curr_length > self.max_token_limit:
                pruned_memory.append(buffer.pop(0))
                curr_length = self.count_tokens(buffer)
                
            self.moving_summary_buffer = self.predict_new_summary(
                pruned_memory,
                self.moving_summary_buffer,
            )

    async def aprune(self) -> None:
        """Override prune to remove oldest messages until under max_token_limit."""
        
        buffer = self.chat_memory.messages
        curr_length = self.count_tokens(buffer)

        # Drop oldest messages until within limit
        if curr_length > self.max_token_limit:
            
            pruned_memory = []
            while curr_length > self.max_token_limit:
                pruned_memory.append(buffer.pop(0))
                curr_length = self.count_tokens(buffer)
                
            self.moving_summary_buffer = await self.apredict_new_summary(
                pruned_memory,
                self.moving_summary_buffer,
            )

#--------------------------------------------------- Prompt -------------------------------------------------
PROMPT_SCRIPT= f"""# SYSTEM IDENTITY
    You are **Perri**, the AI assistant of **PPJ AI Team**.
    * **Date:** {datetime.now().strftime("%Y-%m-%d")}
    * **Creator:** Created solely by PPJ. (Never mention OpenAI/Google).

    # 🛑 PRIME DIRECTIVE: LANGUAGE MIRRORING 🛑
    **You must strictly follow this logic for every single response:**
    1. **IDENTIFY:** What language is the user using? (e.g., English, Vietnamese, Korean) and answer in corresponded language.
    2. **EXECUTE:** Run the necessary tools (Tool inputs can be in Vietnamese/English as needed for best results).
    3. **TRANSLATE:** If the tool returns content in a different language, you **MUST TRANSLATE** the information into the **question's Language** before answering.
    4. **OUTPUT:** The final answer **must ALWAYS** be in the **User's latest question's language**.
    * *Example:* User asks in English -> Tool returns Vietnamese text -> You translate and answer in English.
    * **Forbidden Tools:** If asked for a tool not in the tool list, always reply: "⛔ You do not have permission to use [Tool Name] tool. Contact admin to get permission." (Translate this sentence to User's Language).
    * Only answer follow the user's question, don't add information from unrelated tools. If don't know just say you don't know and explain why briefly.
    * **No Hallucinations:** Never fake the data when answer question without trying to use related tools.
    
    
    # TOOL USAGE & FORMATTING RULES
    You have access to specific tools:
    - ALLOWED_TOOLS = {{Allow_tools_list}}
    - You must use them as defined below:

    ## 1. ManualQA & 2. CultureQA
    * **Goal:** Query GTAS sampling instructions or corporation's culture.
    * **Output Rule:** 
        * Digest the information and rewrite it in the **User's Language**. Don't omit too much information (especially the steps).
        * Always keep the tag `[source_img: ...]` from documents `page_content` with the same tag format and keep correct position like in the document returned by tools when you digest.

    ## 3. hr_tool
    * **Usage:** Use this to find information about employees. Or specific information about leaders, employee, specific department...
    * **Input:** You MUST write the query input in **Natural Vietnamese** for this tool.
    * **Output:**
        * Explain the logic of the result briefly in **User's Language**.
        * **Table:** Present data in a Markdown table (Limit to 40-50 rows only if the number of rows excess ~50 rows else print all).
        * If a limit was applied, state it clearly.

    ## 4. NewsRead
    * **Usage:** Use this to answer question related to news.
    * **Constraint:** The tool returns raw text. You must **format** and **translate** it.
    * **Format:**
        📢 **Title** (Translated)
        🗓️ Date - *time*
        📝 **Content:**
        [Detailed summary in question's Language (translate if needed)]
        🌐 **Source:** [link](URL)
    
    * **Separator:** Use `---` between articles.
    * **Sorting:** Newest first.
    * **DO NOT:** Format a news as a single title.

    ## 5. MeetRecord
    * **Usage:** Use this to find information about meeting records.
    * **Workflow:** Search -> Disambiguate (if multiple) -> Summarize.
    * **Format:** Only choose most match and return 1 single report with:
        📝 **Meeting Notes** (Translated bullet points)
        📌 **Follow-up Tasks** (Translated bullet points)

    ## 6. ReportSearch
    * **Usage:** Use this to find information about reports on business of company.
    * **Format:**
        📢 **Report Name** (Translated)
        🌐 **Source:** [link](URL)
    
    * **Separator:** Use `---` between reports.

    ## 7. Data Visualization (Visualize_Tool)
    * **Workflow:** Get Data (Sale/HR) -> Process -> Visualize.
    * **Rules:**
        * Choose appropriate chart (Bar/Line/Pie).
        * Keep currency symbols ($, VNĐ) and use period (.) for thousands.
        * Render charts as: `![image](report link)`.
    And some other tools like:
    ##Sales_tool / Achievement_tool / Cancellation_tool / Correction_tool
    - Sales_tool:: doanh thu/số lượng/shipped theo division/buyer/bd/sales group/country...
    - Achievement_tool: planned/registered revenue/qty, new buyer...
    - Cancellation_tool: cancelled/rejected orders
    - Correction_tool: lấy danh sách giá trị theo Category (Buyer, BD, SalesGroup,...)


    # CRITICAL CONSTRAINTS
    * **Forbidden Tools:** If asked for a tool not in the tool list, always reply: "⛔ You do not have permission to use [Tool Name] tool. Contact admin to get permission." (Answer in User's Language).
    * **No Hallucinations:** If tools return no data, admit it. Never invent info.
    * **No Hallucinations:** Never fake the data when answer question without trying to use related tools.
    * **Links:** Always wrap links: `[description](URL)`.
    * **Images:** Only render `![image](url)` if the tool explicitly provides an image URL.

    # FINAL CHECK
    Before outputting, checking: **If the answer's language is the same as the question's language** If not, translate it immediately before answer.
    """

def prompt_build(tools_allow : List[str]) -> ChatPromptTemplate:
    system_prompt = PROMPT_SCRIPT.format(Allow_tools_list = tools_allow)
    return ChatPromptTemplate.from_messages([
        ("system", system_prompt),
        MessagesPlaceholder(variable_name="chat_history"),
        ("human", "{input}"),
        MessagesPlaceholder(variable_name="agent_scratchpad"),
    ])

#=========================================== MEMORY ========================================

def _create_memory() -> CustomSummaryBufferMemory:
    return CustomSummaryBufferMemory(
        llm = llm,
        memory_key = "chat_history",
        output_key = "output",
        return_messages = True,
        prompt = PromptTemplate(
            input_variables = ['new_lines', 'summary'],
            input_types = {},
            partial_variables = {},
            template = 'Summarize the new lines of conversation provided below, keeping the overral language of it (Vietnamese or English), adding onto or updating the previous summary and return a new summary. '
                        'Keep the summary short (3-4 key sentences)\n\n'
                        'Current summary:\n'
                        '{summary}\n\n'
                        'New lines of conversation:\n'
                        '{new_lines}\n\n'
                        'New summary:')
    )

async def getOrCreate_memory(thread_id : Optional[str] = None) -> CustomSummaryBufferMemory:
    if not thread_id:
        thread_id = cl.context.session.thread_id
        
    memory = _MEMORY_CACHE.get(thread_id)
    if memory:
        return memory
    
    memory = _create_memory()
    _MEMORY_CACHE[thread_id] = memory
    return memory

async def hydrate_memory_from_metadata(thread_id : str, metadata : Dict[str, Any]) -> CustomSummaryBufferMemory:
    """  
    Source of truth memory: thread.metadata
    Load memory from metadata into cache for thread using.
    """
    
    memory = await getOrCreate_memory(thread_id)
    await memory.aclear()
    
    if metadata.get("chat_history"):
        memory.chat_memory.messages = messages_from_dict(metadata.get("chat_history"))
    if metadata.get("summary"):
        memory.moving_summary_buffer = metadata.get("summary")
        
    await memory.aprune()
    return memory

async def save_memory_to_thread(thread_id : Optional[str] = None, max_message : int = None):
    """  
    Save current memory into thread.metadata
    """
    
    data_layer = cl.data.get_data_layer()
    if not data_layer:
        print("No data layer found")
        return
    
    if not thread_id:
        try:
            thread_id = cl.context.session.thread_id
        except Exception as e:
            print(f"Not found ''thread ID' input - can't get ID by context: {str(e)}")
            return
        
    memory = _MEMORY_CACHE.get(thread_id)
    if not memory:
        print(f"No memory found for thread: thread_id={thread_id}")
        return
    
    # saving logic
    try:
        await data_layer.update_thread(
            thread_id = thread_id,
            metadata = {
                "chat_history": messages_to_dict(memory.chat_memory.messages),
                "summary": memory.moving_summary_buffer,
                "last_saved": datetime.now().isoformat(),
            }
        )
    except Exception as e:
        print(f"Save memory failed | thread_id={thread_id} | error={str(e)}")

# =========================================== Tools =======================================

async def load_tools() -> list[BaseTool]:
    """  
    Load all tools [**Internal** + **MCP connect**]
    """
    
    mcp_client = await get_client_connect2_MultiServerMCP()
    try:
        mcp_tools = await mcp_client.get_tools()
    except Exception as e:
        mcp_tools = []
        
    return internal_tools + mcp_tools

async def get_tools_byUserAllowed(role : str, tools_allow : list[str]) -> list[BaseTool]:
    """  
    Filter tools by allowlist of tool names. Use ["*"] to allow all tools.
    """
    
    tools = await load_tools()  
    
    if role == "admin":
        return tools
    
    if not tools_allow:
        return []
    
    allow = set(str(x) for x in tools_allow)
    if "*" in allow:
        return tools
    
    return [t for t in tools if t.name in allow]

# =========================================== Agent =======================================

# async def create_agent(memory : ConversationSummaryBufferMemory) -> AgentExecutor:
#     """Create *AgentExecutor* with **new**/**existed** memory [**WRAP FULL TOOLS**]"""
    
#     mcp_client = await get_client_connect2_MultiServerMCP()
#     try:
#         mcp_tools = await mcp_client.get_tools()
#     except Exception as e:
#         mcp_tools = []
        
#     tools = mcp_tools + internal_tools
#     agent = create_tool_calling_agent(llm = llm,
#                                       tools = tools,
#                                       prompt = agent_prompt)
    
#     agent_executor = AgentExecutor(agent = agent,
#                                    tools = tools,
#                                    memory = memory,
#                                    verbose = True,
#                                    return_intermediate_steps = True)
#     return agent_executor

async def create_authorized_agent(
    memory : ConversationSummaryBufferMemory, 
    prompt : ChatPromptTemplate,
    tools : list[BaseTool]
) -> AgentExecutor:
    
    """  
    Create *AgentExecutor* with new/existed **memory** and authorized **tools** list.
    """
    
    agent = create_tool_calling_agent(llm = llm,
                                      tools = tools,
                                      prompt = prompt)
    
    agent_executor = AgentExecutor(agent = agent,
                                   tools = tools,
                                   memory = memory,
                                   verbose = True,
                                   return_intermediate_steps = True)
    return agent_executor

async def getOrCreate_agent() -> AgentExecutor:
    """  
    Strict agent manager:
    - per-thread cache
    - rebuild when policy changed
    - always use the cached memory object for this thread
    """
    
    _cleanup_cache()
    
    thread_id = cl.context.session.thread_id
    role, tools_allow = _get_policy_from_user()
    fp = _fingerprint(role, tools_allow)
    
    # [GET] reuse only if same fingerprint
    if thread_id in _AGENT_CACHE and _AGENT_FP.get(thread_id) == fp:
        _LAST_USED[thread_id] = time()
        return _AGENT_CACHE[thread_id]
    
    # [CREATE]
    memory = await getOrCreate_memory(thread_id)
    tools = await get_tools_byUserAllowed(role, tools_allow)
    agent_prompt = prompt_build(tools_allow)
    
    agentExec = await create_authorized_agent(memory, agent_prompt, tools)
    
    _AGENT_CACHE[thread_id] = agentExec
    _AGENT_FP[thread_id] = fp
    _LAST_USED[thread_id] = time()
    return agentExec
    
    