import os
import zipfile

def create_submission_zip():
    zip_name = "ArmorIQ_submission.zip"
    exclude_dirs = {
        "venv", 
        "node_modules", 
        ".next", 
        "__pycache__", 
        ".pytest_cache", 
        ".git", 
        "vault-sandbox",
        "scratch",
        ".github"
    }
    exclude_files = {
        ".env", 
        ".DS_Store", 
        zip_name, 
        "scratch_test_gemini.py", 
        "test_api_client.py"
    }
    
    print(f"Creating clean submission zip: {zip_name}...")
    count = 0
    with zipfile.ZipFile(zip_name, 'w', zipfile.ZIP_DEFLATED) as zipf:
        for root, dirs, files in os.walk("."):
            # Normalize path slashes and exclude target directories
            dirs[:] = [d for d in dirs if d not in exclude_dirs]
            
            for file in files:
                if file in exclude_files or file.endswith(".pyc") or file.endswith(".pyo"):
                    continue
                file_path = os.path.join(root, file)
                # Write to zip with relative pathing
                zipf.write(file_path, file_path)
                count += 1
                
    print(f"Zip created successfully with {count} files. Excluded venv/, node_modules/, .next/, and .env files.")

if __name__ == "__main__":
    create_submission_zip()
