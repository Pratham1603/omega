import subprocess
import shutil
import tempfile
import uuid

from pathlib import Path


# ============================================================
# STEP 1 — SANDBOX CONFIGURATION
# ============================================================

# Docker image jiske andar commands execute hongi.

IMAGE = "python:3.12-slim"

# Current project ki root directory.

PROJECT = Path.cwd().resolve()

# Resource limitations.

MEMORY_LIMIT = "512m"
CPU_LIMIT = "1"
TIMEOUT = 120


# ============================================================
# STEP 2 — CHECK DOCKER AVAILABILITY
# ============================================================

def available() -> bool:

    # Check karo Docker CLI installed hai ya nahi.

    if shutil.which("docker") is None:
        return False

    try:

        # Docker engine running hai ya nahi check karo.

        result = subprocess.run(
            ["docker", "info"],
            capture_output=True,
            timeout=10
        )

        return result.returncode == 0

    except (OSError, subprocess.TimeoutExpired):

        return False


# ============================================================
# STEP 3 — SANDBOX STATUS
# ============================================================

def name() -> str:

    # Future mein UI banner mein display karenge.

    if available():
        return "Docker available"

    return "Docker unavailable"


# ============================================================
# STEP 4 — PREPARE SAFE PROJECT COPY
# ============================================================

def prepare_workspace(destination: Path):

    # Original project directly mount nahi karenge.
    # Selected source files ki temporary copy banayenge.

    allowed_extensions = {
        ".py",
        ".js",
        ".ts",
        ".html",
        ".css",
        ".md"
    }

    ignored_folders = {
        ".git",
        ".venv",
        "__pycache__",
        "node_modules",
        ".pytest_cache",
        ".omega",
        ".agents"
    }

    def copy_directory(source, target):

        for item in source.iterdir():

            # Hidden files aur sensitive directories skip karo.

            if item.name.startswith("."):
                continue

            if item.name.lower() in ignored_folders:
                continue

            # Symlinks aur Windows junctions skip karo.

            if item.is_symlink():
                continue

            if getattr(item.lstat(), "st_file_attributes", 0) & 0x400:
                continue

            # Project ke bahar ki files skip karo.

            if not item.resolve().is_relative_to(PROJECT):
                continue

            output = target / item.name

            if item.is_dir():

                output.mkdir(exist_ok=True)

                copy_directory(item, output)

            elif item.is_file():

                if item.suffix.lower() in allowed_extensions:

                    shutil.copyfile(item, output)

    copy_directory(PROJECT, destination)


# ============================================================
# STEP 5 — BUILD DOCKER COMMAND
# ============================================================

def build_command(
    command: str,
    workspace: Path,
    container_name: str
) -> list[str]:

    return [

        "docker",
        "run",

        # Execution complete hone par container remove karo.
        "--rm",

        # Local image hi use karo.
        "--pull", "never",

        # Har execution ka unique container name.
        "--name", container_name,

        # Internet access disable karo.
        "--network", "none",

        # Resource limits.
        "--memory", MEMORY_LIMIT,
        "--cpus", CPU_LIMIT,
        "--pids-limit", "64",

        # Root user privileges avoid karo.
        "--user", "65534:65534",

        # Additional Linux capabilities remove karo.
        "--cap-drop", "ALL",

        # Privilege escalation restrict karo.
        "--security-opt", "no-new-privileges",

        # Container filesystem read-only rakho.
        "--read-only",

        # Temporary files ke liye limited writable space.
        "--tmpfs", "/tmp:rw,nosuid,nodev,size=64m,mode=1777",

        # Temporary project copy read-only mount karo.
        "--mount",
        f"type=bind,source={workspace},target=/workspace,readonly",

        # Container ki working directory.
        "--workdir", "/workspace",

        # Python cache files generate mat karo.
        "--env", "PYTHONDONTWRITEBYTECODE=1",

        # Docker image.
        IMAGE,

        # Container ke andar Bash command execute karo.
        "/bin/bash",
        "-c",
        command
    ]


# ============================================================
# STEP 6 — EXECUTE SANDBOXED COMMAND
# ============================================================

def run(command: str) -> str:

    # Docker unavailable hone par execution stop karo.

    if not available():

        return "Error: Docker unavailable. Start Docker Desktop."

    # Unique container name generate karo.

    container_name = f"omega-{uuid.uuid4().hex[:12]}"

    try:

        # Temporary directory automatically cleanup hogi.

        with tempfile.TemporaryDirectory() as temp:

            workspace = Path(temp)

            # Selected project files copy karo.

            prepare_workspace(workspace)

            # Docker command generate karo.

            docker_command = build_command(
                command,
                workspace,
                container_name
            )

            try:

                # Docker container execute karo.

                result = subprocess.run(
                    docker_command,
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    timeout=TIMEOUT
                )

            except (subprocess.TimeoutExpired, KeyboardInterrupt):

                # Timeout ya interruption par container stop karo.

                subprocess.run(
                    ["docker", "rm", "-f", container_name],
                    capture_output=True,
                    timeout=10
                )

                raise

            # Standard output aur errors combine karo.

            stdout = (result.stdout or "").strip()
            stderr = (result.stderr or "").strip()

            output = "\n".join(
                part for part in (stdout, stderr) if part
            )

            # Command failure handle karo.

            if result.returncode != 0:

                return (
                    f"Error (exit code {result.returncode}): "
                    f"{output}"
                )

            return output or "Command executed successfully."

    except subprocess.TimeoutExpired:

        return "Error: Sandbox execution timed out."

    except OSError as error:

        return f"Sandbox error: {error}"