import sys, os, time, re

try:
    import cloudscraper
except ImportError:
    print("Installing cloudscraper...")
    import subprocess
    subprocess.run([sys.executable, "-m", "pip", "install", "cloudscraper"], capture_output=True)
    import cloudscraper

download_path = "/tmp/hermes.apk"

scraper = cloudscraper.create_scraper(
    browser={"browser": "chrome", "platform": "windows", "desktop": True}
)

# Approach 1: APKPure download page
print("=== Trying APKPure with cloudscraper ===")
try:
    resp = scraper.get("https://apkpure.com/hermes/ai.nousresearch.hermes.mobile/download", timeout=30)
    print(f"Status: {resp.status_code}")
    print(f"URL: {resp.url}")
    print(f"Size: {len(resp.text)} chars")

    # Find APK download links
    apk_links = re.findall(r'https?://[^\s"\'<>]+\.apk[^\s"\'<>]*', resp.text)
    dl_links = re.findall(r'https?://[^\s"\'<>]*(?:download|dlcdn)[^\s"\'<>]*', resp.text, re.IGNORECASE)

    print(f"APK links found: {len(apk_links)}")
    for link in apk_links[:5]:
        print(f"  {link[:100]}")

    print(f"Download links found: {len(dl_links)}")
    for link in dl_links[:5]:
        print(f"  {link[:100]}")

    if apk_links:
        apk_url = apk_links[0]
        print(f"\nDownloading from: {apk_url}")
        resp2 = scraper.get(apk_url, timeout=120, stream=True)
        print(f"Download status: {resp2.status_code}")
        print(f"Content-Type: {resp2.headers.get('Content-Type', 'unknown')}")

        with open(download_path, "wb") as f:
            for chunk in resp2.iter_content(chunk_size=8192):
                f.write(chunk)

        size = os.path.getsize(download_path)
        print(f"Saved: {size} bytes")
        with open(download_path, "rb") as f:
            header = f.read(4)
        if header[:2] == b"PK":
            print("VALID APK!")
            sys.exit(0)
        else:
            print(f"NOT a valid APK: {header}")
    elif dl_links:
        dl_url = dl_links[0]
        print(f"\nDownloading from: {dl_url}")
        resp2 = scraper.get(dl_url, timeout=120, stream=True)
        with open(download_path, "wb") as f:
            for chunk in resp2.iter_content(chunk_size=8192):
                f.write(chunk)
        size = os.path.getsize(download_path)
        print(f"Saved: {size} bytes")
        with open(download_path, "rb") as f:
            header = f.read(4)
        if header[:2] == b"PK":
            print("VALID APK!")
            sys.exit(0)
        else:
            print(f"NOT a valid APK: {header}")
    else:
        print("No download links found in page")
        # Print first 1000 chars for debugging
        print(f"Page content (first 1000): {resp.text[:1000]}")
except Exception as e:
    print(f"APKPure error: {e}")
    import traceback
    traceback.print_exc()

# Approach 2: Try APKPure main page
if not os.path.exists(download_path) or os.path.getsize(download_path) < 10000:
    print("\n=== Trying APKPure main page ===")
    try:
        resp = scraper.get("https://apkpure.com/hermes/ai.nousresearch.hermes.mobile", timeout=30)
        print(f"Status: {resp.status_code}")

        # Find version download links
        version_links = re.findall(r'href="(/hermes/ai\.nousresearch\.hermes\.mobile/download[^"]*)"', resp.text)
        print(f"Version links: {version_links}")

        if version_links:
            dl_url = f"https://apkpure.com{version_links[0]}"
            print(f"Following: {dl_url}")
            resp2 = scraper.get(dl_url, timeout=30)
            apk_links = re.findall(r'https?://[^\s"\'<>]+\.apk[^\s"\'<>]*', resp2.text)
            if apk_links:
                print(f"Found APK link: {apk_links[0]}")
                resp3 = scraper.get(apk_links[0], timeout=120, stream=True)
                with open(download_path, "wb") as f:
                    for chunk in resp3.iter_content(chunk_size=8192):
                        f.write(chunk)
                size = os.path.getsize(download_path)
                print(f"Saved: {size} bytes")
                with open(download_path, "rb") as f:
                    header = f.read(4)
                if header[:2] == b"PK":
                    print("VALID APK!")
                    sys.exit(0)
    except Exception as e:
        print(f"APKPure main error: {e}")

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
