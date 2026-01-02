import requests
from bs4 import BeautifulSoup
from urllib.parse import urljoin, urlparse, unquote
import os
from pathlib import Path
import argparse
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def is_document(url:str, doc_type:list)->bool:
    """
    Check if document type in the filter list

    Parameters
    ----------
    url : str
        the URL of the document
    doc_type : list(str)
        list of document type need to crawl

    Returns
    -------
    True:
        accept document
    False:
        deny document
    """
    return any(url.lower().endswith(f".{ext.lstrip('.')}") for ext in doc_type)

def crawl(url:str, base_url:str, visited_url:set, des_folder:str, docs_type:list):
    """
    Recursive crawl document from base URL

    Parameters
    ----------
    url : str
        URL for recursive
    base_url : str
        base URL for recursive
    visited_url : set
        visited URL for recursive
    des_folder : str
        path to save the crawled document
    docs_type : list(str)
        list of document type need to crawl

    Returns
    -------
    """
    if url in visited_url:
        return
    visited_url.add(url)
    try:
        response = requests.get(url)
        if response.status_code != 200:
            logger.warning(f'Response: {response.status_code} URL: {url}')
            return
        content_type = response.headers.get('Content-Type', '')

        # If it's a document, download it
        if is_document(url, docs_type):
            new_filename = unquote(os.path.basename(urlparse(url).path).encode("utf-8"))
            if not new_filename:
                logger.error(f"Invalid filename for URL: {url}")
                return
            new_filename = Path(new_filename)
            new_file_ext = new_filename.suffix.strip('.')

            directory_path = Path(f"{des_folder}/{new_file_ext}")
            directory_path.mkdir(parents=True, exist_ok=True)
            new_file_path = directory_path/new_filename.name

            if new_file_path.exists() and len(response.content) == new_file_path.stat().st_size:
                logger.info(f"File {new_filename.name} already saved")
                return

            with open(new_file_path, "wb") as f:
                f.write(response.content)
            logger.info(f"Downloaded: {new_filename.name} saved in {directory_path}")
            return

        # If it's an HTML page, extract links
        if "text/html" in content_type:
            soup = BeautifulSoup(response.text, "html.parser")
            test = soup.find_all("a", href=True)
            for link in test:
                href = link['href']
                full_url = urljoin(url, href)
                if base_url in full_url:
                    crawl(full_url, base_url, visited_url, des_folder, docs_type)

    except Exception as e:
        logger.error(f"Error crawling {url}: {e}")


def html_base_doc_crawler(source_urls: list=None, doc_types: list = None, des_folder: str ="./public/"):
    """
    Crawl document from a list of url

    Parameters
    ----------
    source_urls : list(str)
        base URLs that contain link to pdf
    doc_types : list(str)
        list of document type need to crawl
    des_folder : str
        path to save the crawled document

    Returns
    -------
    """
    visited_url = set()
    if not doc_types:
        doc_types = [".pdf", ".docx", ".xlsx", ".pptx", ".txt"]

    if not source_urls:
        source_urls = ["http://172.16.39.162:9999/Documents/",
                    "http://172.16.39.162:9999/GTASManuals/",
                    "http://172.16.39.162:9999/IEDDocuments/",
                    "http://172.16.39.162:9999/BRANDPLMDocuments/"]

    for start_url in source_urls:
        crawl(start_url, start_url, visited_url, des_folder, doc_types)

def main():
    parser = argparse.ArgumentParser(description="Crawl URLs and download documents.")
    parser.add_argument('--source_urls', type=str, default="http://172.16.39.162:9999/Documents/,http://172.16.39.162:9999/GTASManuals/,http://172.16.39.162:9999/IEDDocuments/,http://172.16.39.162:9999/BRANDPLMDocuments/",
                        help='Comma-separated source URLs (e.g., "url1","url2")')
    parser.add_argument('--doc_types', type=str, default="pdf,docx,xlsx,pptx,txt",
                        help='Comma-separated document types without dots (e.g., "pdf","docx")')
    parser.add_argument('--des_folder', type=str, default="./public/",
                        help="Destination folder for saved files")

    args = parser.parse_args()

    visited_urls = set()
    source_urls = [url.strip() for url in args.source_urls.split(',') if url.strip()]
    doc_types = [ext.strip() for ext in args.doc_types.split(',') if ext.strip()]
    des_folder = Path(args.des_folder)

    # Validate inputs
    if not source_urls:
        raise ValueError("At least one source URL is required")
    if not doc_types:
        raise ValueError("At least one document type is required")
    des_folder.mkdir(parents=True, exist_ok=True)

    for start_url in source_urls:
        crawl(start_url, start_url, visited_urls, str(des_folder), doc_types)

    logger.info("Crawling completed.")

if __name__ == "__main__":
    main()