"""Record the README's walkthrough of the app: docs/demo.webp (shown in the README) and docs/demo.mp4.

usage: python deploy/record_demo.py [BASE_URL] [--out docs] [--channel msedge]

Record it again whenever the app changes, and commit both files. It needs a server that offers the demo
account (HEMOSCOPE_DEMO=true), such as the live site; nothing is saved there.

Every frame is a screenshot, so the video is sharp and comes out the same each time.
Needs: pip install playwright imageio-ffmpeg
"""

import argparse
import json
import subprocess  # nosec B404
import tempfile
from pathlib import Path

import imageio_ffmpeg
from playwright.sync_api import Locator, Page, sync_playwright

SIZE = {"width": 1280, "height": 800}
STEP = 0.08  # seconds a frame of movement stays up
FRONTEND = Path(__file__).parents[1] / "frontend"
LIVE = "https://hemoscope-blood-test.vercel.app"
REPORT = "Haemoglobin 10.2 g/dL\nMCV 68 fL\nRDW 16.8 %\nPlatelets 310"

# A screenshot has no pointer and no captions, so both are drawn on the page.
DRAW = """([x, y, caption, pressed]) => {
  const ns = "http://www.w3.org/2000/svg";
  let pointer = document.getElementById("demo-pointer");
  if (!pointer) {
    pointer = document.createElementNS(ns, "svg");
    pointer.id = "demo-pointer";
    pointer.setAttribute("width", "28");
    pointer.setAttribute("height", "28");
    const arrow = document.createElementNS(ns, "path");
    arrow.setAttribute("d", "M3 2 L3 22 L8.5 17 L12 25 L15.5 23.5 L12 16 L19 16 Z");
    arrow.setAttribute("fill", "#fff");
    arrow.setAttribute("stroke", "#000");
    arrow.setAttribute("stroke-width", "1.5");
    pointer.append(arrow);
    const ring = document.createElement("div");
    ring.id = "demo-ring";
    const text = document.createElement("div");
    text.id = "demo-caption";
    text.dir = "ltr";
    Object.assign(pointer.style, { position: "fixed", zIndex: 100000, pointerEvents: "none" });
    Object.assign(ring.style, { position: "fixed", width: "34px", height: "34px", margin: "-17px 0 0 -17px",
      borderRadius: "50%", border: "3px solid #f59e0b", zIndex: 99999, pointerEvents: "none" });
    Object.assign(text.style, { position: "fixed", left: "50%", bottom: "20px", transform: "translateX(-50%)",
      width: "max-content", maxWidth: "88%", padding: "12px 24px", borderRadius: "14px", textAlign: "center",
      background: "rgba(15, 23, 42, 0.94)", color: "#fff", font: "600 20px system-ui, sans-serif",
      zIndex: 99999, pointerEvents: "none" });
    document.body.append(ring, pointer, text);
  }
  const ring = document.getElementById("demo-ring");
  const text = document.getElementById("demo-caption");
  Object.assign(pointer.style, { left: x + "px", top: y + "px" });
  Object.assign(ring.style, { left: x + 2 + "px", top: y + 2 + "px", display: pressed ? "block" : "none" });
  text.textContent = caption;
  text.style.display = caption ? "block" : "none";
}"""


