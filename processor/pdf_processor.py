import os
import fitz
import io
from langchain.schema import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter
from utils.hash_file import hash_utils
from tqdm import tqdm

CHUNK_SIZE = 2048
OVERLAP = 100

class PdfProcessor:
    def __init__(self, 
                 supabase_client, 
                 table_name,
                 text_db, hash_utils, 
                 local_save_imgs, 
                 chunk_size = 2048,
                 chunk_overlap = 50,
                 ask_confirm = True):
        
        self.supabase_client = supabase_client
        self.table_name = table_name
        self.text_db = text_db
        self.hash_utils = hash_utils
        self.ask_confirm = ask_confirm
        self.local_save_imgs = local_save_imgs
        
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
        
        self.splitter = RecursiveCharacterTextSplitter(
                chunk_size = self.chunk_size,
                chunk_overlap = self.chunk_overlap
            )
    
    def get_filename(self, file_path):
        file_path = file_path.replace("\\", "/")
        name = file_path.split("/")[-1]
        return name
        
    def fetch_docs(self):
        response = self.supabase_client.rpc("get_distinct_doc_names").execute()
        
        if not response.data:
            return []
        
        records = [
            {
                "doc_name": row["doc_name"],
                "source": row["source"]
            }
            for row in response.data
            if row["doc_name"]
        ]
        
        return records
    
    def pdf_handler(self, file_path):
        """
        Process a pdf-file into data formats suitable for "embedding"
        
        Return
        ------
        list(langchain.Document)
        -> list of processed document parts
        """
        doc = fitz.open(file_path)
        
        text_docs = []
        filename = self.get_filename(file_path)
        
        for page_id in tqdm(range(min(doc.page_count, 10000)), desc="Embeding page"):
            page = doc.load_page(page_id)
            page_num = page_id + 1
            
            # 1. build image rect lookup
            img_rects = {xref : page.get_image_rects(xref)
                         for xref, *_ in page.get_images(full = True)}
            
            # 2. grab all blocks (text & images)
            blocks = page.get_text("dict")["blocks"]
            
            # sort visually top→bottom, left→right
            blocks.sort(key = lambda b: (b["bbox"][1], b["bbox"][0]))
            
            # 3. assemble a page‐content string with placeholders
            page_lines = []
            img_names = []
            img_count = 0
            pdf_basename = os.path.splitext(os.path.basename(file_path))[0]
            
            for block in blocks:
                if block["type"] == 0:  # text
                    for line in block["lines"]:
                        line_text = "".join(span["text"]
                                            for span in line["spans"])
                        page_lines.append(line_text)
                    page_lines.append("")   # blank line
                
                elif block["type"] == 1:    # image
                    bbox = fitz.Rect(block["bbox"])
                    
                    # find matching xref by bbox overlap
                    found = next(
                        (
                            xref for xref, rects in img_rects.items()
                            if any(
                                    r.intersects(bbox) for r in rects
                                )
                        )
                    )
                    if not found:
                        continue
                    
                    img_count += 1
                    img_name = f"{pdf_basename}_{page_num}_{img_count}.png"
                    
                    #create new path for extracted-img
                    # img_path = os.path.join(r"MyProject\data\extract_image_tmp", img_name)
                    img_path = os.path.join(self.local_save_imgs, img_name)   
                    img_names.append(img_name)       
                    
                    ### extract & save image that found (cmt if only check the Document)
                    self.save_image_local(img_path, doc, found)
                         
                    # inline placeholder using our standard tag
                    page_lines.append(f"[source_img: {img_path}]")
                    page_lines.append("")
                    
            # build document for 1 page
            page_content = "\n".join(page_lines).strip()
            text_docs.append(
                Document(
                    page_content = page_content,
                    metadata = {
                        "page": page_num,
                        "source": file_path,
                        "image_ids": ", ".join(img_names) if img_names else None,
                        "name": filename
                    }
                )
            )
        return text_docs
    
    def save_image_local(self, img_path, doc, found_xref):
        pix = fitz.Pixmap(doc, found_xref)
        try:
            if pix.colorspace in (fitz.csGRAY, fitz.csRGB) and pix.colorspace is not None:
                pix.save(img_path)
            else:  # RGBA, CMYK, indexed, ...
                pix_rgb = fitz.Pixmap(fitz.csRGB, pix)
                pix_rgb.save(img_path)
                pix_rgb = None
        finally:
            pix = None

    
    def embedding_docs(self, file_path : str):
        """ 
        embedding a converted pdf file inside pdf_handler
        """
        
        text_docs = self.pdf_handler(file_path)
        
        if text_docs:
            
            splitted_text_docs = self.splitter.split_documents(text_docs)
            return splitted_text_docs 
        
        else:
            return None
        
    def insert_embedding(self, file_path):
        """ 
        Saving "langchain.Documents formats" of pdf -> database
        """
        text_docs = self.embedding_docs(file_path)
        
        if not text_docs:
            print(f"[INSERT-embeds] ↦ ⚠️ No content extracted for saving !!!")
            return
        
        try:
            if not self.text_db:
                raise RuntimeError("[INSERT-embeds] ↦ ❌ VectorStore not initialized. Connect first.")
            
            self.text_db.add_documents(text_docs)
            print(f"[INSERT-embeds] ↦ ✅ {len(text_docs)} pages saved to Supabase")
                
        except Exception as e:
            print(f"[INSERT-embeds] ↦ ❌ Failed to insert documents into Supabase: ", str(e))
            
    def delete_embedding(self, doc_name : str):
        """ 
        Delete all record from table
            with the same "name" in metadata
        """
        
        try:
            if not self.supabase_client:
                raise RuntimeError(("[DELETE-embeds] ↦ ❌ Supabase client not initialized. Connect first."))
            
            
            response = self.supabase_client\
                            .table(self.table_name)\
                            .delete()\
                            .eq("metadata->>name", doc_name)\
                            .execute()
                            
            if not response.data:
                print(f"[DELETE-embeds] ↦ ⚠️ No document found with name {doc_name}")
            else:
                print(f"[DELETE-embeds] ↦ ✅ Deleted {len(response.data)} records for {doc_name}")
                
        except Exception as e:
            print(f"[DELETE-embeds] ↦ ❌ Failed to delete documents: ", str(e))
            
    def query_embedding(self, query : str, top_k : int = 5):
        """
        Query VectorStore (Supabase) for find related-documents
        
        Args:
        -------
            query (str): question | text (to search)
            top_k (int, optional): number of results which are returned. Defaults to 5.
            
        Returns
        -------
            list : list of relevant documents
        """
        
        try:
            if not self.text_db:
                raise RuntimeError("[QUERY-embeds] ↦ ❌ VectorStore not initialized. Connect first.")
                
            results = self.text_db.similarity_search(query, k = top_k)
            
            if not results:
                print(f"[QUERY-embeds] ↦ ⚠️ No results found for query: {query}")
                return []
            
            # founded (answers)
            print(f"[QUERY-embeds] ↦ ✅ Found {len(results)} results for '{query}'")
            return results
        
        except Exception as e:
            print(f"[QUERY-embeds] ↦ ❌ Failed to query embeddings: {str(e)}")
            return []
        
    def adding_process(self, file_path : str):
        """ 
        B1: check "file_name"
            find the file with the same name and check the "hash_value"
                + [not change] -> skip the process
                + [changed]    -> replace record in tables ("documents", "datafiles")
                
        B2: check the hash_value
            don't care about the "file_name", but about the "hash_value"
                + [equal]     -> warning about files (ex: 2 file names -> 1 content)
                + [not equal] -> add new file 
        """
        hash_value = self.hash_utils.hash_file(file_path)
        file_name = self.get_filename(file_path)
        
        ### B1. file_name check first
        record = self.supabase_client\
                        .table("datafiles")\
                        .select("*")\
                        .eq("file_name", file_name)\
                        .execute()
                        
        if record.data:
            old_hash = record.data[0]["hash_value"]
            if hash_value == old_hash:
                # same [name, value]
                print(f"[ADD]↦[SKIP]: '{file_name}' already exists & hasn't been changed")
                return
            
            else:
                # same [name], different [value]
                if self.ask_confirm:
                    choice = input(f"Replace '{file_name}'? (y/n): ").strip().lower()
                    if choice != "y":
                        print(f"[UPDATE]↦[CANCEL]: skipped replacing")
                        return 
                    
                print(f"[ADD]↦[UPDATE]: '{file_name}' modified ⇥ Processing")
                
                # stp1 - Delete old-file embedding
                self.delete_embedding(file_name)
                
                # stp2 - Update new hash_value
                self.supabase_client\
                    .table("datafiles")\
                    .update({"hash_value": hash_value})\
                    .eq("file_name", file_name)\
                    .execute()
                    
                # stp3 - Insert new-file embedding
                self.insert_embedding(file_path)
                
                print(f"[UPDATE]↦[DONE]")
                return
            
        ### B2. if file_name not exists, Hash_value ckeck then
        record = self.supabase_client\
                        .table("datafiles")\
                        .select("*")\
                        .eq("hash_value", hash_value)\
                        .execute()
                        
        if record.data:
            # different [name], same [value]
            print(f"[ADD]↦[WARN]: Same content exists ({record.data[0]['file_name']})")
            return
        
        else:
            # different [name, value] -> adding file content
            print(f"[ADD]↦[INSERT]: Adding new file '{file_name}'")
            
            # stp1 - add infor of new-file to db
            self.supabase_client\
                .table("datafiles")\
                .insert({
                    "file_name": file_name,
                    "hash_value": hash_value,
                    "hash_algo": hash_utils.get_algo().upper()
                })\
                .execute()
                
            # stp2 - insert new-file embedding
            self.insert_embedding(file_path)
            
            print(f"[INSERT]↦[DONE]")
            return
        
    def deleting_process(self, file_path : str):
        """ 
        delete all records:
            "datafiles"
            "documents" with filename in metadata
        """
        
        file_name = self.get_filename(file_path)
        
        # check in db
        record = self.supabase_client\
                        .table("datafiles")\
                        .select("*")\
                        .eq("file_name", file_name)\
                        .execute()
                        
        if not record.data:
            print(f"[DEL]↦[SKIP]: '{file_name}' not found in database")
            return
        
        print(f"[DEL]↦[PROCESS]: ...Deleting '{file_name}'")
        
        # stp1 - del embedding
        self.delete_embedding(file_name)
        
        # stp2 - del record in datafiles
        self.supabase_client\
            .table("datafiles")\
            .delete()\
            .eq("file_name", file_name)\
            .execute()
            
        print(f"[PROCESS]↦[DONE]: Deleted '{file_name}'")
        
    def adding_task(self, path_list : list[str]):
        """ 
        call "adding_process" with more file paths (folder source)
        """
        for i, path in enumerate(path_list):
            print(f"💾.{i+1} - {self.get_filename(path)}")
            self.adding_process(path)
            print("="*80)
            
    def deleting_task(self, path_list : list[str]):
        """ 
        call "deleting_process" with more file_path (folder source)
        """
        for i, path in enumerate(path_list):
            print(f"*💾.{i+1} - {self.get_filename(path)}")
            self.deleting_process(path)
            print("="*80)
        
        
### Initial
