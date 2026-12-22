import sys, os, time, re

try:
    from curl_cffi import requests as curl_requests
except ImportError:
    print("Installing curl_cffi...")
    import subprocess
    subprocess.run([sys.executable, "-m", "pip", "install", "curl_cffi"], capture_output=True)
    from curl_cffi import requests as curl_requests

download_path = "/tmp/hermes.apk"

# Use curl_cffi to impersonate Chrome
session = curl_requests.Session(impersonate="chrome131")

# Approach 1: APKPure download page
print("=== Trying APKPure with curl_cffi ===")
try:
    resp = session.get("https://apkpure.com/hermes/ai.nousresearch.hermes.mobile/download", timeout=30)
    print(f"Status: {resp.status_code}")
    print(f"Size: {len(resp.text)} chars")

    if resp.status_code == 200 and "Just a moment" not in resp.text:
        # Find APK download links
        apk_links = re.findall(r'https?://[^\s"\'<>]+\.apk[^\s"\'<>]*', resp.text)
        dl_links = re.findall(r'href="([^"]*(?:download|dlcdn)[^"]*)"', resp.text, re.IGNORECASE)

        print(f"APK links: {len(apk_links)}")
        for link in apk_links[:5]:
            print(f"  {link[:100]}")

        print(f"Download hrefs: {len(dl_links)}")
        for link in dl_links[:5]:
            print(f"  {link[:100]}")

        if apk_links:
            apk_url = apk_links[0]
            print(f"\nDownloading: {apk_url}")
            resp2 = session.get(apk_url, timeout=120)
            with open(download_path, "wb") as f:
                f.write(resp2.content)
            size = os.path.getsize(download_path)
            print(f"Saved: {size} bytes")
            with open(download_path, "rb") as f:
                header = f.read(4)
            if header[:2] == b"PK":
                print("VALID APK!")
                sys.exit(0)
            else:
                print(f"NOT valid APK: {header}")
        elif dl_links:
            for dl_link in dl_links:
                if dl_link.startswith("/"):
                    dl_url = f"https://apkpure.com{dl_link}"
                else:
                    dl_url = dl_link
                print(f"Following: {dl_url}")
                resp2 = session.get(dl_url, timeout=30)
                apk_links2 = re.findall(r'https?://[^\s"\'<>]+\.apk[^\s"\'<>]*', resp2.text)
                if apk_links2:
                    print(f"Found APK: {apk_links2[0]}")
                    resp3 = session.get(apk_links2[0], timeout=120)
                    with open(download_path, "wb") as f:
                        f.write(resp3.content)
                    size = os.path.getsize(download_path)
                    print(f"Saved: {size} bytes")
                    with open(download_path, "rb") as f:
                        header = f.read(4)
                    if header[:2] == b"PK":
                        print("VALID APK!")
                        sys.exit(0)
    else:
        print(f"Blocked: {resp.text[:200]}")
except Exception as e:
    print(f"APKPure error: {e}")
    import traceback
    traceback.print_exc()

# Approach 2: Try APKPure main page
if not os.path.exists(download_path) or os.path.getsize(download_path) < 10000:
    print("\n=== Trying APKPure main page ===")
    try:
        resp = session.get("https://apkpure.com/hermes/ai.nousresearch.hermes.mobile", timeout=30)
        print(f"Status: {resp.status_code}")
        if resp.status_code == 200 and "Just a moment" not in resp.text:
            version_links = re.findall(r'href="(/hermes/ai\.nousresearch\.hermes\.mobile/download[^"]*)"', resp.text)
            print(f"Version links: {version_links}")
            if version_links:
                dl_url = f"https://apkpure.com{version_links[0]}"
                print(f"Following: {dl_url}")
                resp2 = session.get(dl_url, timeout=30)
                apk_links = re.findall(r'https?://[^\s"\'<>]+\.apk[^\s"\'<>]*', resp2.text)
                if apk_links:
                    print(f"Found APK: {apk_links[0]}")
                    resp3 = session.get(apk_links[0], timeout=120)
                    with open(download_path, "wb") as f:
                        f.write(resp3.content)
                    size = os.path.getsize(download_path)
                    print(f"Saved: {size} bytes")
                    with open(download_path, "rb") as f:
                        header = f.read(4)
                    if header[:2] == b"PK":
                        print("VALID APK!")
                        sys.exit(0)
        else:
            print(f"Blocked: {resp.text[:200]}")
    except Exception as e:
        print(f"APKPure main error: {e}")

# Approach 3: Try gptoapk.com direct (might work from GitHub Actions with curl_cffi)
if not os.path.exists(download_path) or os.path.getsize(download_path) < 10000:
    print("\n=== Trying gptoapk.com with curl_cffi ===")
    try:
        resp = session.get(
            "https://www.gptoapk.com/api/download-apk?appId=ai.nousresearch.hermes.mobile&delivery=proxy&upstream=aHR0cHM6Ly9hcGtwdXJlLmNvbQ&source=apkpure&fileName=ai.nousresearch.hermes.mobile.apk",
            timeout=60,
            headers={"Referer": "https://www.gptoapk.com/en?q=ai.nousresearch.hermes.mobile"}
        )
        print(f"Status: {resp.status_code}")
        print(f"Size: {len(resp.content)} bytes")
        print(f"Content-Type: {resp.headers.get('Content-Type', 'unknown')}")

        with open(download_path, "wb") as f:
            f.write(resp.content)

        size = os.path.getsize(download_path)
        print(f"Saved: {size} bytes")
        with open(download_path, "rb") as f:
            header = f.read(4)
        if header[:2] == b"PK":
            print("VALID APK!")
            sys.exit(0)
        else:
            print(f"NOT valid APK: {header}")
            print(f"Content (first 200): {resp.content[:200]}")
    except Exception as e:
        print(f"gptoapk error: {e}")

# Check result
if os.path.exists(download_path):
    size = os.path.getsize(download_path)
    print(f"\nFinal APK size: {size} bytes")
    with open(download_path, "rb") as f:
        header = f.read(4)
    if header[:2] == b"PK":
        print("VALID APK!")
    else:
        print(f"NOT a valid APK: {header}")
else:
    print("\nNo APK file found")
    sys.exit(1)