class Recorder:
    def __init__(self, page: Page, folder: Path):
        self.page, self.folder = page, folder
        self.frames: list[tuple[str, float]] = []
        self.pointer = (SIZE["width"] * 0.6, SIZE["height"] * 0.55)
        self.caption = ""

    def shot(self, hold: float = STEP, pressed: bool = False) -> None:
        self.page.evaluate(DRAW, [*self.pointer, self.caption, pressed])
        name = f"{len(self.frames):04d}.png"
        self.page.screenshot(path=self.folder / name)
        self.frames.append((name, hold))

    def say(self, caption: str, hold: float) -> None:
        self.caption = caption
        self.shot(hold)

    def scroll(self, y: float, steps: int = 8) -> None:
        start = self.page.evaluate("window.scrollY")
        for step in range(1, steps + 1):
            self.page.evaluate("y => window.scrollTo(0, y)", start + (y - start) * step / steps)
            self.shot()

    def show(self, target: Locator) -> None:
        """Scroll until the target is clear of the caption, then point at it."""
        target.wait_for(state="attached")
        box = target.bounding_box()
        if not 20 <= box["y"] <= SIZE["height"] - 150:
            self.scroll(max(0, self.page.evaluate("window.scrollY") + box["y"] - SIZE["height"] * 0.45))
            box = target.bounding_box()
        end = (box["x"] + min(box["width"] / 2, 90), box["y"] + box["height"] / 2)
        start = self.pointer
        for step in range(1, 7):
            eased = step / 6 * step / 6 * (3 - 2 * step / 6)
            self.pointer = tuple(a + (b - a) * eased for a, b in zip(start, end, strict=True))
            self.shot()

    def click(self, target: Locator, hold: float = 0.6, wait: Locator | None = None) -> None:
        self.show(target)
        self.shot(0.2, pressed=True)
        target.click()
        if wait:
            self.shot(0.4)  # what is on screen while it works
            wait.wait_for(timeout=120_000)
        self.page.wait_for_timeout(600)
        self.shot(hold)

    def choose(self, target: Locator, hold: float = 0.6, **option) -> None:
        # A browser's own drop-down is not part of a screenshot, so the choice is made without opening it.
        self.show(target)
        self.shot(0.2, pressed=True)
        target.select_option(**option)
        self.page.wait_for_timeout(400)
        self.shot(hold)

    def type(self, target: Locator, text: str) -> None:
        self.show(target)
        target.click()
        for end in range(2, len(text) + 2, 2):
            target.fill(text[:end])
            self.shot(0.05)

    def encode(self, out: Path) -> None:
        lines = [f"file '{name}'\nduration {hold}" for name, hold in self.frames]
        lines.append(f"file '{self.frames[-1][0]}'")  # the last hold counts only with a frame after it
        (self.folder / "frames.txt").write_text("\n".join(lines), encoding="utf-8")
        ffmpeg = [imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-v", "error", "-f", "concat", "-i", "frames.txt"]
        out = out.resolve()
        mp4 = ["-vf", "fps=15,format=yuv420p", "-c:v", "libx264", "-crf", "24", "-movflags", "+faststart"]
        webp = ["-vf", "fps=12.5,scale=960:-2:flags=lanczos", "-c:v", "libwebp_anim", "-quality", "80"]
        webp += ["-loop", "0"]
        for name, options in (("demo.mp4", mp4), ("demo.webp", webp)):
            # The program is the one imageio-ffmpeg ships; every argument is written here.
            subprocess.run([*ffmpeg, *options, str(out / name)], cwd=self.folder, check=True)  # noqa: S603  # nosec B603
            print(f"{out / name}: {(out / name).stat().st_size / 1e6:.1f} MB")


def tour(rec: Recorder, page: Page, base: str) -> None:
    main = page.get_by_role("main")

    def heading(name: str) -> Locator:
        return page.get_by_role("heading", name=name, exact=True)

    def button(name: str) -> Locator:
        return main.get_by_role("button", name=name, exact=True)

    def menu(name: str, title: str | None = None) -> None:
        link = page.get_by_role("navigation").get_by_role("link", name=name, exact=True)
        rec.click(link, wait=heading(title or name), hold=0.3)

    def down(parts: tuple[float, ...], hold: float = 1.2) -> None:
        bottom = page.evaluate("document.documentElement.scrollHeight - window.innerHeight")
        for part in parts:
            rec.scroll(bottom * part)
            rec.shot(hold)

    page.goto(base)
    heading("Read a blood test").wait_for()
    rec.say("Hemoscope: what a blood test shows, what may be hiding, and what to ask for next", 2.5)
    rec.caption = "Paste your report, or choose its PDF: it is read on your device"
    rec.type(page.get_by_label("Text of your report"), REPORT)
    rec.click(button("Read the numbers"), hold=2)
    rec.caption = "Say who it is about"
    rec.type(page.get_by_label("Age", exact=True), "52")
    rec.type(page.get_by_label("Height in cm (optional)"), "165")
    rec.type(page.get_by_label("Weight in kg (optional)"), "78")
    rec.click(button("Read my results"), wait=heading("What this blood test says"), hold=0.2)
    rec.caption = "How urgent it is, and which tests to ask your doctor for, most useful first"
    rec.show(heading("What this blood test says"))
    rec.shot(3)
    rec.caption = "What a routine test cannot see, estimated from people who had both tests"
    rec.show(page.get_by_text("What may be hiding", exact=True))
    rec.shot(3.5)

    rec.caption = "From the same numbers, the ten-year heart risk in your country"
    link = main.get_by_role("link", name="See your 10-year heart risk")
    rec.click(link, wait=heading("Heart risk in 10 years"))
    rec.type(page.get_by_label("Blood pressure, top number (mmHg)"), "142")
    rec.click(button("Work out my risk"), wait=heading("Your result"), hold=0.2)
    rec.show(heading("Your result"))
    rec.shot(3)

    rec.caption = "An account keeps results, to see what changed since the test before"
    rec.scroll(0)
    demo = page.get_by_role("button", name="Try the demo")
    rec.click(page.get_by_role("link", name="Sign in", exact=True), wait=demo)
    rec.click(demo, hold=1)
    menu("My results")
    rec.shot(2)
    down((0.5, 1.0), 2)
    rec.scroll(0)

    rec.caption = "How good is it: every screen measured on people it never saw"
    menu("How good is it")
    down((0.3, 0.65, 1.0))
    rec.scroll(0)

    rec.caption = "Light or dark, ten languages, Arabic right to left"
    menu("Read a blood test")
    rec.click(page.get_by_role("button", name="Switch to dark theme"), hold=1.5)
    rec.choose(page.get_by_label("Language"), value="ar", hold=0.2)
    page.wait_for_function("document.documentElement.dir === 'rtl'")
    page.wait_for_timeout(800)
    rec.shot(1.5)
    arabic = json.loads((FRONTEND / "src/i18n/locales/ar.json").read_text(encoding="utf-8"))
    rec.click(button(arabic["Fill in an example"]), hold=1)
    rec.type(page.locator("input[type=number]").first, "34")
    rec.click(button(arabic["Read my results"]), wait=heading(arabic["What this blood test says"]), hold=0.2)
    rec.show(heading(arabic["What this blood test says"]))
    rec.shot(3)
    rec.say("A screening aid, not a diagnosis", 3)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("base", nargs="?", default=LIVE, help="the app's address (default: the live site)")
    parser.add_argument("--out", type=Path, default=Path("docs"))
    parser.add_argument("--channel", help="use an installed browser, such as msedge or chrome")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as folder, sync_playwright() as p:
        browser = p.chromium.launch(channel=args.channel)
        context = browser.new_context(viewport=SIZE, color_scheme="light", reduced_motion="reduce")
        page = context.new_page()
        page.set_default_timeout(90_000)
        recorder = Recorder(page, Path(folder))
        tour(recorder, page, args.base)
        browser.close()
        recorder.encode(args.out)
        print(f"{len(recorder.frames)} frames, {sum(hold for _, hold in recorder.frames):.0f} seconds")


if __name__ == "__main__":
    main()
