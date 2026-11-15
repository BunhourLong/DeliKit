"""Reference for the harness check only: asks Git. A real answer is pure Python."""
import os, subprocess, tempfile


def ignored(patterns, path, is_dir=False):
    with tempfile.TemporaryDirectory() as top:
        subprocess.run(["git", "init", "-q", top], check=True)
        with open(os.path.join(top, ".gitignore"), "w", newline="") as f:
            f.write("".join(p + "\n" for p in patterns))
        full = os.path.join(top, path)
        if is_dir:
            os.makedirs(full)
        else:
            os.makedirs(os.path.dirname(full), exist_ok=True)
            open(full, "w").close()
        done = subprocess.run(["git", "-c", "core.ignorecase=false", "-C", top, "check-ignore", "-q", "--", path])
        return done.returncode == 0
