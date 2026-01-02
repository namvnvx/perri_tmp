from langchain_core.tools import StructuredTool

from configs.supabase_configs import init_vectordb
from utils.agent_output_formater import docs2json

meeting_vectordb = init_vectordb("meeting")

meeting_retriever = (
    meeting_vectordb.as_retriever(
        search_type = "similarity",
        search_kwargs = {
            "k": 10,
            "filter": {}
        }
    )
)

### func
async def meeting_retrival(query : str):
    "Use this tool to find information about meetings in the company"
    answer = await meeting_retriever.ainvoke({"query": query})
    return docs2json(answer)

### tool
meeting_record = StructuredTool.from_function(
    func = meeting_retrival,
    coroutine = meeting_retrival,
    name = "MeetRecord",
    description = "Công cụ hỗ trợ tìm kiếm tài liệu biên bản liên quan đến các cuộc họp trong công ty. Tìm kiếm dựa trên tên cuộc hợp (có thể mơ hồ) hoặc ngày họp."
)