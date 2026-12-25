"""Capture README screenshots and the demo GIF from the running app. Clears the hub database.
Needs: pip install playwright pillow, plus Chromium (playwright install chromium)."""
import io
import sys
import time
from pathlib import Path

import httpx
from PIL import Image, ImageDraw, ImageFont
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from hub import db  # noqa: E402

OUT, HUB, BOX = ROOT / "docs" / "images", "http://127.0.0.1:8000", "http://127.0.0.1:9000"
W, H, BAR = 1000, 660, 52
font = next((ImageFont.truetype(p, 21) for p in ("/usr/share/fonts/opentype/inter/Inter-SemiBold.otf",) if Path(p).exists()), ImageFont.load_default(21))


def wait(run, status):
    for _ in range(200):
        if (db.one("SELECT status FROM runs WHERE id = %s", (run,)) or {}).get("status") == status:
            return
        time.sleep(0.05)
    raise SystemExit(f"run {run} never became {status}")


def close(n):
    httpx.post(f"{BOX}/control/close/006SBX{n:09}")


db.run("TRUNCATE runs, steps, links, reviews RESTART IDENTITY CASCADE")
httpx.post(f"{BOX}/control/reset")
for i, n in enumerate((1, 3), 1):
    close(n)
    wait(i, "completed")

with sync_playwright() as p:
    page = p.chromium.launch().new_page(viewport={"width": W, "height": H}, http_credentials={"username": "admin", "password": "handoff-demo"})
    frames = []

    def scene(caption, target=None, seconds=1.0):
        """Hold on a real screen; if there is a target, move a pointer to it."""
        shot = Image.open(io.BytesIO(page.screenshot())).convert("RGB")
        base = Image.new("RGB", (W, H + BAR), "#17222b")
        base.paste(shot, (0, BAR))
        ImageDraw.Draw(base).text((24, 13), caption, font=font, fill="white")
        b = page.locator(target).first.bounding_box() if target else None
        if frames:  # short cross-fade from the last scene
            for t in (0.35, 0.7):
                frames.append((Image.blend(frames[-1][0] if t < 0.5 else last, base, t), 60))
        n = 8 if b else 1
        for k in range(n):
            f = base.copy()
            if b:
                e = 1 - (1 - (k + 1) / n) ** 3
                x = 620 + (b["x"] + b["width"] / 2 - 620) * e
                y = 420 + (b["y"] + b["height"] / 2 - 420) * e + BAR
                d = ImageDraw.Draw(f)
                if k == n - 1:
                    d.ellipse([x - 20, y - 20, x + 20, y + 20], outline="#d9932b", width=4)
                d.polygon([(x, y), (x, y + 22), (x + 6, y + 17), (x + 15, y + 16)], fill="#17222b", outline="white")
            frames.append((f, 50))
        frames[-1] = (frames[-1][0], int(seconds * 1000) - 50 * (n - 1))
        return frames[-1][0]

    page.goto(BOX)
    row = "tr:has-text('Harbor Foods') button"
    last = scene("1  Sales closes a deal in the CRM", row, 1.0)
    page.click(row)
    wait(3, "needs_review")
    page.goto(HUB)
    last = scene("2  The hub spots a possible duplicate and stops", "tr:has-text('Harbor') a", 1.0)
    page.goto(f"{HUB}/reviews")
    last = scene("3  A person compares the two records", "button:has-text('Same company')", 1.15)
    page.click("button:has-text('Same company')")
    wait(3, "completed")
    page.goto(f"{HUB}/runs/3")
    last = scene("4  The handoff finishes: billing linked, case opened", None, 1.05)
    page.goto(BOX)
    last = scene("5  All three systems now agree", None, 1.0)
    pal = Image.new("RGB", (W, (H + BAR) * 5))
    keep = [f for f, ms in frames if ms > 400]
    for i, f in enumerate(keep):
        pal.paste(f, (0, i * (H + BAR)))
    pal = pal.quantize(128)
    q = [f.quantize(palette=pal, dither=Image.Dither.NONE) for f, _ in frames]
    q[0].save(OUT / "demo.gif", save_all=True, append_images=q[1:], duration=[ms for _, ms in frames], loop=0)
    print("GIF seconds:", sum(ms for _, ms in frames) / 1000)

    # Screenshots with every kind of status on screen
    close(4)
    wait(4, "needs_data")
    httpx.post(f"{BOX}/control/fault", json={"down": {"servicedesk": 2}})
    close(6)
    wait(5, "waiting_retry")
    page.set_viewport_size({"width": 1200, "height": 600})
    page.goto(HUB)
    page.screenshot(path=OUT / "console.png")
    db.run("UPDATE reviews SET decision = NULL")
    page.set_viewport_size({"width": 1200, "height": 680})
    page.goto(f"{HUB}/reviews")
    page.screenshot(path=OUT / "review.png")
    db.run("UPDATE reviews SET decision = 'link'")
    page.set_viewport_size({"width": 1200, "height": 900})
    page.goto(f"{HUB}/runs/3")
    page.locator("summary").nth(4).click()
    page.screenshot(path=OUT / "run-detail.png")
    page.set_viewport_size({"width": 390, "height": 800})
    page.goto(HUB)
    page.screenshot(path="/tmp/mobile.png")
