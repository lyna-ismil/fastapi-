import requests
import sys
import os

def test_health():
    try:
        r = requests.get("http://localhost:8000/health")
        print(f"Health Check: {r.status_code} {r.json()}")
    except Exception as e:
        print(f"Health Check Failed: {e}")

def test_upload(image_path):
    if not os.path.exists(image_path):
        print(f"File not found: {image_path}")
        return

    url = "http://localhost:8000/tickets/upload"
    files = {'file': open(image_path, 'rb')}
    try:
        r = requests.post(url, files=files)
        if r.status_code == 200:
            print("Upload Success:")
            print(r.json())
        else:
            print(f"Upload Failed: {r.status_code}")
            print(r.text)
    except Exception as e:
        print(f"Upload Error: {e}")

if __name__ == "__main__":
    test_health()
    if len(sys.argv) > 1:
        test_upload(sys.argv[1])
    else:
        print("\nUsage: python test_client.py <path_to_receipt_image>")
