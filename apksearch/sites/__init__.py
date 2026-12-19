try:
    from curl_cffi import requests

    curl = True
except ImportError:
    import requests

    curl = False

USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36 Edg/131.0.0.0"

__all__ = ["requests", "curl", "USER_AGENT"]
