/** The text of a PDF report, line by line, read on this device. The library is loaded only when a file is chosen. */
import workerUrl from "pdfjs-dist/legacy/build/pdf.worker.min.mjs?url";
import { msg } from "../i18n";
import { AppError } from "./errors";

const MOST_MEGABYTES = 10;
const MOST_PAGES = 10;

interface Piece {
  str: string;
  transform: number[]; // the fifth and sixth numbers are where it starts on the page
}

/** A report's table comes as loose pieces of text: those at one height are one line. */
export function toLines(pieces: Piece[]): string[] {
  const rows: { y: number; parts: { str: string; x: number }[] }[] = [];
  for (const { str, transform } of pieces) {
    if (!str.trim()) continue;
    const [x, y] = [transform[4]!, transform[5]!];
    let row = rows.find((r) => Math.abs(r.y - y) <= 3);
    if (!row) rows.push((row = { y, parts: [] }));
    row.parts.push({ str: str.trim(), x });
  }
  return rows
    .sort((a, b) => b.y - a.y) // a PDF counts height from the bottom of the page
    .map(({ parts }) => {
      const arabic = parts.some((p) => /[\u0600-\u06ff]/.test(p.str)); // read right to left
      return parts
        .sort((a, b) => (arabic ? b.x - a.x : a.x - b.x))
        .map((p) => p.str)
        .join(" ");
    });
}

export async function pdfText(file: File): Promise<string> {
  if (file.size > MOST_MEGABYTES * 1_000_000) {
    throw new AppError(msg("That file is too large. The most is {limit} MB."), { limit: MOST_MEGABYTES });
  }
  const pdfjs = await import("pdfjs-dist/legacy/build/pdf.mjs");
  pdfjs.GlobalWorkerOptions.workerSrc = workerUrl;
  const task = pdfjs.getDocument({ data: new Uint8Array(await file.arrayBuffer()) });
  try {
    const document = await task.promise;
    const lines: string[] = [];
    for (let number = 1; number <= Math.min(document.numPages, MOST_PAGES); number++) {
      const { items } = await (await document.getPage(number)).getTextContent();
      lines.push(...toLines(items.filter((item) => "str" in item)));
    }
    if (!lines.length) throw new AppError(msg("There is no text in this PDF: it is probably a scanned picture. Type the numbers instead."));
    return lines.join("\n");
  } catch (error) {
    if (error instanceof AppError) throw error;
    if (error instanceof Error && error.name === "PasswordException") {
      throw new AppError(msg("This PDF is locked with a password. Save a copy without one and choose that."));
    }
    throw new AppError(msg("This file could not be read as a PDF."));
  } finally {
    void task.destroy();
  }
}
