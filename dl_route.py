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

    # Capture batchexecute REQUEST bodies (not responses)
    request_bodies = []

    def on_request(request):
        if "batchexecute" in request.url:
            body = request.post_data
            request_bodies.append({"url": request.url, "body": body})
            print(f"  [REQ] {request.url[:80]}")
            print(f"  [REQ BODY] {body[:300] if body else 'none'}")

    page.on("request", on_request)

    # Also capture responses using route (intercepts before page consumes body)
    response_bodies = []

    def handle_route(route):
        response = route.fetch()
        url = route.request.url
        if "batchexecute" in url and response.status == 200:
            body = response.text()
            response_bodies.append({"url": url, "body": body})
            print(f"  [ROUTE RESP] {url[:80]} -> {response.status}, {len(body)} chars")
        route.fulfill(response=response)

    page.route("**/batchexecute**", handle_route)

    print("=== Loading Google Play ===")
    page.goto("https://play.google.com/store/apps/details?id=ai.nousresearch.hermes.mobile&hl=en&gl=US", wait_until="networkidle", timeout=60000)
    print(f"Title: {page.title()}")
    time.sleep(3)

    print(f"\nCaptured {len(request_bodies)} requests, {len(response_bodies)} responses")

    # If we captured request bodies, replay them
    for i, req in enumerate(request_bodies):
        print(f"\n=== Replaying request {i} ===")
        print(f"URL: {req['url']}")
        print(f"Body: {req['body'][:200] if req['body'] else 'none'}")

        # Replay the request from page context
        try:
            result = page.evaluate("""async (reqData) => {
                try {
                    const url = reqData.url;
                    const body = reqData.body;
                    const response = await fetch(url, {
                        method: 'POST',
                        headers: {'Content-Type': 'application/x-www-form-urlencoded'},
                        body: body,
                        credentials: 'include',
                    });
                    const text = await response.text();
                    return {status: response.status, size: text.length, body: text};
                } catch (e) {
                    return {error: e.message};
                }
            }""", req)

            print(f"Replay result: status={result.get('status')}, size={result.get('size')}")
            if result.get("status") == 200 and result.get("size", 0) > 100:
                body = result.get("body", "")
                json_str = body[4:] if body.startswith(")]}'") else body
                try:
                    data = json.loads(json_str)

                    # Search for download URLs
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

                    urls = find_urls(data)
                    for url in urls:
                        print(f"  Found URL: {url[:200]}")
                        if url.startswith("http") and (".apk" in url.lower() or "download" in url.lower()):
                            print(f"  Downloading: {url}")
                            import urllib.request
                            urllib.request.urlretrieve(url, download_path)
                            size = os.path.getsize(download_path)
                            print(f"  Saved: {size} bytes")
                            with open(download_path, "rb") as f:
                                header = f.read(4)
                            if header[:2] == b"PK":
                                print("VALID APK!")
                                browser.close()
                                sys.exit(0)
                except json.JSONDecodeError as e:
                    print(f"  Parse error: {e}")
                    print(f"  Body: {body[:300]}")
        except Exception as e:
            print(f"  Replay error: {e}")

    # If route captured responses, parse them
    for i, resp in enumerate(response_bodies):
        body = resp["body"]
        print(f"\n=== Route response {i} ({len(body)} chars) ===")
        json_str = body[4:] if body.startswith(")]}'") else body
        try:
            data = json.loads(json_str)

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

            urls = find_urls(data)
            for url in urls:
                print(f"  Found URL: {url[:200]}")
                if url.startswith("http") and (".apk" in url.lower() or "download" in url.lower()):
                    print(f"  Downloading: {url}")
                    import urllib.request
                    urllib.request.urlretrieve(url, download_path)
                    size = os.path.getsize(download_path)
                    print(f"  Saved: {size} bytes")
                    with open(download_path, "rb") as f:
                        header = f.read(4)
                    if header[:2] == b"PK":
                        print("VALID APK!")
                        browser.close()
                        sys.exit(0)
        except Exception as e:
            print(f"  Parse error: {e}")

    browser.close()

print("\nNo APK file found")
sys.exit(1)
