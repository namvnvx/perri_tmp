from langchain_core.tools import StructuredTool

from configs.supabase_configs import init_vectordb
from utils.agent_output_formater import docs2json

manual_vectordb = init_vectordb("manual")

manual_retriever = (
    manual_vectordb.as_retriever(
        search_type = "similarity",
        search_kwargs = {
            "k": 5,
            "filter": {}
        }
    )
)

async def manual_retrival(query : str):
    answer = await manual_retriever.ainvoke({"query": query})
    return docs2json(answer)

manual_tool = StructuredTool.from_function(
    func = manual_retrival,
    coroutine = manual_retrival,
    name = "retrieve_ManualQA",
    description = "Tool hỗ trợ hỏi đáp về các câu hỏi liên quan kỹ thuật, cách sử dụng, truy cập, hướng dẫn. Tài liệu liên quan là về 'Hướng dẫn trong Doanh nghiệp' và các câu hỏi sẽ mang tính đặc thù về doanh nghiệp.",
)