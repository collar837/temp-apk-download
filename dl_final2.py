import sys, os, time, re, json, base64

download_path = "/tmp/hermes.apk"

# === Approach 1: Web Archive - search for cached APK ===
print("=== Approach 1: Web Archive ===")
try:
    import urllib.request
    import ssl

    ctx = ssl.create_default_context()

    # Try to find the APK in Web Archive
    # First, check if there's a snapshot of the APK download page
    archive_urls = [
        "https://web.archive.org/web/2026/https://apkpure.com/hermes/ai.nousresearch.hermes.mobile/download",
        "https://web.archive.org/web/2026*/ai.nousresearch.hermes.mobile",
    ]

    for archive_url in archive_urls:
        try:
            req = urllib.request.Request(archive_url, headers={"User-Agent": "Mozilla/5.0"})
            resp = urllib.request.urlopen(req, timeout=20, context=ctx)
            content = resp.read().decode("utf-8", errors="replace")
            print(f"  {archive_url[:60]}... -> {resp.status}, {len(content)} chars")

            # Look for APK download links
            apk_links = re.findall(r'https?://[^\s"\'<>]+\.apk[^\s"\'<>]*', content)
            if apk_links:
                print(f"  Found APK links: {apk_links[:3]}")

            # Look for archive URLs that might contain the APK
            archive_apk = re.findall(r'(https?://web\.archive\.org/web/\d+/https?://[^\s"\'<>]+\.apk[^\s"\'<>]*)', content)
            if archive_apk:
                print(f"  Found archive APK URLs: {archive_apk[:3]}")
        except Exception as e:
            print(f"  Error: {e}")

    # Try direct archive URL for the APK
    direct_archive = "https://web.archive.org/web/2026*/https://apkpure.com/hermes/ai.nousresearch.hermes.mobile/download"
    try:
        req = urllib.request.Request(direct_archive, headers={"User-Agent": "Mozilla/5.0"})
        resp = urllib.request.urlopen(req, timeout=20, context=ctx)
        content = resp.read().decode("utf-8", errors="replace")
        print(f"  Direct archive search: {resp.status}, {len(content)} chars")

        # Look for snapshot timestamps
        timestamps = re.findall(r'/web/(\d{14})/https?://apkpure\.com/hermes', content)
        if timestamps:
            print(f"  Found timestamps: {timestamps[:5]}")
            if timestamps:
                # Try the most recent snapshot
                snapshot_url = f"https://web.archive.org/web/{timestamps[0]}/https://apkpure.com/hermes/ai.nousresearch.hermes.mobile/download"
                print(f"  Trying snapshot: {snapshot_url}")
                req2 = urllib.request.Request(snapshot_url, headers={"User-Agent": "Mozilla/5.0"})
                resp2 = urllib.request.urlopen(req2, timeout=20, context=ctx)
                snapshot_content = resp2.read().decode("utf-8", errors="replace")
                print(f"  Snapshot: {resp2.status}, {len(snapshot_content)} chars")

                apk_links = re.findall(r'https?://[^\s"\'<>]+\.apk[^\s"\'<>]*', snapshot_content)
                if apk_links:
                    print(f"  Found APK links in snapshot: {apk_links[:3]}")
        else:
            print("  No timestamps found")
    except Exception as e:
        print(f"  Direct archive error: {e}")

except Exception as e:
    print(f"Web Archive error: {e}")

