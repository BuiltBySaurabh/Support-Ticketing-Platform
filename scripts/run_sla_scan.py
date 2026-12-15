import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path


def main():
    project_dir = Path(__file__).resolve().parents[1]
    python_exe = Path(sys.executable).with_name("python.exe")
    log_dir = Path(os.environ["LOCALAPPDATA"]) / "SupportTicketingPlatform"
    log_dir.mkdir(parents=True, exist_ok=True)

    with (log_dir / "sla-scan.log").open("a", encoding="utf-8") as log:
        started_at = datetime.now().astimezone().isoformat(timespec="seconds")
        log.write(f"\n[{started_at}] Starting SLA scan\n")
        log.flush()

        try:
            result = subprocess.run(
                [str(python_exe), str(project_dir / "manage.py"), "scan_sla"],
                cwd=project_dir,
                stdin=subprocess.DEVNULL,
                stdout=log,
                stderr=subprocess.STDOUT,
                creationflags=subprocess.CREATE_NO_WINDOW,
                check=False,
            )
        except OSError as exc:
            log.write(f"Could not start the SLA scan: {exc}\n")
            return 1

        log.write(f"SLA scan exit code: {result.returncode}\n")
        return result.returncode


if __name__ == "__main__":
    raise SystemExit(main())