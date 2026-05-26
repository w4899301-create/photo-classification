"""Quick submit test against local APIs."""
import io
import sys

import httpx
from PIL import Image

BASE_AUTH = "http://127.0.0.1:8001/api/v1/auth"
BASE_SUB = "http://127.0.0.1:8002/api/v1"


def main():
    client = httpx.Client(trust_env=False, timeout=60)
    r = client.post(
        f"{BASE_AUTH}/login",
        json={"email": "admin@example.com", "password": "adminpass123"},
    )
    r.raise_for_status()
    token = r.json()["access_token"]

    buf = io.BytesIO()
    Image.new("RGB", (100, 100), color=(255, 255, 255)).save(buf, format="PNG")
    buf.seek(0)

    files = {"photo": ("test.png", buf.getvalue(), "image/png")}
    data = {
        "name": "Test",
        "age": "18",
        "place_of_living": "1",
        "gender": "male",
        "country_of_origin": "1",
    }
    r2 = client.post(
        f"{BASE_SUB}/submissions",
        data=data,
        files=files,
        headers={"Authorization": f"Bearer {token}"},
    )
    client.close()
    print("status", r2.status_code)
    print(r2.text[:2000])
    try:
        print("json", r2.json())
    except Exception:
        pass
    if r2.status_code >= 400:
        sys.exit(1)


if __name__ == "__main__":
    main()
