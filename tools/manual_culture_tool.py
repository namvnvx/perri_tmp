# from backend.setup.supabase_setup import text_db
# from langchain_core.tools import tool

# def change_retriever_model(doc_type: str):
#     return text_db.as_retriever(search_kwargs={"k": 7, "filter": {"doc_type": doc_type}})

# @tool
# async def manual_retrieve(query: str):
#     "Use this tool to answer question related to GTAS manual documents"
#     retriever = change_retriever_model("manual")
#     result = await retriever.aget_relevant_documents(query=query)
#     return result
# @tool
# async def culture_retrieve(query: str):
#     "Use this tool to answer question related to PPJ Group company's cultural documents or question about work ethic, leadership, company cultural codes..."
#     retriever = change_retriever_model("culture")
#     result = await retriever.aget_relevant_documents(query=query)
#     return result