"""Static (embeddable) font resolution. xdvipdfmx cannot embed variable TTFs, so only static files qualify."""
import subprocess
from pathlib import Path

def static(fam):
    """Return (regular_file_name, fontspec_options) for a family using static files, else None."""
    files = {}
    for key, style in (("Upright", "Regular"), ("Bold", "Bold"), ("Italic", "Italic"), ("BoldItalic", "Bold Italic")):
        o = subprocess.run(["fc-match", f"{fam}:style={style}:variable=False", "-f", "%{family}|%{file}"],
                           capture_output=True, text=True, timeout=10, check=True).stdout
        name, _, path = o.partition("|")
        if fam.lower() not in name.lower() or not path or "[" in path:
            return None
        files[key] = Path(path)
    d = files["Upright"].parent
    return files["Upright"].name, f"[Path={d}/,BoldFont={files['Bold'].name},ItalicFont={files['Italic'].name},BoldItalicFont={files['BoldItalic'].name}]"

def installed(fam):
    return bool(subprocess.run(["fc-list", f":family={fam}"], capture_output=True, text=True, timeout=10, check=True).stdout.strip())
