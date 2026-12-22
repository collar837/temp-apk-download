import sys, os, time, re, json, base64

download_path = "/tmp/hermes.apk"

# === Approach 1: gpapi directly (bypass gplaycli CLI) ===
print("=== Approach 1: gpapi direct ===")
try:
    from gpapi.googleplay import GooglePlayAPI
    from gpapi.utils import getRandomDevicefingerprint

    api = GooglePlayAPI()
    # Try to login with anonymous token
    # gpapi supports different token dispensers
    try:
        # Try the default dispenser
        api.login(None, None, None)
        print("Anonymous login succeeded!")
    except Exception as e:
        print(f"Anonymous login failed: {e}")

    # Try to get app details
    try:
        result = api.details("ai.nousresearch.hermes.mobile")
        print(f"App details retrieved: {type(result)}")
        # Look for download URL
        if isinstance(result, dict):
            for key in ['downloadUrl', 'downloadLink', 'offerUrl', 'details']:
                if key in result:
                    print(f"  {key}: {result[key]}")
    except Exception as e:
        print(f"Details error: {e}")
except ImportError:
    print("gpapi not available")
except Exception as e:
    print(f"gpapi error: {e}")

# === Approach 2: Google Play batchexecute API ===
print("\n=== Approach 2: Google Play batchexecute ===")
try:
    import urllib.request
    import urllib.parse
    import ssl

    # Google Play's internal API endpoint
    # This is what the web page uses to get app data
    url = "https://play.google.com/_/PlayStoreUi/data/batchexecute"

    # Build the request payload (same as what the web page sends)
    # The page sends a protobuf-encoded request
    # Let's try a simpler approach: use the page's AF_initDataResponse

    # First, get the page
    ctx = ssl.create_default_context()
    req = urllib.request.Request(
        "https://play.google.com/store/apps/details?id=ai.nousresearch.hermes.mobile&hl=en&gl=US",
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9",
        }
    )
    resp = urllib.request.urlopen(req, timeout=30, context=ctx)
    page_html = resp.read().decode("utf-8", errors="replace")
    print(f"Page size: {len(page_html)} chars")

    # Extract AF_initDataResponse - this contains all app data including download links
    af_match = re.findall(r'AF_initDataResponse\((\[.*?\])\);', page_html, re.DOTALL)
    print(f"AF_initDataResponse blocks: {len(af_match)}")

    if af_match:
        for i, block in enumerate(af_match):
            try:
                # These are encoded arrays, try to decode
                decoded = block.encode().decode('unicode_escape')
                # Look for download URL patterns
                dl_matches = re.findall(r'(https?://[^\s"\'<>]+\.apk[^\s"\'<>]*)', decoded)
                if dl_matches:
                    print(f"  Block {i}: Found APK URLs: {dl_matches[:3]}")
                # Look for offerUrl or downloadUrl
                offer_matches = re.findall(r'(offerUrl|downloadUrl|downloadLink)\s*:\s*"([^"]+)"', decoded)
                if offer_matches:
                    print(f"  Block {i}: Found download references: {offer_matches[:3]}")
                # Look for any URL containing play or google
                google_urls = re.findall(r'(https?://[^\s"\'<>]*(?:play|google|dl)[^\s"\'<>]*)', decoded)
                if google_urls:
                    print(f"  Block {i}: Google URLs: {list(set(google_urls))[:5]}")
            except Exception as e:
                print(f"  Block {i} decode error: {e}")
    else:
        print("No AF_initDataResponse found")
        # Try to find any download-related data in the page
        dl_patterns = re.findall(r'(https?://[^\s"\'<>]+\.apk[^\s"\'<>]*)', page_html)
        if dl_patterns:
            print(f"APK URLs in page: {dl_patterns[:3]}")
        else:
            print("No APK URLs found in page HTML")
except Exception as e:
    print(f"batchexecute error: {e}")
    import traceback
    traceback.print_exc()

# === Approach 3: Mobile UA on APKPure ===
print("\n=== Approach 3: APKPure with mobile UA ===")
try:
    from curl_cffi import requests as curl_requests

    session = curl_requests.Session(impersonate="chrome131")
    # Try mobile version
    resp = session.get(
        "https://apkpure.com/hermes/ai.nousresearch.hermes.mobile/download",
        timeout=30,
        headers={
            "User-Agent": "Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9",
        }
    )
    print(f"Status: {resp.status_code}")
    if resp.status_code == 200 and "Just a moment" not in resp.text:
        apk_links = re.findall(r'https?://[^\s"\'<>]+\.apk[^\s"\'<>]*', resp.text)
        print(f"APK links: {len(apk_links)}")
        for link in apk_links[:3]:
            print(f"  {link[:100]}")
        if apk_links:
            resp2 = session.get(apk_links[0], timeout=120)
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
        print(f"Blocked: {resp.text[:200]}")
except Exception as e:
    print(f"APKPure mobile error: {e}")

# === Approach 4: Web Archive ===
print("\n=== Approach 4: Web Archive ===")
try:
    import urllib.request
    import ssl

    ctx = ssl.create_default_context()
    # Search Web Archive for the APK
    search_url = "https://web.archive.org/web/2026*/https://apkpure.com/hermes/ai.nousresearch.hermes.mobile/download"
    req = urllib.request.Request(search_url, headers={"User-Agent": "Mozilla/5.0"})
    resp = urllib.request.urlopen(req, timeout=20, context=ctx)
    print(f"Web Archive status: {resp.status}")
except Exception as e:
    print(f"Web Archive error: {e}")

# === Approach 5: GitHub APK mirrors ===
print("\n=== Approach 5: GitHub APK mirrors ===")
try:
    import urllib.request
    import ssl
    import json

    ctx = ssl.create_default_context()
    # Search GitHub for APK files
    search_url = "https://api.github.com/search/code?q=ai.nousresearch.hermes.mobile+extension:apk"
    req = urllib.request.Request(search_url, headers={
        "User-Agent": "Mozilla/5.0",
        "Authorization": f"token {os.environ.get('GH_TOKEN', '')}",
    })
    resp = urllib.request.urlopen(req, timeout=15, context=ctx)
    data = json.loads(resp.read())
    print(f"GitHub code search: {data.get('total_count', 0)} results")
except Exception as e:
    print(f"GitHub search error: {e}")

# Check result
if os.path.exists(download_path):
    size = os.path.getsize(download_path)
    print(f"\nAPK size: {size} bytes")
    with open(download_path, "rb") as f:
        header = f.read(4)
    if header[:2] == b"PK":
        print("VALID APK!")
    else:
        print(f"NOT a valid APK: {header}")
else:
    print("\nNo APK file found")
    sys.exit(1)
