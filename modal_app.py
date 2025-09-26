import modal
import subprocess
import shlex
import os

app = modal.App("streamlit-supabase-dashboard")

# Build image with dependencies
image = (
    modal.Image.debian_slim()
    .pip_install("streamlit", "supabase", "pandas", "python-dotenv")
    .add_local_file("streamlit_app.py", "/root/streamlit_app.py")
)

# Load .env into Modal as secrets
secrets = modal.Secret.from_dotenv()

@app.function(
    image=image,
    secrets=[secrets],
    min_containers=1,   # keeps 1 container warm
)
@modal.web_server(8000)
def run_streamlit():
    target = shlex.quote("/root/streamlit_app.py")
    cmd = f"streamlit run {target} --server.port 8000 --server.headless true --server.runOnSave=false"

    # inherit environment (Modal injects secrets automatically)
    subprocess.Popen(cmd, shell=True, env={**os.environ})


# Optional: local test entrypoint
if __name__ == "__main__":
    print("Running Streamlit locally for testing...")
    run_streamlit()
