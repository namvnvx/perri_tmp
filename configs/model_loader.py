from langchain_openai import ChatOpenAI
from langchain.chat_models import init_chat_model
from dotenv import load_dotenv
from openai import OpenAI
import os
load_dotenv()

### get key
openrouter_key = os.getenv("OPENROUTER_API")
google_key = os.getenv("GOOGLE_API_KEY")

# 1. llm
# llm = init_llm(api_type="openrouter", model_name="google/gemini-2.5-flash")
# llm = ChatOpenAI(
#     base_url = "http://vllm.ppj-international.com/qwen3-4b/v1",
#     api_key = "dummy",
#     model = "Qwen/Qwen3-4B-Instruct-2507",
#     temperature = 0.7
# )

llm = ChatOpenAI(
    model = "openai/gpt-4o",
    api_key = openrouter_key,
    base_url = "https://openrouter.ai/api/v1",
    temperature = 0.7
)

# 2. transcribe
transcribe_llm = ChatOpenAI(
    model = "google/gemini-2.5-flash",
    api_key = openrouter_key,
    base_url = "https://openrouter.ai/api/v1",
    temperature = 0.2
)