# === Approach 2: Google Play page - extract data more carefully ===
print("\n=== Approach 2: Google Play page data extraction ===")
try:
    import urllib.request
    import ssl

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

    # Search for various data patterns
    # AF_initDataResponse might use different encoding now
    patterns = [
        (r'AF_initDataResponse\(', 'AF_initDataResponse'),
        (r'window\.APP_ID', 'window.APP_ID'),
        (r'window\.INITIAL_DATA', 'INITIAL_DATA'),
        (r'data:.*?application/json', 'JSON data block'),
        (r'window\.__INITIAL_STATE__', '__INITIAL_STATE__'),
        (r'window\.__NUXT__', '__NUXT__'),
        (r'window\.__NEXT_DATA__', '__NEXT_DATA__'),
    ]

    for pattern, name in patterns:
        matches = re.findall(pattern, page_html)
        if matches:
            print(f"  Found {name}: {len(matches)} matches")

    # Try to find download-related JavaScript data
    # Google Play uses AF_initDataResponse with encoded arrays
    # Look for the pattern more broadly
    af_blocks = re.findall(r'AF_initDataResponse\s*\((.+?)\)\s*;', page_html, re.DOTALL)
    print(f"  AF_initDataResponse blocks: {len(af_blocks)}")

    # Also try to find any URL with "download" or "apk" in the page
    all_urls = re.findall(r'https?://[^\s"\'<>]+', page_html)
    download_urls = [u for u in all_urls if 'download' in u.lower() or '.apk' in u.lower() or 'dl.' in u.lower()]
    print(f"  Download-related URLs: {len(download_urls)}")
    for u in download_urls[:5]:
        print(f"    {u[:100]}")

    # Look for the app's package name in data structures
    pkg_refs = re.findall(r'ai\.nousresearch\.hermes\.mobile', page_html)
    print(f"  Package name references: {len(pkg_refs)}")

    # Try to find the download URL in the page's script data
    # Google Play stores app data in AF_initDataResponse callbacks
    # The data is in arrays like: AF_initDataResponse([[["W1.2",...]]])
    # Let's try to extract and decode these
    script_data = re.findall(r'<script[^>]*>(.*?)</script>', page_html, re.DOTALL)
    print(f"  Script blocks: {len(script_data)}")
    for i, script in enumerate(script_data):
        if 'AF_initDataResponse' in script or 'downloadUrl' in script or 'offerUrl' in script:
            print(f"  Script {i} contains relevant data ({len(script)} chars)")
            # Extract download URL
            dl_match = re.search(r'(offerUrl|downloadUrl|downloadLink)\s*["\']?\s*[:=]\s*["\']([^"\']+)["\']', script)
            if dl_match:
                print(f"    Download URL: {dl_match.group(2)}")
            # Look for any URL
            urls_in_script = re.findall(r'https?://[^\s"\'<>]+', script)
            dl_urls = [u for u in urls_in_script if 'download' in u.lower() or '.apk' in u.lower()]
            if dl_urls:
                print(f"    Download URLs in script: {dl_urls[:3]}")

except Exception as e:
    print(f"Google Play extraction error: {e}")
    import traceback
    traceback.print_exc()

# === Approach 3: gpapi with proper protobuf ===
print("\n=== Approach 3: gpapi with protobuf fix ===")
try:
    # Install protobuf 3.x for compatibility
    import subprocess
    subprocess.run([sys.executable, "-m", "pip", "install", "protobuf==3.20.3"], capture_output=True)

    # Now try gpapi
    from gpapi.googleplay import GooglePlayAPI

    api = GooglePlayAPI()

    # Try to login with anonymous token
    # gpapi's login method can work with None credentials for anonymous access
    try:
        # The token dispenser might work now with proper protobuf
        api.login(None, None, None)
        print("Anonymous login succeeded!")

        # Get app details
        result = api.details("ai.nousresearch.hermes.mobile")
        print(f"Details: {type(result)}")

        # Try to download
        if hasattr(api, 'download'):
            print("Trying download...")
            result = api.download("ai.nousresearch.hermes.mobile", "/tmp/")
            print(f"Download result: {result}")
    except Exception as e:
        print(f"gpapi login failed: {e}")
        # Try with token dispenser URL override
        try:
            api.token_url = "https://matlink.fr/token/email/gsfid"
            api.login(None, None, None)
            print("Login with matlink succeeded!")
        except Exception as e2:
            print(f"matlink also failed: {e2}")

except ImportError as e:
    print(f"gpapi import error: {e}")
except Exception as e:
    print(f"gpapi error: {e}")
    import traceback
    traceback.print_exc()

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
