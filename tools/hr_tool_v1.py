from __future__ import annotations

import os, asyncpg, re, pandas as pd
from typing import Optional
from pydantic import BaseModel, Field
from dotenv import load_dotenv

from langchain.tools import StructuredTool
from langchain.prompts import (
    ChatPromptTemplate,
    SystemMessagePromptTemplate,
    HumanMessagePromptTemplate,
    MessagesPlaceholder
)
from langchain.agents import create_tool_calling_agent, AgentExecutor

from configs.model_loader import llm
load_dotenv()

#----------------------------------------------- DB setup -----------------------------------------------
pool: Optional[asyncpg.Pool] = None

async def init_pool():
    """Init asyncpg Pool from DSN if not created yet."""
    
    global pool
    
    if pool is None:
        HR_DATABASE = os.getenv("HR_DATABASE")
        pool = await asyncpg.create_pool(
            HR_DATABASE,
            min_size = 1,
            max_size = 20
        )
    return pool

async def fetch_df(query: str, *args) -> pd.DataFrame:
    """Run a read-only query on hr_information table and return a DataFrame."""
    
    await init_pool()
    assert pool is not None
    async with pool.acquire() as conn:
        rows = await conn.fetch(query, *args)
    return pd.DataFrame([dict(r) for r in rows])

#----------------------------------------------- SQL Template -----------------------------------------------
VN_FROM = "àáảãạâầấẩẫậăằắẳẵặèéẻẽẹêềếểễệìíỉĩịòóỏõọôồốổỗộơờớởỡợùúủũụưừứửữựỳýỷỹỵđ" 
VN_TO = "aaaaaaaaaaaaaaaaaeeeeeeeeeeeiiiiiooooooooooooooooouuuuuuuuuuuyyyyyd"

HR_SEARCH_SQL_TEMPLATE = rf""" 
WITH q AS ( 
    SELECT 
        translate(lower($1), '{VN_FROM}', '{VN_TO}') AS qnorm, 
        regexp_split_to_array(translate(lower($1), '{VN_FROM}', '{VN_TO}'), '\s+') AS qtokens, 
        websearch_to_tsquery('simple', translate(lower($1), '{VN_FROM}', '{VN_TO}')) AS tsq 
), 
docs AS ( 
    SELECT 
        h.*, 
        translate( 
            lower( 
                coalesce(h."MaNhanVien", '') || ' ' || 
                coalesce(h."TenNhanVien", '') || ' ' || 
                coalesce(h."CongTy", '') || ' ' || 
                coalesce(h."CompanyShortName", '') || ' ' || 
                coalesce(h."ChiNhanh", '') || ' ' || 
                coalesce(h."NhaMayPhongBan", '') || ' ' || 
                coalesce(h."BoPhan", '') || ' ' || 
                coalesce(h."ChucDanh", '') || ' ' || 
                coalesce(h."ChucVu", '') || ' ' || 
                coalesce(h."HocVan", '') || ' ' || 
                coalesce(h."VanHoa", '') || ' ' || 
                coalesce(h."ChuyenNganh", '') || ' ' || 
                coalesce(h."TruongTotNghiep", '') 
            ), 
            '{VN_FROM}', '{VN_TO}' 
        ) AS dnorm 
    FROM public.hr_information h 
    WHERE h."TrangThai" <> 'Nghỉ việc' 
), 
scored AS ( 
    SELECT 
        d.*, 
        CASE WHEN dnorm LIKE '%' || q.qnorm || '%' THEN 4.0 ELSE 0.0 END AS phrase_score, 
        ( 
            SELECT COALESCE(
                SUM( 
                    CASE WHEN length(t) >= 2 AND dnorm LIKE '%' || t || '%' THEN 1 ELSE 0 END 
                ), 0) 
            FROM unnest(q.qtokens) AS t 
        )::float AS token_score, 
        ts_rank_cd(to_tsvector('simple', dnorm), q.tsq) AS fts_score, 
        ( 
            SELECT COALESCE(
                SUM( 
                    CASE 
                        WHEN translate(lower(d."TenNhanVien"), '{VN_FROM}', '{VN_TO}') LIKE t || '%' THEN 1 
                        WHEN translate(lower(d."CongTy"), '{VN_FROM}', '{VN_TO}') LIKE t || '%' THEN 0.6 
                        WHEN translate(lower(d."BoPhan"), '{VN_FROM}', '{VN_TO}') LIKE t || '%' THEN 0.5 
                        WHEN translate(lower(d."ChiNhanh"), '{VN_FROM}', '{VN_TO}') LIKE t || '%' THEN 0.5 
                        ELSE 0 
                    END 
                ), 0) 
            FROM unnest(q.qtokens) AS t 
        )::float AS prefix_score 
    FROM docs d 
    CROSS JOIN q 
    WHERE 
        to_tsvector('simple', d.dnorm) @@ q.tsq 
        OR d.dnorm LIKE '%' || q.qnorm || '%' 
) 
SELECT 
    "MaNhanVien", "TenNhanVien", "CongTy", "ChiNhanh", "NhaMayPhongBan", "BoPhan", "ChucDanh", 
    "ChucVu", "HocVan", "VanHoa", "ChuyenNganh", "TruongTotNghiep", 
    phrase_score, token_score, fts_score, prefix_score, 
    (fts_score * 0.5 + phrase_score * 0.2 + token_score * 0.15 + prefix_score * 0.15) AS score 
FROM scored 
ORDER BY score DESC 
LIMIT $2; 
"""

