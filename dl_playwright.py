import subprocess, sys, os, time

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    print("playwright not available")
    sys.exit(1)

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    context = browser.new_context(
        viewport={"width": 1280, "height": 720},
        user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    )
    page = context.new_page()

    print("Navigating to Google Play...")
    page.goto("https://play.google.com/store/apps/details?id=ai.nousresearch.hermes.mobile", wait_until="networkidle", timeout=60000)

    title = page.title()
    print(f"Page title: {title}")

    if "Hermes" not in page.content():
        print("ERROR: Hermes page not loaded")
        print(page.content()[:500])
        sys.exit(1)

    print("Page loaded successfully!")

    download_path = "/tmp/hermes.apk"

    try:
        with page.expect_download(timeout=30000) as download_info:
            btn = page.locator('button:has-text("Install")')
            if btn.count() > 0:
                print("Found Install button, clicking...")
                btn.first.click()
            else:
                for text in ["Download", "Get"]:
                    btn = page.locator(f'button:has-text("{text}")')
                    if btn.count() > 0:
                        print(f"Found {text} button, clicking...")
                        btn.first.click()
                        break

        download = download_info.value
        print(f"Download started: {download.suggested_filename}")
        download.save_as(download_path)
        print(f"Saved to {download_path}")
    except Exception as e:
        print(f"Download capture error: {e}")
        # Try alternative: look for direct APK link
        links = page.locator('a[href*=".apk"]')
        if links.count() > 0:
            href = links.first.get_attribute("href")
            print(f"Found APK link: {href}")
            import urllib.request
            urllib.request.urlretrieve(href, download_path)
            print("Saved via direct link")

    browser.close()

if os.path.exists(download_path):
    size = os.path.getsize(download_path)
    print(f"APK size: {size} bytes")
    with open(download_path, "rb") as f:
        header = f.read(4)
    if header[:2] == b"PK":
        print("VALID APK!")
    else:
        print(f"NOT a valid APK: {header}")
else:
    print("No APK file found")
    sys.exit(1)
