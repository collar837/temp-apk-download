import subprocess, sys, os, time, json, base64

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
        user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    )
    page = context.new_page()

    # Try Uptodown
    print("Trying Uptodown...")
    try:
        page.goto("https://uptodown.com/", wait_until="domcontentloaded", timeout=20000)
        print(f"Uptodown title: {page.title()}")
        # Search for hermes
        search_input = page.locator('input[type="search"], input[name="q"], input[placeholder*="search"]')
        if search_input.count() > 0:
            search_input.first.fill("hermes agent nousresearch")
            search_input.first.press("Enter")
            time.sleep(5)
            print(f"Search results title: {page.title()}")
            content = page.content()
            if "hermes" in content.lower():
                print("Found Hermes on Uptodown!")
                links = page.locator('a[href*="hermes"]')
                for i in range(min(links.count(), 5)):
                    href = links.nth(i).get_attribute("href")
                    print(f"  Link: {href}")
                    if "hermes" in (href or "").lower():
                        page.goto(href if href.startswith("http") else f"https://uptodown.com{href}", wait_until="domcontentloaded", timeout=20000)
                        time.sleep(3)
                        dl_btn = page.locator('a:has-text("Download"), button:has-text("Download")')
                        if dl_btn.count() > 0:
                            print("Found download button, clicking...")
                            with page.expect_download(timeout=60000) as dl_info:
                                dl_btn.first.click()
                            download = dl_info.value
                            download.save_as(download_path)
                            print(f"Saved to {download_path}")
                            break
    except Exception as e:
        print(f"Uptodown error: {e}")

    # Try Aptoide
    if not os.path.exists(download_path) or os.path.getsize(download_path) < 10000:
        print("\nTrying Aptoide...")
        try:
            page.goto("https://www.aptoide.com/", wait_until="domcontentloaded", timeout=20000)
            print(f"Aptoide title: {page.title()}")
            search_input = page.locator('input[type="search"], input[name="q"], input[placeholder*="search"]')
            if search_input.count() > 0:
                search_input.first.fill("hermes agent")
                search_input.first.press("Enter")
                time.sleep(5)
                content = page.content()
                if "hermes" in content.lower():
                    print("Found Hermes on Aptoide!")
                    links = page.locator('a[href*="hermes"]')
                    for i in range(min(links.count(), 5)):
                        href = links.nth(i).get_attribute("href")
                        print(f"  Link: {href}")
                        if "hermes" in (href or "").lower():
                            page.goto(href if href.startswith("http") else f"https://www.aptoide.com{href}", wait_until="domcontentloaded", timeout=20000)
                            time.sleep(3)
                            dl_btn = page.locator('a:has-text("Download"), button:has-text("Download")')
                            if dl_btn.count() > 0:
                                print("Found download button, clicking...")
                                with page.expect_download(timeout=60000) as dl_info:
                                    dl_btn.first.click()
                                download = dl_info.value
                                download.save_as(download_path)
                                print(f"Saved to {download_path}")
                                break
        except Exception as e:
            print(f"Aptoide error: {e}")

    browser.close()

# Check result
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
