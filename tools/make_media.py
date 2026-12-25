"""Capture README screenshots and the two GIFs from the running app. Clears the hub database.
Needs: pip install playwright pillow, plus Chromium (playwright install chromium)."""
import io
import subprocess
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


db.run("TRUNCATE runs, steps, links, reviews, activity, match_log, rule_versions, assessments, poc_runs, preflight_runs, signoffs, tickets, ticket_notes RESTART IDENTITY CASCADE")
httpx.post(f"{BOX}/control/reset")
for i, n in enumerate((1, 3), 1):
    close(n)
    wait(i, "completed")

DISCOVERY = dict(company="Brightwater Mechanical", contracts_per_month=45, minutes_per_contract=65, rework_percent=12, rework_minutes=90, hourly_cost=42, days_to_first_contact=3.5, systems=3,
                 crm_api="true", billing_api="true", desk_api="true", duplicates_hurt="true", has_it_owner="true", needs_sso="true", parent_child_accounts="true")

with sync_playwright() as p:
    page = p.chromium.launch().new_page(viewport={"width": W, "height": H})
    frames = []

    def sign_in(name):
        page.context.clear_cookies()
        page.goto(f"{HUB}/auth/start")
        page.click(f"text={name}")
        page.wait_for_url(HUB + "/")

    def scene(caption, target=None, seconds=1.0):
        """Hold on a real screen; if there is a target, move a pointer to it."""
        shot = Image.open(io.BytesIO(page.screenshot())).convert("RGB")
        base = Image.new("RGB", (W, H + BAR), "#17222b")
        base.paste(shot, (0, BAR))
        ImageDraw.Draw(base).text((24, 13), caption, font=font, fill="white")
        b = page.locator(target).first.bounding_box() if target else None
        if frames:  # short cross-fade from the last scene
            last = frames[-1][0]
            frames.extend((Image.blend(last, base, t), 60) for t in (0.35, 0.7))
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

    def save_gif(name):
        keep = [f for f, ms in frames if ms > 400]
        sheet = Image.new("RGB", (W, (H + BAR) * len(keep)))
        for i, f in enumerate(keep):
            sheet.paste(f, (0, i * (H + BAR)))
        pal = sheet.quantize(128)
        q = [f.quantize(palette=pal, dither=Image.Dither.NONE) for f, _ in frames]
        q[0].save(OUT / name, save_all=True, append_images=q[1:], duration=[ms for _, ms in frames], loop=0)
        print(name, sum(ms for _, ms in frames) / 1000, "seconds")
        frames.clear()

    # GIF 1: one customer, from closed deal to finished
    sign_in("Priya Raman")
    page.goto(BOX)
    row = "tr:has-text('Harbor Foods') button"
    scene("1  Sales closes a deal in the CRM", row, 1.0)
    page.click(row)
    wait(3, "needs_review")
    page.goto(HUB)
    scene("2  The hub spots a possible duplicate and stops", "tr:has-text('Harbor') a", 1.0)
    page.goto(f"{HUB}/reviews")
    scene("3  Priya in billing compares the two records", "button:has-text('Same company')", 1.15)
    page.click("button:has-text('Same company')")
    wait(3, "completed")
    page.goto(f"{HUB}/runs/3")
    scene("4  The handoff finishes: billing linked, case opened", None, 1.05)
    page.goto(BOX)
    scene("5  All three systems now agree", None, 1.0)
    save_gif("demo.gif")

    # Fill in the rest of the story
    close(4)
    wait(4, "needs_data")
    subprocess.run([sys.executable, str(ROOT / "tools" / "seed_history.py")], check=True)
    sign_in("Sam Rivera")
    page.request.post(f"{HUB}/discover", form=DISCOVERY)
    page.request.post(f"{HUB}/launch/checks")
    for item in ("mapping", "training"):
        page.request.post(f"{HUB}/launch/sign/{item}")
    page.request.post(f"{HUB}/prove")
    while db.one("SELECT status FROM poc_runs")["status"] != "finished":
        time.sleep(0.5)
    db.run("DELETE FROM runs WHERE payload->>'opportunity_id' NOT IN (SELECT '006SBX00000000' || n FROM generate_series(1, 6) n)")  # keep test customers out of the pictures
    httpx.post(f"{BOX}/control/fault", json={"down": {"servicedesk": 1}})
    close(6)
    granite = db.one("SELECT max(id) i FROM runs")["i"]
    wait(granite, "waiting_retry")

    # The first GIF was recorded as Priya. Remove her clicks so the simulated story (billing went quiet) stays true to its data.
    db.run("DELETE FROM activity WHERE role = 'billing' AND NOT simulated")

    def still(name, path, height, width=1280):
        page.set_viewport_size({"width": width, "height": height})
        page.goto(HUB + path)
        page.screenshot(path=OUT / name)

    still("console.png", "/", 600)
    run = db.one("SELECT id FROM runs WHERE account_name = 'Granite Ridge Logistics'")["id"]
    r = page.request.post(f"{HUB}/support", form={"title": "Granite Ridge has no case yet", "severity": "2", "run_id": str(run)})
    ticket = r.url.rsplit("/", 1)[1]
    still("ticket.png", f"/support/{ticket}?draft=true", 900)
    page.request.post(f"{HUB}/support/{ticket}/note", form={"body": "Checked. Setup is finishing now.", "kind": "reply"})
    page.request.post(f"{HUB}/support/{ticket}/close", form={"root_cause": "Service desk restarted during setup", "resolution": "The hub retried and finished by itself"})
    wait(granite, "completed")
    still("discover.png", "/discover/1", 900)
    still("prove.png", "/prove", 680)
    still("launch.png", "/launch", 900)
    still("success.png", "/success", 900)
    still("settings.png", "/settings?auto=0.8&review=0.7", 640)
    db.run("UPDATE reviews SET decision = NULL WHERE run_id = 3")
    still("review.png", "/reviews", 760)
    db.run("UPDATE reviews SET decision = 'link' WHERE run_id = 3")
    page.set_viewport_size({"width": 1280, "height": 900})
    page.goto(f"{HUB}/runs/3")
    page.locator("summary").nth(4).click()
    page.screenshot(path=OUT / "run-detail.png")

    # GIF 2: the whole customer relationship
    page.set_viewport_size({"width": W, "height": H})
    for caption, path in [("Discover: is this worth doing? What would it return?", "/discover/1"), ("Prove: run the six agreed criteria for real", "/prove"),
                          ("Launch: what still blocks go-live", "/launch"), ("Support: facts attached, reply drafted", f"/support/{ticket}"), ("Succeed: billing went quiet, so call them", "/success")]:
        page.goto(HUB + path)
        scene(caption, None, 1.05)
    save_gif("lifecycle.gif")
