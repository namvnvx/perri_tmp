from langchain_core.tools import StructuredTool

from configs.supabase_configs import init_vectordb
from utils.agent_output_formater import docs2json

report_vectordb = init_vectordb("report")

report_retriever = report_vectordb.as_retriever(
    search_type="similarity",
    search_kwargs={
        "k": 7,
        "filter": {}
    }
)

async def report_retrival(query : str):
    answer = await report_retriever.ainvoke({"query": query})
    return docs2json(answer)

report_search = StructuredTool.from_function(
    func = report_retrival,
    coroutine = report_retrival,
    name = "ReportSearch",
    description = "Use this tool to search for business report information (sales, finance, production capability,...)."
)