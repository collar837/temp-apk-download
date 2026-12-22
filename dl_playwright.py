import subprocess, sys, os, time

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

    # Try APKMirror
    print("Trying APKMirror...")
    try:
        page.goto("https://www.apkmirror.com/?s=hermes+agent", wait_until="networkidle", timeout=30000)
        print(f"APKMirror title: {page.title()}")
        content = page.content()
        if "hermes" in content.lower() and "nousresearch" in content.lower():
            print("Found Hermes on APKMirror!")
            # Find download link
            links = page.locator('a[href*="hermes"]')
            print(f"Found {links.count()} links")
            for i in range(min(links.count(), 5)):
                href = links.nth(i).get_attribute("href")
                text = links.nth(i).text_content()
                print(f"  Link {i}: {text} -> {href}")
                if "hermes" in (href or "").lower() and "nousresearch" in (href or "").lower():
                    print(f"  Navigating to {href}...")
                    page.goto(href if href.startswith("http") else f"https://www.apkmirror.com{href}", wait_until="networkidle", timeout=30000)
                    time.sleep(3)
                    # Find download button
                    dl_btn = page.locator('a:has-text("Download"), button:has-text("Download")')
                    if dl_btn.count() > 0:
                        print(f"Found download button, clicking...")
                        with page.expect_download(timeout=60000) as dl_info:
                            dl_btn.first.click()
                        download = dl_info.value
                        download.save_as(download_path)
                        print(f"Saved to {download_path}")
                        break
        else:
            print("Hermes not found on APKMirror search")
    except Exception as e:
        print(f"APKMirror error: {e}")

    # Try APKCombo
    if not os.path.exists(download_path) or os.path.getsize(download_path) < 10000:
        print("\nTrying APKCombo...")
        try:
            page.goto("https://apkcombo.com/hermes-ai-nousresearch-hermes-mobile-apk-download/", wait_until="networkidle", timeout=30000)
            print(f"APKCombo title: {page.title()}")
            dl_btn = page.locator('a:has-text("Download"), button:has-text("Download")')
            if dl_btn.count() > 0:
                print("Found download button on APKCombo, clicking...")
                with page.expect_download(timeout=60000) as dl_info:
                    dl_btn.first.click()
                download = dl_info.value
                download.save_as(download_path)
                print(f"Saved to {download_path}")
        except Exception as e:
            print(f"APKCombo error: {e}")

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
