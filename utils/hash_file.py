import hashlib

class hash_utils:
    def __init__(self, algorithm = "sha256"):
        self.algorithm = algorithm
        
    def hash_file(self, file_path, chunk_size = 8192) -> str:
        """ 
        tính hash của file theo chunk  
        """
        hasher = hashlib.new(self.algorithm)
        with open(file_path, 'rb') as f:
            for chunk in iter(lambda : f.read(chunk_size), b""):
                hasher.update(chunk)
                
        return hasher.hexdigest()
    
    def is_duplicated(self, new_file_path, old_hash: str) -> bool:
        """ 
        kiểm tra hash của file mới và hash đã lưu
        -> kiểm tra khi thay thế file
        """
        new_hash = self.hash_file(new_file_path)
        return new_hash == old_hash
    
    def is_existed(self, new_file_path, hash_list: list) -> bool:
        """ 
        kiểm tra hash của file mới có tồn tại hay chưa
        -> kiểm tra file mới
        """
        new_hash = self.hash_file(new_file_path)
        return new_hash in hash_list
    
    def compare_hashes(self, hash1: str, hash2: str) -> bool:
        return hash1 == hash2
    
    def get_algo(self):
        return self.algorithm
    
# initial
hash_utils = hash_utils()
