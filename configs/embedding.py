import os
from sentence_transformers import SentenceTransformer


class HuggingFaceEmbedding:
    def __init__(self, model="AITeamVN/Vietnamese_Embedding", path="./model"):
        if os.path.exists(f"{path}/{model}"):
            self.model = SentenceTransformer(f"{path}/{model}")
            self.model.max_seq_length = 2048
            
        else:
            os.makedirs(f"{path}/{model}", exist_ok=True)
            self.model = SentenceTransformer(model)
            self.model.max_seq_length = 2048
            self.model.save(f"{path}/{model}")

    def embed_documents(self, texts):
        return self.model.encode(texts, convert_to_numpy=True).tolist()

    def embed_query(self, text):
        return self.model.encode([text], convert_to_numpy=True)[0].tolist()

# initial
embedding = HuggingFaceEmbedding()


