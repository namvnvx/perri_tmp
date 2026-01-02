# 🧠 PPJ Group AI Chatbot

Dự án này là một hệ thống Chatbot ứng dụng mô hình ngôn ngữ lớn (LLM) để tương tác và truy vấn dữ liệu từ tài liệu văn bản, PDF hoặc Excel mà người dùng cung cấp. Hệ thống sử dụng kỹ thuật RAG (Retrieval-Augmented Generation) để tìm kiếm và tạo câu trả lời dựa trên ngữ cảnh.

---

## 📁 Cấu trúc dự án
### 1. Các file, thư mục chính:
```
pythonProject/
├── .chainlit/                # Folder chứa config của chainlit app
│   ├── translation/          # Folder chứa các file dịch cho app chainlit
│   └── config.toml           # File config cho app chainlit
│
├── backend/
│   ├── bot_backend/
│   │   └── langchain_backend.py  # Func & logic cho memory, model core, prompt sử dụng tool
│   └── setup/
│       ├── embedding_llm.py      # Phần setup cho model embedding
│       ├── llm_init.py           # Phần setup cho model core
│       └── supabase_setup.py     # Phần setup cho database chứa user, data truy vấn
│
├── mcp_backend/
│   ├── mcp_client.py             # Khởi tạo và kết nối MCP-client cho agent
│   └── mcp_server.py            
│   
├── frontend/
│   └── custom_button.py    # Logic cho phần nút "Kho dữ liệu"
│   
├── tools/
│   ├── tool_list.py               # Danh sách các tool.
│   ├── manual_culture_tool.py     # Func & logic truy vấn văn hóa.
│   ├── hr_tool.py                 # File chứa logic code, prompt cho tool truy vấn về HR. 
│   ├── meet_record.py        # Func & logic truy vấn biển bản cuộc họp.
│   ├── news_reader.py        # Func & logic hỗ trợ đọc báo theo chủ đề hoặc thời gian.
│   └── report_search.py      # Func & logic truy vấn tài liệu báo cáo.
│
├── utils/
│   ├── docs_handler_supabase.py    # Logic trích nội dung từ pdf và embed nội dung tới database
│   ├── formater.py           # Logic format input/output
│   ├── hash_file.py  
│   ├── time_handler.py
│   └── web_crawler.py        # Logic code crawl nội dung html (download file tài liệu pdf từ server)  
│
└── app.py

```
### 2. Các file, thư mục data

```
pythonProject/
├── model/                  # Folder chứa model embedding (HuggingFace)
├── pubic/                  # Folder chứa data và các customized cho app sử dụng chainlit
│   ├── custom.js           # File custom js đã inject vào app chainlit
│   ├── .png                # Các file hình, icon logo customized cho app
│   ├── pdf_image/          # Chứa các hình được trích từ document đã được embed
│   ├── pdf/                # Các folder chứa tài liệu được crawl về (gồm cả file đã và chưa được embed)
│   ...
```
Model sẽ được tải và lưu vào thư mục khi chạy app chatbot lần đầu.

Có thể download thư mục public sample (dành cho chatbot đã embed 2 tài liệu về gtas và 1 tài liệu về văn hóa) tại
https://drive.google.com/drive/folders/1HHh99FRVnNKRoq8wne9mJhEFccsUvPe5?usp=drive_link
### 3. Các file còn lại trong repository là các script thử nghiệm
---

## 📁 Framework sử dụng:

- Backend: Langchain.
- Frontend: Chainlit.

## 🚀 Cách chạy dự án

- Đảm bảo các biến môi trường:
```mrkdwn
      - OAUTH_GOOGLE_CLIENT_ID=
      - OAUTH_GOOGLE_CLIENT_SECRET=
      - CHAINLIT_AUTH_SECRET=

      - GOOGLE_API_KEY=

      - SUPABASE_URL=
      - SUPABASE_SERVICE_KEY=

      - DATABASE_URL=<url tới database lưu user>

      - OPENROUTER_API=
      - HR_DATABASE=
      
      - LLM_MODEL=
      - TOOL_URL=
      - TOOL_SERVICE_KEY=

      - FPT_API_KEY=
      - FPT_URL=
```


## 🚀 Cách chạy dự án

### 1. Cài đặt môi trường

- Đảm bảo **Python** ≥ 3.10:
```bash
  python --version
```

### 1.1. Cài đặt trong Python

```bash
# Tạo môi trường
python -m venv <Tên_môi_trường>
```
- Activate môi tường
```bash
source <Tên_môi_trường>/bin/activate        # Trên Linux/macOS
<Tên_môi_trường>\Scripts\activate           # Trên Windows

pip install -r requirements.txt
```

### 1.2. Đối với Anaconda

```bash
# Tạo môi trường
conda create -n <Tên_môi_trường>
```
- Activate môi tường
```bash
conda activate <Tên_môi_trường>

pip install -r requirements.txt
```
---

### 2. Chạy ứng dụng

```bash
chainlit run app.py
```
Các cờ kèm theo trong chainlit
https://docs.chainlit.io/backend/command-line

---

## 📌 Ghi chú
- Đảm bảo đã chỉnh `llm [llm_configs.py]` đúng với cấu hình model hoặc API key nếu dùng dịch vụ LLM khác Gemini trong file .env

---

## 👨‍💻 Tác giả

**PPJ Group – AI Research Team**
