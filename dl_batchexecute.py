import sys, os, time, re, json

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    print("playwright not available")
    sys.exit(1)

download_path = "/tmp/hermes.apk"

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True, args=["--no-sandbox"])
    context = browser.new_context(
        viewport={"width": 1280, "height": 720},
        user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    )
    page = context.new_page()

    # Capture batchexecute response bodies
    batchexecute_responses = []

    def on_response(response):
        url = response.url
        if "batchexecute" in url and response.status == 200:
            try:
                body = response.text()
                batchexecute_responses.append(body)
                print(f"  [RESP] {url[:80]} -> {response.status}, {len(body)} chars")
            except Exception as e:
                print(f"  [RESP] {url[:80]} -> {response.status}, body error: {e}")

    page.on("response", on_response)

    print("=== Loading Google Play ===")
    page.goto("https://play.google.com/store/apps/details?id=ai.nousresearch.hermes.mobile&hl=en&gl=US", wait_until="networkidle", timeout=60000)
    print(f"Title: {page.title()}")

    # Click Install button to trigger batchexecute
    print("\n=== Clicking Install button ===")
    try:
        btn = page.locator('button:has-text("Install")')
        if btn.count() > 0:
            btn.first.click()
            print("Clicked Install button")
            time.sleep(5)
        else:
            print("Install button not found")
    except Exception as e:
        print(f"Click error: {e}")

    print(f"\nCaptured {len(batchexecute_responses)} batchexecute responses")

    # Parse batchexecute responses for download URLs
    for i, body in enumerate(batchexecute_responses):
        print(f"\n=== Response {i} ({len(body)} chars) ===")

        # batchexecute responses start with )]}' followed by JSON
        # Strip the prefix
        json_str = body
        if json_str.startswith(")]}'"):
            json_str = json_str[4:]

        # Parse the JSON
        try:
            data = json.loads(json_str)
            print(f"Parsed JSON: {type(data)}, {len(data)} top-level items")

            # Recursively search for download URLs
            def find_urls(obj, path=""):
                results = []
                if isinstance(obj, str):
                    if ".apk" in obj.lower() or ("download" in obj.lower() and "http" in obj.lower()):
                        results.append((path, obj))
                    elif obj.startswith("http") and ("play" in obj or "google" in obj):
                        results.append((path, obj))
                elif isinstance(obj, list):
                    for j, item in enumerate(obj):
                        results.extend(find_urls(item, f"{path}[{j}]"))
                elif isinstance(obj, dict):
                    for key, val in obj.items():
                        results.extend(find_urls(val, f"{path}.{key}"))
                return results

            urls = find_urls(data)
            print(f"Found {len(urls)} URLs in response")
            for path, url in urls:
                print(f"  {path}: {url[:150]}")

            # Also look for "offerUrl" or "downloadUrl" keys
            def find_keys(obj, target_keys, path=""):
                results = []
                if isinstance(obj, dict):
                    for key, val in obj.items():
                        if key.lower() in target_keys:
                            results.append((path + "." + key, val))
                        results.extend(find_keys(val, target_keys, path + "." + key))
                elif isinstance(obj, list):
                    for j, item in enumerate(obj):
                        results.extend(find_keys(item, target_keys, f"{path}[{j}]"))
                return results

            key_results = find_keys(data, ["offerurl", "downloadurl", "downloadlink", "offerurltoken"])
            print(f"Found {len(key_results)} download-related keys")
            for path, val in key_results:
                print(f"  {path}: {str(val)[:200]}")

            # Save the full response for debugging
            with open(f"/tmp/batchexecute_{i}.json", "w") as f:
                json.dump(data, f, indent=2)
            print(f"Saved to /tmp/batchexecute_{i}.json")

        except json.JSONDecodeError as e:
            print(f"JSON parse error: {e}")
            print(f"First 500 chars: {json_str[:500]}")

    # Also try to get the download URL from the page after clicking
    print("\n=== Checking page state after click ===")
    try:
        # Check if the Install button changed to "Open" or "Download"
        buttons = page.locator('button')
        for i in range(buttons.count()):
            text = buttons.nth(i).text_content() or ""
            if text.strip():
                print(f"  Button {i}: '{text.strip()}'")
    except Exception as e:
        print(f"Button check error: {e}")

    browser.close()

# Check if we found a download URL
for i in range(len(batchexecute_responses)):
    filepath = f"/tmp/batchexecute_{i}.json"
    if os.path.exists(filepath):
        with open(filepath) as f:
            data = json.load(f)

        def find_urls(obj):
            results = []
            if isinstance(obj, str):
                if ".apk" in obj.lower() or ("download" in obj.lower() and "http" in obj.lower()):
                    results.append(obj)
            elif isinstance(obj, list):
                for item in obj:
                    results.extend(find_urls(item))
            elif isinstance(obj, dict):
                for val in obj.values():
                    results.extend(find_urls(val))
            return results

        urls = find_urls(data)
        for url in urls:
            if url.startswith("http") and ".apk" in url.lower():
                print(f"\nDownloading APK from: {url}")
                import urllib.request
                try:
                    urllib.request.urlretrieve(url, download_path)
                    size = os.path.getsize(download_path)
                    print(f"Saved: {size} bytes")
                    with open(download_path, "rb") as f:
                        header = f.read(4)
                    if header[:2] == b"PK":
                        print("VALID APK!")
                        sys.exit(0)
                    else:
                        print(f"NOT valid APK: {header}")
                except Exception as e:
                    print(f"Download error: {e}")

print("\nNo APK file found")
sys.exit(1)
