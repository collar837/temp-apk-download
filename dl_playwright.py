import sys, os, time

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    print("playwright not available")
    sys.exit(1)

download_path = "/tmp/hermes.apk"

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    context = browser.new_context(
        viewport={"width": 1280, "height": 720},
        user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
        extra_http_headers={
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9",
        }
    )
    page = context.new_page()

    # Approach 1: APKPure download page
    print("=== Trying APKPure /download ===")
    try:
        page.goto("https://apkpure.com/hermes/ai.nousresearch.hermes.mobile/download", wait_until="domcontentloaded", timeout=30000)
        print(f"Title: {page.title()}")
        time.sleep(3)

        all_links = page.locator('a')
        count = all_links.count()
        print(f"Found {count} links on page")

        download_links = []
        for i in range(count):
            try:
                href = all_links.nth(i).get_attribute("href") or ""
                text = all_links.nth(i).text_content() or ""
                if ".apk" in href.lower() or "download" in href.lower() or "dlcdn" in href.lower():
                    download_links.append((href, text.strip()[:60]))
                    print(f"  Link {i}: {text.strip()[:60]} -> {href[:80]}")
            except:
                pass

        if download_links:
            print(f"\nClicking first download link: {download_links[0][0]}")
            page.goto(download_links[0][0] if download_links[0][0].startswith("http") else f"https://apkpure.com{download_links[0][0]}", wait_until="domcontentloaded", timeout=30000)
            time.sleep(5)
            try:
                with page.expect_download(timeout=60000) as dl_info:
                    btn = page.locator('a:has-text("Download"), button:has-text("Download"), a[href*=".apk"]')
                    if btn.count() > 0:
                        btn.first.click()
                download = dl_info.value
                download.save_as(download_path)
                print(f"Saved to {download_path}")
            except Exception as e:
                print(f"Download capture: {e}")
                print(f"Current URL: {page.url}")
                if ".apk" in page.url or "dlcdn" in page.url:
                    print("On CDN URL, trying direct download...")
                    import urllib.request
                    urllib.request.urlretrieve(page.url, download_path)
                    print("Saved via direct URL")
        else:
            print("No download links found")
            text = page.locator('body').text_content() or ""
            print(f"Page text (first 500): {text[:500]}")
    except Exception as e:
        print(f"APKPure /download error: {e}")

    # Approach 2: APKPure main page
    if not os.path.exists(download_path) or os.path.getsize(download_path) < 10000:
        print("\n=== Trying APKPure main page ===")
        try:
            page.goto("https://apkpure.com/hermes/ai.nousresearch.hermes.mobile", wait_until="domcontentloaded", timeout=30000)
            print(f"Title: {page.title()}")
            time.sleep(3)
            dl_btn = page.locator('a:has-text("Download"), button:has-text("Download")')
            if dl_btn.count() > 0:
                print(f"Found {dl_btn.count()} download buttons")
                href = dl_btn.first.get_attribute("href")
                print(f"Download button href: {href}")
                if href:
                    page.goto(href if href.startswith("http") else f"https://apkpure.com{href}", wait_until="domcontentloaded", timeout=30000)
                    time.sleep(3)
                    apk_links = page.locator('a[href*=".apk"], a[href*="dlcdn"]')
                    if apk_links.count() > 0:
                        apk_href = apk_links.first.get_attribute("href")
                        print(f"APK link: {apk_href}")
                        page.goto(apk_href if apk_href.startswith("http") else f"https://apkpure.com{apk_href}", wait_until="domcontentloaded", timeout=60000)
                        try:
                            with page.expect_download(timeout=60000) as dl_info:
                                pass
                            download = dl_info.value
                            download.save_as(download_path)
                            print(f"Saved to {download_path}")
                        except:
                            import urllib.request
                            urllib.request.urlretrieve(page.url, download_path)
                            print(f"Saved via direct URL: {page.url}")
        except Exception as e:
            print(f"APKPure main error: {e}")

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
