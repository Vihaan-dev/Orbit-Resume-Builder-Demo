"""Compile generated TeX in an isolated temporary working directory."""

import os
import shutil
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory


def compile_local(latex, *, read_pdf, asset_directory):
    with TemporaryDirectory(prefix="orbit-tex-") as directory:
        work = Path(directory)
        (work / "main.tex").write_text(latex, encoding="utf-8")
        for logo in ("iitb-logo.png", "iitb-logo.jpeg"):
            shutil.copy(asset_directory / logo, work)
        env = {"PATH": os.environ.get("PATH", os.defpath), "HOME": directory,
               "openin_any": "p", "openout_any": "p"}
        if tex_tree := os.getenv("ORBIT_LOCAL_TEX_TREE"):
            root = Path(tex_tree).resolve()
            env["TEXMF"] = "{" + f"{root}/texmf,/etc/texmf,/usr/share/texmf,/usr/share/texlive/texmf-dist" + "}"
            env["TEXFORMATS"] = f"{root}:"
        command = ["pdflatex", "-no-shell-escape", "-halt-on-error", "-interaction=nonstopmode", "main.tex"]
        if shutil.which("prlimit"):
            command = ["prlimit", "--cpu=30", "--fsize=8388608", "--as=402653184", "--", *command]
        with (work / "compile.log").open("wb") as log:
            try:
                result = subprocess.run(command, cwd=work, stdout=log, stderr=subprocess.STDOUT,
                                        timeout=30, env=env, check=False)
            except subprocess.TimeoutExpired as exc:
                raise RuntimeError("PDF compilation timed out.") from exc
        output = (work / "compile.log").read_text(errors="replace")
        if result.returncode:
            raise RuntimeError(f"PDF compilation failed.\n{output[-3000:]}")
        return ((work / "main.pdf").read_bytes() if read_pdf else b""), output
