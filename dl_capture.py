import sys, os, time, re, json

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    print("playwright not available")
    sys.exit(1)

download_path = "/tmp/hermes.apk"

def find_download_data(obj, path=""):
    results = []
    if isinstance(obj, str):
        if ".apk" in obj.lower():
            results.append((path, "APK_URL", obj))
        elif obj.startswith("http") and ("play.google" in obj or "dl." in obj):
            results.append((path, "GOOGLE_URL", obj))
    elif isinstance(obj, list):
        for j, item in enumerate(obj):
            results.extend(find_download_data(item, f"{path}[{j}]"))
    elif isinstance(obj, dict):
        for key, val in obj.items():
            new_path = f"{path}.{key}" if path else key
            if key.lower() in ("offerurl", "downloadurl", "downloadlink", "offerurltoken", "buyurltoken"):
                results.append((new_path, "KEY_VALUE", str(val)[:200]))
            results.extend(find_download_data(val, new_path))
    return results

def find_urls(obj):
    results = []
    if isinstance(obj, str):
        if ".apk" in obj.lower() or ("offer" in obj.lower() and "http" in obj.lower()):
            results.append(obj)
        elif obj.startswith("http") and "play.google" in obj:
            results.append(obj)
    elif isinstance(obj, list):
        for item in obj:
            results.extend(find_urls(item))
    elif isinstance(obj, dict):
        for val in obj.values():
            results.extend(find_urls(val))
    return results

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True, args=["--no-sandbox"])
    context = browser.new_context(
        viewport={"width": 1280, "height": 720},
        user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    )
    page = context.new_page()

    all_responses = []

    def on_response(response):
        url = response.url
        if "batchexecute" in url:
            try:
                body = response.text()
                all_responses.append({"url": url, "status": response.status, "body": body})
                print(f"  [CAPTURE] {url[:80]} -> {response.status}, {len(body)} chars")
            except:
                pass

    page.on("response", on_response)

    print("=== Loading Google Play (capturing all batchexecute) ===")
    page.goto("https://play.google.com/store/apps/details?id=ai.nousresearch.hermes.mobile&hl=en&gl=US", wait_until="networkidle", timeout=60000)
    print(f"Title: {page.title()}")
    time.sleep(5)

    print(f"\nCaptured {len(all_responses)} batchexecute responses")

    for i, resp in enumerate(all_responses):
        body = resp["body"]
        print(f"\n=== Response {i} ({len(body)} chars, status {resp['status']}) ===")

        json_str = body
        if json_str.startswith(")]}'"):
            json_str = json_str[4:]

        try:
            data = json.loads(json_str)
            found = find_download_data(data)
            for path, ftype, val in found:
                print(f"  [{ftype}] {path}: {val[:200]}")
            with open(f"/tmp/resp_{i}.json", "w") as f:
                json.dump(data, f, indent=2)
        except json.JSONDecodeError as e:
            print(f"  JSON parse error: {e}")
            print(f"  First 300 chars: {json_str[:300]}")

    # Try calling batchexecute from page context
    print("\n=== Calling batchexecute from page context ===")
    try:
        result = page.evaluate("""async () => {
            try {
                const rpcids = 'Ws7gDc';
                const url = `/_/PlayStoreUi/data/batchexecute?rpcids=${rpcids}&source-path=%2Fstore%2Fapps%2Fdetails`;
                const response = await fetch(url, {
                    method: 'POST',
                    headers: {'Content-Type': 'application/x-www-form-urlencoded'},
                    body: 'f.req=[f, "[[\\"POST\\",\\"PlayStoreUi\\",\\"params0\\",\\"en\\",\\"US\\",\\"web\\",\\"https://play.google.com/store/apps/details?id=ai.nousresearch.hermes.mobile\\",\\"ai.nousresearch.hermes.mobile\\",1,[],1,1,\\"en\\",\\"US\\",\\"\\",1,\\"pc\\",\\"web\\",\\"US\\",\\"\\",1,\\"\\",\\"\\",\\"\\",1,[],[]]]"]',
                    credentials: 'include',
                });
                const text = await response.text();
                return {status: response.status, size: text.length, body: text};
            } catch (e) {
                return {error: e.message};
            }
        }""")

        print(f"Result: status={result.get('status')}, size={result.get('size')}")
        if result.get("status") == 200 and result.get("size", 0) > 100:
            body = result.get("body", "")
            json_str = body[4:] if body.startswith(")]}'") else body
            try:
                data = json.loads(json_str)
                found = find_download_data(data)
                for path, ftype, val in found:
                    print(f"  [{ftype}] {path}: {val[:200]}")
            except Exception as e:
                print(f"  Parse error: {e}")
                print(f"  Body: {body[:500]}")
    except Exception as e:
        print(f"Page context error: {e}")

    # Extract from page JS
    print("\n=== Extracting from page JS ===")
    try:
        js_data = page.evaluate("""() => {
            const installBtn = document.querySelector('button[aria-label="Install"]');
            if (installBtn) {
                return {
                    found: true,
                    attrs: Array.from(installBtn.attributes).map(a => a.name + '=' + a.value),
                    parentAttrs: installBtn.parentElement ? Array.from(installBtn.parentElement.attributes).map(a => a.name + '=' + a.value) : [],
                };
            }
            return {found: false};
        }""")
        print(f"JS data: {json.dumps(js_data, indent=2)[:500]}")
    except Exception as e:
        print(f"JS error: {e}")

    browser.close()

# Check all saved responses for download URLs
for i in range(len(all_responses)):
    filepath = f"/tmp/resp_{i}.json"
    if os.path.exists(filepath):
        with open(filepath) as f:
            data = json.load(f)
        urls = find_urls(data)
        for url in urls:
            if url.startswith("http") and (".apk" in url.lower() or "download" in url.lower()):
                print(f"\nFound download URL: {url}")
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
                except Exception as e:
                    print(f"Download error: {e}")

print("\nNo APK file found")
sys.exit(1)
