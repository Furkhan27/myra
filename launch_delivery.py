"""Windows single-click launcher with process-local random API credentials."""
import os
import secrets
import shutil
import socket
import subprocess
import sys
import time
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def available(port):
    with socket.socket() as sock:
        try:
            sock.bind(("127.0.0.1",port))
            return True
        except OSError:
            return False


def main():
    if os.name != "nt":
        raise SystemExit("This launcher targets Windows.")
    pnpm = shutil.which("pnpm.cmd")
    if not pnpm or not (ROOT/"myra_web/node_modules").exists():
        raise SystemExit("Install the existing frontend dependencies first.")
    if not all(available(p) for p in (8000,3000)):
        raise SystemExit("Close both older StockLens terminals before starting.")
    env = os.environ.copy()
    token=secrets.token_urlsafe(32)
    env.update(MYRA_LOCAL_TOKEN=token,MYRA_API_SECRET=token,
               MYRA_EMBED_SCHEDULER="0",DISABLE_SCHEDULER="True",
               MYRA_DELIVERY_AUTO_SYNC="0" if "--offline" in sys.argv else "1",
               MYRA_ALLOWED_ORIGINS="http://127.0.0.1:3000,http://localhost:3000",
               VITE_API_BASE="/api")
    backend=subprocess.Popen([sys.executable,"-m","uvicorn","myra_web.myra_fastapi_server:app",
                              "--host","127.0.0.1","--port","8000","--no-access-log"],
                              cwd=ROOT,env=env,creationflags=subprocess.CREATE_NEW_CONSOLE)
    # Cloud credentials belong to the backend process, never the Vite environment.
    frontend_env={k:v for k,v in env.items() if not k.upper().startswith(('STOCKLENS_AI_','VANTAGE_AI_'))}
    try:
        frontend=subprocess.Popen([os.environ.get("COMSPEC","cmd.exe"),"/d","/c",
            "pnpm.cmd exec vite --config vite.delivery.config.ts --host 127.0.0.1 --port 3000 --strictPort"],
            cwd=ROOT/"myra_web",env=frontend_env,creationflags=subprocess.CREATE_NEW_CONSOLE)
    except Exception:
        backend.terminate()
        raise
    for _ in range(60):
        if frontend.poll() is not None or backend.poll() is not None:
            print("A service exited; inspect its terminal.")
            return 1
        try:
            import urllib.request
            with urllib.request.urlopen("http://127.0.0.1:3000/api/delivery/status",timeout=2) as r:
                if r.status==200:
                    webbrowser.open("http://127.0.0.1:3000/#/home")
                    return 0
        except Exception:
            time.sleep(1)
    print("StockLens startup not confirmed. Inspect both service terminals.")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
