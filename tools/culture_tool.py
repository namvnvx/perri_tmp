from langchain_core.tools import StructuredTool

from configs.supabase_configs import init_vectordb
from utils.agent_output_formater import docs2json

culture_vectordb = init_vectordb("culture")

culture_retriever = (
    culture_vectordb.as_retriever(
        search_type = "similarity",
        search_kwargs = {
            "k": 5,
            "filter": {}
        }
    )
)

async def culture_retrival(query : str):
    answer = await culture_retriever.ainvoke({"query": query})
    return docs2json(answer)

culture_tool = StructuredTool.from_function(
    func = culture_retrival,
    coroutine = culture_retrival,
    name = "retrieve_CultureQA",
    description = "Công cụ (tool) hỗ trợ trả lời các câu hỏi liên quan đến các tài liệu văn hóa của công ty PPJ Group (bao gồm đạo đức nghề nghiệp, cơ cấu tổ chức của công ty, văn hóa ứng xử, văn hóa hành vi...)"
)