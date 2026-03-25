import requests

def check_server():
    urls = [
        "http://localhost:8000/",
        "http://localhost:8000/login.html",
        "http://localhost:8000/api/stats"
    ]
    for url in urls:
        try:
            r = requests.get(url, timeout=5)
            print(f"URL: {url}")
            print(f"Status: {r.status_code}")
            print(f"Content-Type: {r.headers.get('Content-Type')}")
            print(f"Snippet: {r.text[:100]}...")
            print("-" * 20)
        except Exception as e:
            print(f"URL: {url} - FAILED: {e}")

if __name__ == "__main__":
    check_server()
