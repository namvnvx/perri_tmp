from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
import pickle
import re
from dateutil.parser import parse
from langchain.schema import Document
import base64
from deep_translator import GoogleTranslator
from langdetect import detect

from configs.supabase_configs import meeting_vectordb, supabase_client

class MeetingRecordHandler:
    def __init__(self, vectordb, database):
        self.CLIENT_ID = "535109218135-uc1bc7fgr4ostc3es7f5gbd6q4orj8a7.apps.googleusercontent.com"
        self.CLIENT_SECRET = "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"
        self.SCOPES = ["https://www.googleapis.com/auth/gmail.readonly"]
        self.vectordb = vectordb
        self.database = database
        self.table_name = "meeting_documents"
        
    def get_credentials(self):
        try:
            # nếu đã lưu token thì load
            with open("token.pkl", "rb") as f:
                creds = pickle.load(f)
            return creds
        except FileNotFoundError:
            # tạo flow OAuth
            flow = InstalledAppFlow.from_client_config(
                {
                    "installed": {
                        "client_id": self.CLIENT_ID,
                        "client_secret": self.CLIENT_SECRET,
                        "auth_uri": "https://accounts.google.com/o/oauth2/auth",
                        "token_uri": "https://oauth2.googleapis.com/token"
                    }
                },
                scopes=self.SCOPES
            )
            creds = flow.run_local_server(port=8080)
            # lưu credentials để tái sử dụng
            with open("token.pkl", "wb") as f:
                pickle.dump(creds, f)
            return creds
    
    def get_gmail_service(self):
        creds = self.get_credentials()
        service = build("gmail", "v1", credentials=creds)
        return service

    def extract_date_meeting(self, content: str):
        first_line = content.splitlines()[0]
        
        date_match = re.search(r'\b(?:January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{1,2},\s+\d{4}\b', first_line)
        
        if date_match:
            date_str = date_match.group(0)
            return parse(date_str).date()
        return None

    def exist_check(self, id) -> bool:
        res = self.database\
                  .table(self.table_name)\
                  .select("id")\
                  .eq("metadata->>id", id)\
                  .execute()
        return len(res.data) > 0
    
    def trans_to_vi(self, text):
        try:
            lang = detect(text)
            if lang != "vi":
                translated = GoogleTranslator(source="auto", target="vi").translate(text)
                return translated
            
            return text
        
        except Exception as e:
            print(f"Lỗi dịch: {str(e)}")
            return text
    
    def trans_dict(self, data: dict) -> dict:
        translated ={
            "meeting_notes": [],
            "follow_up_tasks": None
        }
        
        for note in data.get("meeting_notes", []):
            trans_note = self.trans_to_vi(note)
            translated["meeting_notes"].append(trans_note.replace("\n", " ").strip())
            
        tasks = data.get("follow_up_tasks", "")
        translated["follow_up_tasks"] = self.trans_to_vi(tasks)
        
        return translated
    
    def extract_meeting_record_email(self, max_results):
        service = self.get_gmail_service()
        
        query = 'subject:"Fw: Following up after"'
        results = service.users().messages().list(userId='me', q = query, maxResults = max_results).execute()
        msgs = results.get("messages", [])
        
        meeting_record = []
        
        for msg in msgs:
            id = msg["id"]
            if self.exist_check(id):
                continue
            
            msg_data = service.users().messages().get(userId = 'me', id = msg["id"], format = "full").execute()
            headers = msg_data["payload"]["headers"]
            
            subject = next((h['value'] for h in headers if h['name'] == 'Subject'), "")
            
            match = re.search(r"Fw: Following up after (.+)", subject)
            meeting_name = match.group(1).strip() if match else "Unknown"
            
            parts = msg_data['payload'].get('parts', [])
            body = ""
            for part in parts:
                if part['mimeType'] == 'text/plain':
                    body = part['body'].get('data', "")
                    body = base64.urlsafe_b64decode(body).decode('utf-8')
                    break
                
            date = self.extract_date_meeting(body)
            
            start_idx = body.find("Meeting notes:")
            if start_idx != -1:
                meeting_body = body[start_idx:]  # giữ cả "Meeting notes:"
            else:
                meeting_body = body
                
            meeting_record.append({
                "name": meeting_name,
                "id": id,
                "date": date,
                "content": meeting_body
            })
        
        return meeting_record
    
    def extract_content(self, content) -> dict:
        meeting_chunks = []
        current_chunk = []
        followup_chunk = []
        section = None
        
        for line in content.splitlines():
            stripped = line.rstrip()
            
            if stripped.startswith("Meeting notes:"):
                section = "meeting"
                continue
            
            if stripped.startswith("Follow-up tasks:"):
                if current_chunk:
                    meeting_chunks.append("\n".join(current_chunk))
                    current_chunk = []
                    
                section = "followup"
                # followup_chunk = [f"Follow-up tasks:\nTên cuộc họp: {name}\nNgày Họp: {date}"]
                continue
            
            if section == "meeting":
                if stripped.startswith("  *"):  # Bắt đầu ý chính mới
                    if current_chunk:
                        meeting_chunks.append("\n".join(current_chunk))
                        
                    current_chunk = [
                        # f"Meeting notes:\nTên cuộc họp: {name}\nNgày Họp: {date}",
                        stripped
                    ]
                else:
                    if stripped:
                        current_chunk.append(stripped)
                        
            elif section == "followup":
                if stripped:
                    followup_chunk.append(stripped)
                    
        if current_chunk:
            meeting_chunks.append("\n".join(current_chunk))
            
        return {
            "meeting_notes": meeting_chunks,
            "follow_up_tasks": "\n".join(followup_chunk)
        }
    
    def save_embedding(self, max_results):
        records = self.extract_meeting_record_email(max_results = max_results)
        docs = []
        
        for r in records:
            name = r["name"]
            id = r["id"]
            date = r["date"]
            content = r["content"]
            
            content_extracted : dict = self.extract_content(content)
            
            for key, chunk in content_extracted.items():
                if key == "meeting_notes":
                    for c in chunk:
                        text = f"Ghi chú cuộc họp:\nTên cuộc họp: {name}\nNgày Họp: {date}\n" + c
                        doc = Document(page_content = text, metadata = {"type": key, "name": name, "id": id, "date": str(date)})
                        docs.append(doc)
                else:
                    text = f"Nhiệm vụ tiếp theo:\nTên cuộc họp: {name}\nNgày Họp: {date}\n" + chunk
                    doc = Document(page_content=text, metadata={"type": key, "name": name, "id": id, "date": str(date)})
                    docs.append(doc)
        
        self.vectordb.add_documents(docs)
        print(f"{len(records)} email(s) got - Added {len(docs)} embedding records.")
        return None
    
    def delete_embedding_ALL(self):
        res = self.database\
                  .table(self.table_name)\
                  .delete()\
                  .neq("id", 0)\
                  .execute()
        print(f"🧹 Deleted {len(res.data)} embedding records.")
        
    def delete_embedding_by_ids(self, ids):
        if isinstance(ids, str):
            ids = [ids]
        elif not isinstance(ids, list):
            raise ValueError("ids must be str / list[str]")
        
        res = self.database\
                  .table(self.table_name)\
                  .delete()\
                  .in_("metadata->>url", ids)\
                  .execute()  
                  
        print(f"🧹 Deleted {len(res.data)} embedding records acording to Email-ID: \n{ids}")
    
### Init
recorder = MeetingRecordHandler(
    vectordb = meeting_vectordb,
    database = supabase_client
)