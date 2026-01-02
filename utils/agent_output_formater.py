import json
from typing import Any
from langchain.schema import Document
from collections.abc import Sequence

def docs2json(docs : Any):
    """  
    Convert **Documents** obj -> **json** obj to easier handle/show to user.
    """
    if isinstance(docs, Document):
        docs = [docs]
    
    elif isinstance(docs, Sequence) and not isinstance(docs, (str, bytes)):   
        if all(isinstance(d, Document) for d in docs):
            pass
        else:
            docs = [Document(page_content=str(d), metadata={}) for d in docs]
            
    else:
        raise ValueError("Input phải là Document hoặc list/tuple của Document")
    
    json_docs = [
        {
            "page_content": doc.page_content,
            "metadata": doc.metadata
        }
        for doc in docs
    ]
        
    return json.dumps(json_docs, ensure_ascii=False, indent=4)