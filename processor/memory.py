from langchain.memory import ConversationSummaryBufferMemory
from langchain_core.prompts import PromptTemplate
from langchain_core.messages import message_to_dict, messages_from_dict
from typing import Dict, Optional, Any
from datetime import datetime
import chainlit as cl

from configs.model_loader import llm

#==================================================== Custom MemoryBase ====================================================
class CustomMemory(ConversationSummaryBufferMemory):
    """ 
    Custom **ConversationSummaryBufferMemory** to add aprune method.
    """
    
    def extract_text_only(self, content):
        """Extract only **text** from multimodal content."""
        
        if isinstance(content, str):
            return content

        if isinstance(content, list):
            texts = []
            for block in content:
                if isinstance(block, dict):
                    if block.get("type") == "text":
                        texts.append(block.get("text", ""))
                elif hasattr(block, "text"):
                    texts.append(getattr(block, "text", ""))
                elif isinstance(block, str):
                    texts.append(block)
            return " ".join([t for t in texts if t])

        if hasattr(content, "text"):
            return getattr(content, "text", "")
        return ""
    
    def count_tokens(self, messages) -> int:
        """Count tokens in text using the LLM's tokenizer."""
        
        total = 0
        for msg in messages:
            text = self.extract_text_only(msg.content)
            total += len(text.split(" "))
        return int(total * 0.75)
    
    def prune(self):
        """Prune memory if exceeds **max_token_limit**."""
        
        buffer = self.chat_memory.messages
        curr_len = self.count_tokens(buffer)
        
        if curr_len > self.max_token_limit:
            pruned_memory = []
            
            while buffer and curr_len > self.max_token_limit:
                pruned_memory.append(buffer.pop(0))
                curr_len = self.count_tokens(buffer)
            
            self.moving_summary_buffer = self.predict_new_summary(pruned_memory, self.moving_summary_buffer)
    
    async def aprune(self):
        """Async prune memory if exceeds **max_token_limit**."""
        
        buffer = self.chat_memory.messages
        curr_len = self.count_tokens(buffer)
        
        if curr_len > self.max_token_limit:
            apruned_memory = []
            
            while buffer and curr_len > self.max_token_limit:
                apruned_memory.append(buffer.pop(0))
                curr_len = self.count_tokens(buffer)
            
            self.moving_summary_buffer = await self.apredict_new_summary(apruned_memory, self.moving_summary_buffer)
        
#==================================================== Init Cache ====================================================

_MEMORY_CACHE: Dict[str, CustomMemory] = {}

#==================================================== Functions ====================================================

def check_thread_id(thread_id: Optional[str] = None) -> str:
    """Check and get **thread_id** from session if not provided."""
    
    if not thread_id:
        try:
            thread_id = cl.context.session.thread_id
        except Exception:
            raise RuntimeError("No thread_id in session")
    return thread_id

# create new memory
def _create_memory() -> CustomMemory:
    """Create a new Customized **ConversationSummaryBufferMemory**."""
    
    return CustomMemory(
        llm = llm,
        memory_key = "chat_history",
        output_key = "output",
        return_messages = True,
        prompt = PromptTemplate(
            input_variables = ["new_lines", "summary"],
            input_types = {},
            partial_variables = {},
            template=(
                "Summarize the new lines of conversation provided below, keeping the overral language of it (Vietnamese or English), adding onto or updating the previous summary and return a new summary. "
                "Keep the summary short (3-4 key sentences)\n\n"
                "Current summary:\n"
                "{summary}\n\n"
                "New lines of conversation:\n"
                "{new_lines}\n\n"
                "New summary:"
            ),
        )
    )
    
# get -> from cache | create -> cached : Memory
async def getOrCreate_memory(thread_id: Optional[str] = None) -> CustomMemory:
    """**Memory**:
    - *GET*: from cache if exists.
    - *CREATE*: new and cache it if not exists.
    """
    
    thread_id = check_thread_id(thread_id)
        
    # get
    memory = _MEMORY_CACHE.get(thread_id)
    if memory:
        return memory
    
    # create
    memory = _create_memory()
    _MEMORY_CACHE[thread_id] = memory
    
    return memory
        
    
# contact with database
## saving
async def save_memory(thread_id: Optional[str] = None, max_messages: int = None) -> None:
    """Save **Memory** to database - threads.metadata"""
    
    dl = cl.data.get_data_layer()
    if not dl:
        print("No data layer configured.")
        
    thread_id = check_thread_id(thread_id)
    
    # get current memory of thread (get if in ram - sesion)
    memory = await getOrCreate_memory(thread_id)
    
    # save to db (metadata)
    try:
        dl.update_thread(
            thread_id = thread_id,
            metadata = {
                "chat_history": message_to_dict(memory.chat_memory.messages),
                "summary": memory.moving_summary_buffer,
                "last_saved": datetime.now().isoformat(),
            }
        )
    except Exception as e:
        print(f"Error saving memory to thread {thread_id}: {e}")
        
## reloading | hydrating 
async def hydrate_memory(thread_id: Optional[str] = None, metadata: Dict[str, Any] = None) -> CustomMemory:
    """Hydrate **Memory** from database - threads.metadata
    (Only use in Resume chat.)
    """
    
    thread_id = check_thread_id(thread_id)
    
    # get memory of thread (get: if in ram - sesison | create: load from db)
    memory = await getOrCreate_memory(thread_id)
    await memory.aclear()
    
    # hydrate from metadata
    if metadata:
        chat_history = metadata.get("chat_history", [])
        summary = metadata.get("summary", "")
        
        if chat_history:
            memory.chat_memory.messages = messages_from_dict(chat_history)
            
        if summary:
            memory.moving_summary_buffer = summary
            
    return memory