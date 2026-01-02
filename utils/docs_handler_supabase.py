import os
import fitz  # PyMuPDF
from langchain.schema import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter
from pathlib import Path
from configs.supabase_configs import supabase_client, manual_vectordb

import argparse
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# ─── Configuration ────────────────────────────────────────────────────────────
PDF_IN     = r"./public/pdf"
IMAGES_DIR = "./public/pdf_image"
MAX_PAGES  = 10000000
# ──────────────────────────────────────────────────────────────────────────────

os.makedirs(IMAGES_DIR, exist_ok=True)

def get_filename(file_path:str)->str:
    """
    Get filename from a file path (string)

    Parameters
    ----------
    file_path : str
        path (including extension) of doc file

    Returns
    -------
    str
        filename
    """
    file_path = file_path.replace('\\', '/')
    return file_path.rsplit("/")[-1]

def duplicate_filter(doc_name:str, doc_size:int)->bool:
    """
    Filter downloaded duplicate file

    Parameters
    ----------
    doc_name : str
        path (including extension) of doc file
    doc_size : int
        size of doc

    Returns
    -------
    True:
        file already uploaded
    False:
        file not uploaded yet
    """
    existing_docs = manual_vectordb.similarity_search(
        query="dummy",  # ignored since we only use filter
        k=1,
        filter={"doc_name": doc_name}
    )

    if existing_docs:
        old_size = existing_docs[0].metadata.get("doc_size")
        new_size = doc_size

        if old_size == new_size:
            print(f"Document '{doc_name}' already embedded with matching size. Skipping.")
            return False
        else:
            print(f"Document '{doc_name}' exists but size changed. Replacing...")
            delete_embedding_doc(doc_name)
    return True


def pdf_doc_handler(doc_path:str, doc_size:int):
    """
    Process pdf file for embedding

    Parameters
    ----------
    doc_path : str
        path (including extension) of doc file
    doc_size : int
        size of doc

    Returns
    -------
    list(langchain.Document)
        list of processed document parts
    """
    doc = fitz.open(doc_path)
    text_docs = []
    doc_name = get_filename(doc_path)
    for pi in range(min(doc.page_count, MAX_PAGES)):
        page = doc.load_page(pi)
        pnum = pi + 1

        # 1) build image rect lookup
        img_rects = {xref: page.get_image_rects(xref) for xref, *_ in page.get_images(full=True)}

        # 2) grab all blocks (text & images)
        blocks = page.get_text("dict")["blocks"]
        # sort visually top→bottom, left→right
        blocks.sort(key=lambda b: (b["bbox"][1], b["bbox"][0]))

        # 3) assemble a page‐content string with placeholders
        page_lines = []
        image_names = []
        img_count = 0
        pdf_basename = os.path.splitext(os.path.basename(doc_path))[0]

        for blk in blocks:
            if blk["type"] == 0:  # text
                for line in blk["lines"]:
                    line_text = "".join(span["text"] for span in line["spans"])
                    page_lines.append(line_text)
                page_lines.append("")  # blank line

            elif blk["type"] == 1:  # image
                bbox = fitz.Rect(blk["bbox"])
                # find matching xref by bbox overlap
                found = next((xref for xref, rects in img_rects.items() if any(r.intersects(bbox) for r in rects)),
                             None)
                if not found:
                    continue

                img_count += 1
                img_name = f"{pdf_basename}_{pnum}_{img_count}.png"
                img_path = os.path.join(IMAGES_DIR, img_name)
                image_names.append(img_name)

                # extract & save
                pix = fitz.Pixmap(doc, found)

                pix2 = fitz.Pixmap(fitz.csRGB, pix)
                pix2.save(img_path)
                pix2 = None
                pix = None

                # inline placeholder using our standard tag
                page_lines.append(f"[source_img: {img_name}]")
                page_lines.append("")

        # build one Document per page
        page_content = "\n".join(page_lines).strip()
        text_docs.append(Document(
            page_content=page_content,
            metadata={
                "page": pnum,
                "source": doc_path.lstrip('.'),
                "image_ids": ", ".join(image_names) if image_names else None,
                "doc_name": doc_name,
                "doc_size": doc_size,
                "doc_type": "manual"
            }
        ))
    return text_docs

