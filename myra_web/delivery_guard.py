"""Loopback proxy authentication for the focused launcher.

Protects direct API access and cross-site browser requests. Other processes
running as the same OS user are outside this threat model.
"""
import hmac

ORIGINS = {"http://127.0.0.1:3000", "http://localhost:3000"}
HOSTS = {"127.0.0.1:8000","localhost:8000","127.0.0.1:3000","localhost:3000"}


def permitted(headers, token):
    supplied = headers.get("x-myra-local-token","")
    return (bool(token) and hmac.compare_digest(supplied.encode("utf-8"), token.encode("utf-8"))
            and headers.get("host","") in HOSTS
            and headers.get("origin") in (None,*ORIGINS)
            and headers.get("sec-fetch-site") not in ("cross-site","same-site"))


def private_network_blocked(path):
    return path in {"/api/portfolio/refresh","/api/portfolio/live-prices",
                    "/api/portfolio/refresh-industry"}


def focused_route(path,method):
    """Only active Vantage APIs and the exact local holding CRUD surface."""
    import re
    if path.startswith("/api/delivery/"):
        return method in ("GET","POST","PUT","DELETE")
    if path=="/api/portfolio/holdings":
        return method=="POST"
    return method in ("PUT","DELETE") and bool(re.fullmatch(r"/api/portfolio/holdings/[A-Za-z0-9&_.-]{1,45}",path))
