import sys, os, time, re, json

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    print("playwright not available")
    sys.exit(1)

download_path = "/tmp/hermes.apk"

with sync_playwright() as p:
    browser = p.chromium.launch(
        headless=True,
        args=[
            "--disable-blink-features=AutomationControlled",
            "--no-sandbox",
        ]
    )
    context = browser.new_context(
        viewport={"width": 1280, "height": 720},
        user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
        locale="en-US",
        timezone_id="America/New_York",
    )

    # Remove webdriver flag
    page = context.new_page()
    page.add_init_script("""
        Object.defineProperty(navigator, 'webdriver', {get: () => undefined});
        Object.defineProperty(navigator, 'plugins', {get: () => [1, 2, 3, 4, 5]});
        Object.defineProperty(navigator, 'languages', {get: () => ['en-US', 'en']});
        window.chrome = { runtime: {} };
    """)

    # Intercept network requests to find APK download URLs
    apk_urls = []
    def handle_route(route):
        url = route.request.url
        if ".apk" in url or "download" in url.lower():
            apk_urls.append(url)
            print(f"  [INTERCEPT] {url[:120]}")
        route.continue_()

    page.route("**/*", handle_route)

    # Approach 1: Google Play - intercept network requests
    print("=== Trying Google Play with network interception ===")
    try:
        page.goto("https://play.google.com/store/apps/details?id=ai.nousresearch.hermes.mobile&hl=en&gl=US", wait_until="networkidle", timeout=60000)
        print(f"Title: {page.title()}")
        time.sleep(3)

        # Check intercepted URLs
        print(f"Intercepted {len(apk_urls)} URLs")
        for url in apk_urls:
            print(f"  {url[:120]}")

        # Try to find download URL in page's JavaScript data
        # Google Play stores app data in a JS variable
        js_data = page.evaluate("""() => {
            // Try to find the download URL in the page's data
            const scripts = document.querySelectorAll('script');
            for (const script of scripts) {
                const text = script.textContent || '';
                // Look for downloadUrl or similar patterns
                const match = text.match(/downloadUrl["']?\\s*[:=]\\s*["']([^"']+)["']/);
                if (match) return match[1];
                // Look for AF_initDataResponse
                const afMatch = text.match(/AF_initDataResponse\\s*\\(/);
                if (afMatch) return 'AF_initDataResponse found';
            }
            // Check window objects
            if (window.ds) return 'window.ds found';
            if (window.APP_ID) return 'window.APP_ID found';
            return 'no download URL found in JS';
        }""")
        print(f"JS data: {js_data}")

        # Try clicking the download button and see what network requests are made
        print("\nClicking Install button to trigger network requests...")
        apk_urls.clear()
        try:
            btn = page.locator('button:has-text("Install")')
            if btn.count() > 0:
                btn.first.click()
                time.sleep(5)
        except:
            pass

        print(f"Intercepted after click: {len(apk_urls)} URLs")
        for url in apk_urls:
            print(f"  {url[:120]}")

    except Exception as e:
        print(f"Google Play error: {e}")

    # Approach 2: APKPure with stealth
    if not apk_urls and not os.path.exists(download_path):
        print("\n=== Trying APKPure with stealth ===")
        try:
            page.goto("https://apkpure.com/hermes/ai.nousresearch.hermes.mobile/download", wait_until="domcontentloaded", timeout=30000)
            print(f"Title: {page.title()}")
            time.sleep(8)  # Wait for Cloudflare challenge to pass

            # Check if we passed Cloudflare
            content = page.content()
            if "Just a moment" not in content and "challenge" not in content.lower():
                print("Passed Cloudflare!")
                # Find download links
                all_links = page.locator('a')
                count = all_links.count()
                for i in range(count):
                    try:
                        href = all_links.nth(i).get_attribute("href") or ""
                        if ".apk" in href.lower() or "dlcdn" in href.lower():
                            print(f"  APK link: {href[:100]}")
                            apk_url = href if href.startswith("http") else f"https://apkpure.com{href}"
                            page.goto(apk_url, wait_until="domcontentloaded", timeout=60000)
                            try:
                                with page.expect_download(timeout=60000) as dl_info:
                                    pass
                                download = dl_info.value
                                download.save_as(download_path)
                                print(f"Saved to {download_path}")
                            except:
                                import urllib.request
                                urllib.request.urlretrieve(page.url, download_path)
                                print("Saved via direct URL")
                            break
                    except:
                        pass
            else:
                print(f"Still behind Cloudflare: {content[:200]}")
        except Exception as e:
            print(f"APKPure stealth error: {e}")

    browser.close()

# Download APK if we found a URL
if apk_urls and not os.path.exists(download_path):
    import urllib.request
    for url in apk_urls:
        if ".apk" in url:
            print(f"Downloading from intercepted URL: {url}")
            try:
                urllib.request.urlretrieve(url, download_path)
                print(f"Saved to {download_path}")
                break
            except Exception as e:
                print(f"Download error: {e}")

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
