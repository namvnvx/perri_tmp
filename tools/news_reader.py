from langchain_core.tools import StructuredTool
from langchain_core.prompts import PromptTemplate
from langchain.output_parsers import PydanticOutputParser
from pydantic import BaseModel, Field
from typing import Optional, List

from configs.model_loader import llm
from configs.supabase_configs import init_vectordb, supabase_client
from utils.time_handler import now
from utils.agent_output_formater import docs2json

# gen filter dict
class FilterSchema(BaseModel):
    updated_dates: Optional[List[str]] = Field(default_factory=list, description="Danh sách ngày cần filter, yyyy-MM-dd UTC+7")
    topic : Optional[List[str]] = Field(default_factory=list, description="Danh sách chủ đề")
    
parser = PydanticOutputParser(pydantic_object = FilterSchema)

VALID_TOPICS = [
    "Chính trị", "Kinh tế", "Tài chính", "Xã hội", "Thời sự", "Thế giới",
    "Thể thao", "Giải trí", "Văn hóa", "Giáo dục", "Công nghệ", "Pháp luật",
    "Sức khỏe", "Môi trường", "Du lịch", "Khoa học", "Thời tiết",
    "Đời sống", "Giao thông"
]

filter_prompt = PromptTemplate(
    template=f"""
    Thời điểm hiện tại là **{now}** theo múi giờ UTC+7.

    Từ câu hỏi của người dùng: "{{query}}"

    Bạn cần trích xuất thông tin để filter bài viết, gồm:
    1. **updated_dates**: danh sách ngày liên quan (yyyy-MM-dd) từ quá khứ đến hiện tại.
        - Nếu không có thông tin về ngày → để rỗng.
    2. **topic**: tối thiểu 1, tối đa 4 thuộc danh sách sau
        {VALID_TOPICS}
        - Nếu không rõ → để danh sách rỗng.
    3. Nếu người dùng không ĐỀ CẬP đến thời gian thì trả về danh sách rỗng cho **updated_dates**, tương tự với **topic**.

    Quy tắc:
    - Mốc hiện tại tương ứng với thời gian mới nhất (**to**) = {now}.
    - Nếu người dùng nói "2 ngày trước", "tuần trước", tính từ **from** → **to**.
    - update_dates = tất cả ngày từ **from** đến **to**, định dạng yyyy-MM-dd.
    - main_topic = chỉ 1 giá trị hoặc None.

    Trả về JSON theo schema: {{format_instructions}}
    """
    ,
    input_variables=["query"],
    partial_variables={"format_instructions": parser.get_format_instructions()}
)

### Init
chain = filter_prompt|llm|parser
news_vectordb = init_vectordb("news")

async def check_exist_data(filter : dict) -> bool:
    query = supabase_client.table("news_documents").select("id", count="exact")
    
    for key, cond in filter.items():
        if "eq" in cond:
            query = query.eq(f"metadata->>{key}", cond["eq"])
        elif "in" in cond:
            query = query.in_(f"metadata->>{key}", cond["in"])
            
    resp = query.execute()
    return resp.count > 0 and resp.count is not None

async def setup_retriever_with_filter(filter_result : FilterSchema):
    filter_dict = {}
    
    if filter_result.updated_dates:
        filter_dict["updated_date"] = {"in": filter_result.updated_dates}
    
    if filter_result.topic:
        filter_dict["topic"] = {"in": filter_result.topic}
        
    # check data-exist after filtering
    after_filter = await check_exist_data(filter_dict)
    if not after_filter:
        filter_dict = {}
        
    return news_vectordb.as_retriever(
        search_type = "similarity",
        search_kwargs = {
            "k": 5,
            "filter": filter_dict
        }
    )

async def agenerate_filter(query : str) -> FilterSchema:
    result = await chain.ainvoke({"query": query})
    return result

def generate_filter(query : str) -> FilterSchema:
    result = chain.invoke({"query": query})
    return result

### Final handle function   
async def news_retrival(query : str):
    "Use this tool to query the Internet news by datetime, topic and amount of news"
    news_filter = await agenerate_filter(query)
    print("***\n", news_filter, "\n***")
    
    # get retriever after get the query-filter
    news_retriever = await setup_retriever_with_filter(news_filter)
    
    # get answer
    answer = await news_retriever.ainvoke({"query": query})
    
    # convert format b4 show to user
    return docs2json(answer)

### tool
news_tool = StructuredTool.from_function(
    func = news_retrival,
    coroutine = news_retrival,
    name = "NewsRead",
    description = "Sử dụng công cụ này để truy vấn tin tức, thời sự. Có thể lọc bằng chủ đề (main_topic) / ngày cập nhật (updated_date). Trả về dữ liệu đầy đủ."
)


### test example filter dictionary
# async def test_news_retrival(query : str):
#     filter_result = FilterSchema(updated_dates=["2025-10-03"], topic="Thời sự")
#     news_retriever = await setup_retriever_with_filter(filter_result)
    
#     answer = await news_retriever.ainvoke({"query": query})
#     jsonstd_answer = docs2json(answer)
#     return jsonstd_answer
