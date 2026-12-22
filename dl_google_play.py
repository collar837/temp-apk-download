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

    # Track all network requests
    network_log = []
    def on_request(request):
        url = request.url
        if ".apk" in url or "download" in url.lower() or "batchexecute" in url.lower():
            network_log.append(url)
            print(f"  [NET] {url[:120]}")

    def on_response(response):
        url = response.url
        if ".apk" in url or ("batchexecute" in url and response.status == 200):
            print(f"  [RESP] {url[:120]} -> {response.status}")

    page.on("request", on_request)
    page.on("response", on_response)

    print("=== Loading Google Play ===")
    page.goto("https://play.google.com/store/apps/details?id=ai.nousresearch.hermes.mobile&hl=en&gl=US", wait_until="networkidle", timeout=60000)
    print(f"Title: {page.title()}")

    # Wait extra time for JavaScript to render
    time.sleep(5)

    # Approach 1: Extract data from JavaScript variables
    print("\n=== Extracting JS data ===")
    js_result = page.evaluate("""() => {
        const results = {};

        // Check for AF_initDataResponse data
        // Google Play stores data in arrays that are passed to AF_initDataResponse
        // The data is stored in window arrays or closures

        // Try to find the app data in the page's script elements
        const scripts = document.querySelectorAll('script');
        for (let i = 0; i < scripts.length; i++) {
            const text = scripts[i].textContent || '';
            // Look for AF_initDataResponse calls
            if (text.includes('AF_initDataResponse')) {
                // Extract the data arrays
                const match = text.match(/AF_initDataResponse\\(\\[([\\s\\S]+?)\\]\\)/);
                if (match) {
                    results['af_data_' + i] = match[1].substring(0, 500);
                }
            }
        }

        // Check window objects
        if (window.ds) results['window.ds'] = JSON.stringify(window.ds).substring(0, 500);
        if (window.APP_ID) results['window.APP_ID'] = window.APP_ID;
        if (window.cule) results['window.cule'] = JSON.stringify(window.cule).substring(0, 500);

        // Try to find download URL in the page's data
        // Google Play uses a data structure called "AF_initDataResponse" with nested arrays
        // The download URL is usually in a deeply nested array

        // Look for any URL containing "play" or "google" or "download"
        const allLinks = document.querySelectorAll('a[href]');
        const downloadLinks = [];
        for (const link of allLinks) {
            const href = link.getAttribute('href') || '';
            if (href.includes('download') || href.includes('.apk') || href.includes('dl.')) {
                downloadLinks.push(href);
            }
        }
        results['download_links'] = downloadLinks;

        // Look for buttons with download-related text
        const buttons = document.querySelectorAll('button');
        const downloadButtons = [];
        for (const btn of buttons) {
            const text = btn.textContent || '';
            if (text.includes('Install') || text.includes('Download') || text.includes('Get')) {
                downloadButtons.push({
                    text: text.trim().substring(0, 50),
                    onclick: btn.getAttribute('onclick') || 'none',
                    ariaLabel: btn.getAttribute('aria-label') || 'none',
                });
            }
        }
        results['download_buttons'] = downloadButtons;

        return results;
    }""")

    print(f"JS result keys: {list(js_result.keys())}")
    for key, val in js_result.items():
        if isinstance(val, list):
            print(f"  {key}: {len(val)} items")
            for item in val[:3]:
                print(f"    {str(item)[:100]}")
        else:
            print(f"  {key}: {str(val)[:200]}")

    # Approach 2: Intercept the batchexecute API call
    print("\n=== Triggering batchexecute API call ===")
    # Click the Install button to trigger the API call
    try:
        btn = page.locator('button:has-text("Install")')
        if btn.count() > 0:
            print("Found Install button, clicking...")
            network_log.clear()
            btn.first.click()
            time.sleep(5)
            print(f"Network requests after click: {len(network_log)}")
            for url in network_log:
                print(f"  {url[:120]}")
    except Exception as e:
        print(f"Button click error: {e}")

    # Approach 3: Try to extract the download URL from the page's data
    # Google Play's page contains the app data in a JavaScript variable
    # The data is in the format: AF_initDataResponse([["W1.2",...]])
    # Let's try to extract it using a more aggressive approach
    print("\n=== Extracting AF_initDataResponse data ===")
    af_data = page.evaluate("""() => {
        // Get all script text
        const scripts = document.querySelectorAll('script');
        let fullText = '';
        for (const script of scripts) {
            fullText += script.textContent + '\\n';
        }

        // Find AF_initDataResponse calls and extract the data
        const results = [];
        const regex = /AF_initDataResponse\\(\\[([\\s\\S]+?)\\]\\)/g;
        let match;
        while ((match = regex.exec(fullText)) !== null) {
            results.push(match[1].substring(0, 1000));
        }

        // Also look for any URL in the page that contains "play" or "download"
        const urlRegex = /https?:\\/\\/[^\\s"'`<>]+/g;
        const urls = fullText.match(urlRegex) || [];
        const downloadUrls = urls.filter(u =>
            u.includes('play.google') ||
            u.includes('download') ||
            u.includes('.apk') ||
            u.includes('dl.')
        );

        return {
            af_blocks: results.length,
            af_data: results.slice(0, 3),
            download_urls: downloadUrls.slice(0, 10),
            total_urls: urls.length,
        };
    }""")

    print(f"AF blocks: {af_data.get('af_blocks', 0)}")
    print(f"Total URLs in scripts: {af_data.get('total_urls', 0)}")
    print(f"Download URLs: {af_data.get('download_urls', [])}")
    for block in af_data.get('af_data', []):
        print(f"AF data: {block[:200]}")

    # Approach 4: Try to get the download URL by calling Google Play's API directly
    print("\n=== Calling Google Play batchexecute API ===")
    try:
        # Build the batchexecute request
        # This is the same request the web page sends to get app details
        import urllib.request
        import urllib.parse
        import ssl
        import json

        ctx = ssl.create_default_context()

        # The batchexecute endpoint
        url = "https://play.google.com/_/PlayStoreUi/data/batchexecute"

        # Build the protobuf-like request body
        # Google Play uses a custom format for batchexecute
        # The request is: f.req=[f, "[[\"POST\",\"PlayStoreUi\",\"params0\",\"en\",\"US\",\"web\",\"https://play.google.com/store/apps/details?id=ai.nousresearch.hermes.mobile\",\"ai.nousresearch.hermes.mobile\",1,[],1,1,\"en\",\"US\",\"\",1,\"pc\",\"web\",\"US\",\"\",1,\"\",\"\",\"\",1,[],[]]]"]

        # Actually, let's try a simpler approach: use the page's own fetch API
        result = page.evaluate("""async () => {
            try {
                const response = await fetch('/_/PlayStoreUi/data/batchexecute', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/x-www-form-urlencoded'},
                    body: 'f.req=[f, "[[\\"POST\\",\\"PlayStoreUi\\",\\"params0\\",\\"en\\",\\"US\\",\\"web\\",\\"https://play.google.com/store/apps/details?id=ai.nousresearch.hermes.mobile\\",\\"ai.nousresearch.hermes.mobile\\",1,[],1,1,\\"en\\",\\"US\\",\\"\\",1,\\"pc\\",\\"web\\",\\"US\\",\\"\\",1,\\"\\",\\"\\",\\"\\",1,[],[]]]"]',
                });
                const text = await response.text();
                return {status: response.status, size: text.length, preview: text.substring(0, 500)};
            } catch (e) {
                return {error: e.message};
            }
        }""")

        print(f"batchexecute result: {result}")
    except Exception as e:
        print(f"batchexecute error: {e}")

    browser.close()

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
