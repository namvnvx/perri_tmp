from langchain_core.prompts import PromptTemplate
from langchain.output_parsers import PydanticOutputParser
from pydantic import BaseModel, Field
from typing import List
from langchain_core.runnables import RunnablePassthrough


from configs.model_loader import llm

class RCMQuestions(BaseModel):
    questions : List[str] = Field(..., description="Danh sách các câu hỏi đề xuất.")
    
RCM_parser = PydanticOutputParser(pydantic_object = RCMQuestions)


rcm_prompt = PromptTemplate(
    template = f"""
    Bạn là một trợ lý ĐỀ XUẤT câu hỏi mới
    Nhiệm vụ: Phân tích 'Câu trả lời' và đề xuất 2-3 câu hỏi.
    Yêu cầu: Câu hỏi được tạo ra chỉ gồm 15-20 kí tự.
        
    Câu trả lời:
    ------------
    {{answer}}
    ------------
    
    Trả về JSON theo schema:
    {{format_instructions}}
    """,
    input_variables = ["answer"],
    partial_variables = {"format_instructions": RCM_parser.get_format_instructions()}
)

rcm_chain = (
    RunnablePassthrough() 
    | rcm_prompt
    | llm
    | RCM_parser
)

async def generate_rcm_questions(answer : str):
    resp = await rcm_chain.ainvoke({"answer": answer})
    return resp.questions

