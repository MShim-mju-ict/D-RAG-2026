import os

def create_txt_files():
    # Target directory
    target_dir = os.path.dirname(os.path.abspath(__file__))
    
    print(f"Creating Q1.txt to Q20.txt in {target_dir}...")
    
    for i in range(1, 21):
        filename = f"Q{i}.xlsx"
        filepath = os.path.join(target_dir, filename)
        
        # Create file if it doesn't exist
        if not os.path.exists(filepath):
            with open(filepath, 'w') as f:
                pass # Create empty file
            print(f"Created {filename}")
        else:
            print(f"{filename} already exists")

if __name__ == "__main__":
    create_txt_files()