#-----------------------------------------SUB Tool Definition / Schema -----------------------------------------------
class HRSearchInput(BaseModel):
    query: str = Field(..., description="Natural language query about PPJ Group's employees or organizational structure (Vietnamese/English, maybe without accents).")
    k: int = Field(50, ge=1, le=200, description="Number of top relevant records to retrieve from the database(1-200).")
    
async def HR_Search(query: str, k: int = 50) -> str:
    """Search info about PPJ Group's employees and organizational structure."""
    
    q = (query or "").strip()
    q = re.sub(r'\s+', ' ', q)
    if len(q) < 2:
        return "Query too short. Please provide more details."
    
    df = await fetch_df(HR_SEARCH_SQL_TEMPLATE, q, k)
    if df.empty:
        return f"No results found for query: '{q}'"
    
    return f"Query '{q}'\n\n{df.to_markdown(index=False)}"

HR_Search_tool = StructuredTool.from_function(
    func = HR_Search,
    coroutine = HR_Search,
    name = "HR_Search",
    description = (
        "Search PPJ HR database by natural language query and return top-K most relevant employees." 
        "Accents-insensitive search supported, always excludes TrangThai='Nghỉ việc'."
    ),
    args_schema = HRSearchInput,
)

#----------------------------------------- Main Tool Definition -----------------------------------------------
HR_PROMPT_SCRIPT = """
Bạn là trợ lý HR của PPJ Group. 

Mục tiêu: nhận câu hỏi tự nhiên của người dùng và luôn gọi tool HR_search để trả về TOP-K kết quả liên quan nhất. 

Quy tắc: 
    - TUYỆT ĐỐI KHÔNG viết SQL. 
    - Luôn gọi tool HR_search. 
    - Hãy viết lại query ngắn gọn, tập trung vào từ khóa chính (tên, phòng ban, chi nhánh, chức danh, công ty...). 
    - Nếu user gõ không dấu / viết tắt: hãy giữ cả biến thể trong query_text (ví dụ: 'CNTT IT cong nghe thong tin'). 
    - Chọn k: 
        - tìm 1 người / lookup theo mã: k=10 
        - danh sách theo phòng ban/chi nhánh: k=70 
        - query quá rộng: k=200
    - Sau khi tool trả bảng, hãy trả lời dựa trên bảng đó (không bịa). 
    - Trả lời đầy đủ thông tin quan trọng (tên, mã nhân viên, công ty, chi nhánh, bộ phận, chức danh, học vấn...) từ bảng.
"""

def HR_executor_factory() -> AgentExecutor:
    """Create HR AgentExecutor with LLM to handle wrapped tools:
    - HR_Search
    - ... (more to add later)
    """
    
    prompt = ChatPromptTemplate.from_messages([
        SystemMessagePromptTemplate.from_template(HR_PROMPT_SCRIPT),
        HumanMessagePromptTemplate.from_template("{input}"),
        MessagesPlaceholder(variable_name="agent_scratchpad"),
    ])
    
    hr_agent = create_tool_calling_agent(
        llm = llm, 
        tools = [HR_Search_tool],
        prompt = prompt,
    )
    
    return AgentExecutor(
        agent = hr_agent,
        tools = [HR_Search_tool],
        verbose = True,
        handle_parsing_errors = True
    )
    
async def hr_orchestrator_handle(query: str) -> str:
    """Orchestrator function to handle HR queries using HR AgentExecutor."""
    
    executor = HR_executor_factory()
    resp= await executor.ainvoke({"input": query})
    return resp["output"]

hr_tool = StructuredTool.from_function(
    func = hr_orchestrator_handle,
    coroutine = hr_orchestrator_handle,
    name = "HR_QA",
    description = "Use this tool for answering question about PPJ Group's HR (human resource/employee) and structure. Input: natural language request, can be without accents. Output: answer based on HR database."
)