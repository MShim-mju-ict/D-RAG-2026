import os
import random

def create_files():
    # Hardcoding the path since we know it from the context
    target_dir = "/Users/preomptech/PycharmProjects/D-RAG/DATA/data/0124/json"
    
    if not os.path.exists(target_dir):
        os.makedirs(target_dir)
        
    print(f"Creating 150 files in {target_dir}...")
    
    count = 0
    created_files = []
    while count < 150:
        rand_suffix = random.randint(0, 99999)
        suffix_str = f"{rand_suffix:05d}"
        
        filename = f"150{suffix_str}.json"
        filepath = os.path.join(target_dir, filename)
        
        if not os.path.exists(filepath) and filename not in created_files:
            with open(filepath, 'w') as f:
                f.write("{}") 
            created_files.append(filename)
            count += 1
            
    print(f"Successfully created {count} empty JSON files.")

if __name__ == "__main__":
    create_files()
