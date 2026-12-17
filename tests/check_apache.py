"""Parse this site's .htaccess with Apache without starting a service."""

import os
from pathlib import Path
import shutil
import subprocess
import tempfile


ROOT = Path(__file__).resolve().parents[1]


def main():
    apache = os.getenv("APACHE") or shutil.which("apache2") or shutil.which("httpd")
    if not apache:
        raise SystemExit("Apache not found; install apache2-bin or set APACHE.")
    modules = Path(os.getenv("APACHE_MODULE_DIR", "/usr/lib/apache2/modules"))
    # Parse in directory context. A normal apache2 -t ignores .htaccess files.
    with tempfile.TemporaryDirectory(dir=ROOT) as directory:
        config = Path(directory) / "apache.conf"
        config.write_text(
            f'ServerRoot "{directory}"\n'
            "ServerName localhost\n"
            f'ErrorLog "{directory}/error.log"\n'
            f'LoadModule mpm_event_module "{modules}/mod_mpm_event.so"\n'
            f'LoadModule alias_module "{modules}/mod_alias.so"\n'
            f'LoadModule dir_module "{modules}/mod_dir.so"\n'
            f'LoadModule headers_module "{modules}/mod_headers.so"\n'
            f'<Directory "{directory}">\n'
            f'    Include "{ROOT}/.htaccess"\n'
            "</Directory>\n",
            encoding="utf-8",
        )
        subprocess.run([apache, "-t", "-f", str(config)], check=True)


if __name__ == "__main__":
    main()
