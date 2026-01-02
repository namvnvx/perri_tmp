import supabase
from configs.embedding import embedding
from langchain_community.vectorstores import SupabaseVectorStore
from dotenv import load_dotenv
import os
load_dotenv()


### 1. Get key
SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_SERVICE_KEY = os.getenv("SUPABASE_SERVICE_KEY")

### 2. Get 'client' to contact with database
supabase_client = supabase.create_client(SUPABASE_URL, SUPABASE_SERVICE_KEY)

### 3. Vector-database: access through DB
def init_vectordb(name : str) -> SupabaseVectorStore:
    """ 
    ***name***: domain name of items [Ex: "manual", "culture", "news", "report", "meeting",...]
    * table_name = **name**_documents
    * query_name = match_**name**
    """
    return SupabaseVectorStore(
        client = supabase_client,
        embedding = embedding,
        table_name = f"{name}_documents",
        query_name = f"match_{name}"
    )


### 3.1 Tài liệu Hướng dẫn (Manuals)
# manual_vectordb = init_vectordb("manual")
manual_vectordb = SupabaseVectorStore(
    client = supabase_client,
    embedding = embedding,
    table_name = "manual_documents",
    query_name = "match_manual"
)

### 3.2 Tài liệu văn hóa (Culture)
# culture_vectordb = init_vectordb("culture")
culture_vectordb = SupabaseVectorStore(
    client = supabase_client,
    embedding = embedding,
    table_name = "culture_documents",
    query_name = "match_culture"
)

### 3.3 Tài liệu tin tức / thời sự (News)
# news_vectordb = init_vectordb("news")
news_vectordb = SupabaseVectorStore(
    client = supabase_client,
    embedding = embedding,
    table_name = "news_documents",
    query_name = "match_news"
)

### 3.4 Tài liệu báo cáo của công ty (Reports)
# report_vectordb = init_vectordb("report")
report_vectordb = SupabaseVectorStore(
    client = supabase_client,
    embedding = embedding,
    table_name = "report_documents",
    query_name = "match_report"
)

### 3.5 Tài liệu biên bản cuộc họp (Meeting)
# meeting_vectordb = init_vectordb("meeting")
meeting_vectordb = SupabaseVectorStore(
    client = supabase_client,
    embedding = embedding,
    table_name = "meeting_documents",
    query_name = "match_meeting"
)