def embedding_docs(doc_path:str)->None:
    """
    Embedding the doc

    Parameters
    ----------
    doc_path : str
        path (including extension) of doc file

    Returns
    -------
    """
    text_docs = []
    doc_name = get_filename(doc_path)
    doc_size = (Path(PDF_IN)/Path(doc_name)).stat().st_size

    if duplicate_filter(doc_name, doc_size):
        text_docs = pdf_doc_handler(f"{PDF_IN}/{doc_name}", doc_size)

    if text_docs:
        splitter = RecursiveCharacterTextSplitter(
            chunk_size=2048,
            chunk_overlap=25
        )
        text_docs = splitter.split_documents(text_docs)
        manual_vectordb.add_documents(text_docs)
        print(f"{len(text_docs)} pages of '{doc_name}' saved to Supabase")
    else:
        print("No content extracted.")

def doc_name_scan(document_folder: str, exclude_list: list=None, accept_list: list=None, limit=0, doc_type: list=None)->list:
    """
    Function to scan and get filename in a folder

    Parameters
    ----------
    document_folder : str
        path to the folder
    exclude_list : list(str), optional
        list of full filename (include extension) will be excluded
    accept_list : list(str), optional
        list of full filename (include extension) will be accepted
    limit : int, optional
        max number of filename will be output
    type : list(str), optional
        list of file type will be output (pdf, docx,...)

    Returns
    -------
    list(str)
        list of file path in folder
    """

    files = os.listdir(document_folder)
    files_path = []
    if not doc_type:
        doc_type = ["pdf"]
    if not exclude_list:
        exclude_list = []

    i = 0
    # Filtering only the files.
    for file in (files if not accept_list else accept_list):
        if (file.rsplit(".")[-1] in doc_type) and (not limit or i < limit) and (file not in exclude_list):
            files_path.append(document_folder + '/' + file)
            i += 1
    return files_path

def delete_embedding_doc(doc_name:str)->None:
    """
    Delete embedded doc out of vector store

    Parameters
    ----------
    doc_name : str
        full name (including extension) of doc file

    Returns
    -------
    """

    response = (
        supabase_client
        .table("documents")
        .delete()
        .eq("metadata->>doc_name", doc_name)
        .execute()
    )


def fetch_embedded_doc()->list:
    """
    Get list of filename and upload source of file in vector store

    Parameters
    ----------
    doc_name : str
        full name (including extension) of doc file

    Returns
    -------
    list(dict)
         list of file name and upload source of file
    """

    response = supabase_client.rpc("get_distinct_doc_names").execute()

    if response.data:
        return [{"doc_name":row["doc_name"], "source":row["source"]} for row in response.data if row["doc_name"]]
    return []

def embedding_docs_list(docs_list:list)->None:
    """
    Embedding list of docs

    Parameters
    ----------
    docs_list : list(str)
        list of path to docs

    Returns
    -------
    """
    for doc in docs_list:
        embedding_docs(doc)

def main():
    parser = argparse.ArgumentParser(description="Embedding document")
    parser.add_argument('--folder_path', type=str, default="./public/pdf",
                        help="Path of source document (e.g.,url2)")
    parser.add_argument('--exclude_list', type=str, default="",
                        help='Comma-separated list of document fullname to be excluded (e.g: "example.pdf","example2.pdf")')
    parser.add_argument('--accept_list', type=str, default="",
                        help='Comma-separated list of document fullname to be accepted (e.g: "example.pdf","example2.pdf")')
    parser.add_argument('--limit', type=int, default=0,
                        help="Max number of files to be processed (0 for all)")
    parser.add_argument('--doc_type', type=str, default="pdf",
                        help='Comma-separated document types without dots (e.g: "pdf","docx")')

    args = parser.parse_args()

    document_folder = args.folder_path
    exclude_list = [ext.strip() for ext in args.exclude_list.split(',') if ext.strip()]
    accept_list = [url.strip() for url in args.accept_list.split(',') if url.strip()]
    limit = args.limit
    doc_type = [url.strip() for url in args.doc_type.split(',') if url.strip()]

    # Validate inputs
    if not document_folder:
        raise ValueError("No document folder found")
    if not doc_type:
        raise ValueError("No document type found")

    docs_list = doc_name_scan(document_folder, exclude_list, accept_list, limit, doc_type)
    embedding_docs_list(docs_list)

if __name__ == "__main__":
    main()