import subprocess
import sys
import platform
import os
from pathlib import Path
import zipfile
import urllib.request
import time

# --- Paths ---
root_dir = Path(__file__).parent.parent
go_server_dir = root_dir / "shared_go_client"
proto_file = go_server_dir / "spannerproxy.proto"
py_out_dir = Path(__file__).parent
go_out_dir = go_server_dir
bin_dir = Path(__file__).parent / "spannerwrapper_binaries"
bin_dir.mkdir(exist_ok=True)

# -----------------------------
# 1. Install Python packages
# -----------------------------
packages = ["grpcio", "grpcio-tools", "protobuf"]
subprocess.check_call([sys.executable, "-m", "pip", "install", *packages])

# -----------------------------
# 2. Download protoc if missing
# -----------------------------
def download_protoc():
    system = platform.system()
    if system == "Linux":
        zip_name = "protoc-24.1-linux-x86_64.zip"
    elif system == "Darwin":
        zip_name = "protoc-24.1-osx-x86_64.zip"
    else:
        raise RuntimeError("Unsupported OS")

    protoc_dir = root_dir / "protoc"
    protoc_bin = protoc_dir / "bin" / "protoc"
    if protoc_bin.exists():
        return protoc_bin

    protoc_dir.mkdir(exist_ok=True)
    url = f"https://github.com/protocolbuffers/protobuf/releases/download/v24.1/{zip_name}"
    zip_path = protoc_dir / zip_name
    print(f"Downloading protoc from {url} ...")
    urllib.request.urlretrieve(url, zip_path)

    with zipfile.ZipFile(zip_path, 'r') as zip_ref:
        zip_ref.extractall(protoc_dir)
    print(f"protoc extracted to {protoc_dir}")
    return protoc_bin

protoc_bin = download_protoc()

protoc_bin.chmod(0o755)

# -----------------------------
# 3. Generate Python gRPC stubs
# -----------------------------
subprocess.run([
    sys.executable, "-m", "grpc_tools.protoc",
    f"-I{proto_file.parent}",
    f"--python_out={py_out_dir}",
    f"--grpc_python_out={py_out_dir}",
    str(proto_file)
], check=True)
print("Python gRPC stubs generated successfully.")

# ---------------------------
# 4. Install Go plugins for protoc
# ---------------------------

# set a known GOBIN path
go_bin_path = subprocess.check_output(["go", "env", "GOBIN"], text=True).strip()
os.environ["PATH"] += os.pathsep + go_bin_path

# Install protoc-gen-go and protoc-gen-go-grpc
subprocess.run(["go", "install", "google.golang.org/protobuf/cmd/protoc-gen-go@latest"], check=True)
subprocess.run(["go", "install", "google.golang.org/grpc/cmd/protoc-gen-go-grpc@latest"], check=True)

print("Go plugins for protoc installed successfully.")

# -----------------------------
# 5. Generate Go gRPC code
# -----------------------------
try:
    subprocess.run([
        str(protoc_bin),
        f"-I{proto_file.parent}",
        f"--go_out={go_server_dir}",
        f"--go-grpc_out={go_server_dir}",
        str(proto_file)
    ], cwd=str(go_server_dir), check=True)
except subprocess.CalledProcessError as e:
    print("Protoc failed!")
    print("STDOUT:", e.stdout)
    print("STDERR:", e.stderr)
    raise
print("Go gRPC code generated successfully.")

# -----------------------------
# 6. Ensure Go modules tidy
# -----------------------------
subprocess.run(["go", "mod", "tidy"], cwd=str(go_server_dir), check=True)
print("Go modules tidy complete.")

# -----------------------------
# 7. Build Go executable
# -----------------------------
system = platform.system()
arch = platform.machine()

if system == "Linux":
    exe_name = "spannerwrapper_linux_amd64"
    goos, goarch = "linux", "amd64"
elif system == "Darwin":
    exe_name = "spannerwrapper_darwin_amd64"
    goos, goarch = "darwin", "amd64"
else:
    raise RuntimeError("Unsupported OS")

output_path = bin_dir / exe_name

env = os.environ.copy()
env["GOOS"] = goos
env["GOARCH"] = goarch
env["CGO_ENABLED"] = "0"

subprocess.run(
    ["go", "build", "-o", str(output_path), "wrapper.go"],
    cwd=str(go_server_dir),
    check=True,
    env=env
)

print(f"Go server built successfully: {output_path}")


# -----------------------------
# 8. Run Go proxy (for testing)
# -----------------------------

def run_go_proxy():
    print("Starting Go proxy...")
    proc = subprocess.Popen([str(output_path)], cwd=str(go_server_dir))
    time.sleep(2)  # give server time to start
    return proc

proc = run_go_proxy()
# Verify process is alive
if proc.poll() is None:
    print("Proxy process started")
else:
    raise RuntimeError("Proxy failed to start")

# To remove the soket file
# rm /tmp/spannerproxy.sock
