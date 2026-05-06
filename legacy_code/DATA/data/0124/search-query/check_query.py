import os

def create_json_files():
    # Target directory
    target_dir = os.path.dirname(os.path.abspath(__file__))
    
    print(f"Creating Q1.json to Q20.json in {target_dir}...")
    
    for i in range(1, 21):
        filename = f"Q{i}.json"
        filepath = os.path.join(target_dir, filename)
        
        # Create file if it doesn't exist
        if not os.path.exists(filepath):
            with open(filepath, 'w') as f:
                f.write("{}") # Write empty JSON object
            print(f"Created {filename}")
        else:
            print(f"{filename} already exists")

if __name__ == "__main__":
    create_json_files()
