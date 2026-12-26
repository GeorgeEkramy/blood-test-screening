/**
 * Read the numbers out of a pasted lab report, in the browser: nothing is sent until the person has checked them.
 * One result per line, the name first, as laboratories print them; English and Arabic names.
 */
export interface Read {
  value: number;
  unit: string | null; // null: the usual unit of the test
}

// Order matters: a longer name that contains a shorter one comes first (MCH holds "haemoglobin").
const NAMES: [string, RegExp][] = [
  ["mchc", /\bmchc\b|mean corpuscular ha?emoglobin conc\w*/],
  ["mch", /\bmch\b|mean (corpuscular|cell) ha?emoglobin/],
  ["mcv", /\bmcv\b|mean (corpuscular|cell) volume/],
  ["rdw", /\brdw(-cv)?\b|red cell (distribution )?width/],
  ["mpv", /\bmpv\b|mean platelet volume/],
  ["hba1c", /\bhba1c\b|\ba1c\b|gly(cated|cosylated) ha?emoglobin|التراكمي/],
  ["hgb", /ha?emoglobin|\bhgb\b|\bhb\b|هيموجلوبين|خضاب/],
  ["hct", /ha?ematocrit|\bhct\b|\bpcv\b/],
  ["rbc", /\brbcs?\b|red (blood )?cells?( count)?|erythrocytes?|كرات الدم الحمراء/],
  ["wbc", /\bwbcs?\b|white (blood )?cells?( count)?|leu[ck]ocytes?|\btlc\b|total leu[ck]ocytic|كرات الدم البيضاء/],
  ["platelets", /platelets?( count)?|\bplt\b|الصفائح/],
  ["neutrophils", /neutrophils?|\bneut\b|segmented/],
  ["lymphocytes", /lymphocytes?|\blymph\b/],
  ["monocytes", /monocytes?|\bmono\b/],
  ["eosinophils", /eosinophils?|\beos\b/],
  ["basophils", /basophils?|\bbaso\b/],
  ["ferritin", /ferritin|فيريتين/],
  ["b12", /\bb[- ]?12\b|cobalamin|ب12/],
  ["vitamin_d", /vit(amin)?\.? ?d\b|25[- ]?oh|25[- ]?hydroxy|فيتامين د/],
  ["folate", /\bfol(ate|ic acid)\b/],
  ["tsh", /\btsh\b|thyroid stimulating/],
  ["glucose", /glucose|blood sugar|\bfbs\b|\brbs\b|السكر/],
  ["creatinine", /creatinine|الكرياتينين/],
  ["urea", /\bbun\b|urea nitrogen|blood urea|\burea\b/],
  ["uric_acid", /uric acid/],
  ["alt", /\balt\b|\bsgpt\b|alanine/],
  ["ast", /\bast\b|\bsgot\b|aspartate/],
  ["alp", /\balp\b|alkaline phosphatase/],
  ["ggt", /\bggt\b|gamma[- ]?g[lt]\w*/],
  ["bilirubin", /bilirubin,? ?(total)?|total bilirubin/],
  ["albumin", /\balbumin\b/],
  ["protein", /total protein/],
  ["sodium", /sodium|\bna\+/],
  ["potassium", /potassium|\bk\+/],
  ["chloride", /chloride/],
  ["bicarbonate", /bicarbonate|\bco2\b/],
  ["calcium", /calcium/],
  ["phosphorus", /phosph(ate|orus)/],
  ["cholesterol", /(total )?cholesterol|الكوليسترول/],
  ["triglycerides", /triglycerides?|\btg\b/],
  ["ldh", /\bldh\b|lactate dehydrogenase/],
  ["iron", /\b(serum )?iron\b|الحديد/],
];

// Lines that share a word with a test they are not.
const NOT_THESE = /binding|tibc|\bhdl\b|\bldl\b|non[- ]hdl|urine|\bindex\b|direct bilirubin|indirect|ratio|ionized/;

const UNITS: [string, RegExp][] = [
  ["g/dL", /g\/dl|gm\/dl/],
  ["g/L", /g\/l\b/],
  ["mmol/mol", /mmol\/mol/],
  ["mmol/L", /mmol\/l|meq\/l/],
  ["µmol/L", /(µ|μ|u|mic)mol\/l/],
  ["nmol/L", /nmol\/l/],
  ["pmol/L", /pmol\/l/],
  ["mg/dL", /mg\/dl/],
  ["µg/dL", /(µ|μ|u|mc)g\/dl/],
  ["µg/L", /(µ|μ|u|mc)g\/l\b/],
  ["ng/mL", /ng\/ml/],
  ["pg/mL", /pg\/ml/],
  ["L/L", /l\/l\b/],
];
// Units that only say which unit the test already uses.
const DIGITS = "٠١٢٣٤٥٦٧٨٩";
const DIFFERENTIAL = new Set(["neutrophils", "lymphocytes", "monocytes", "eosinophils", "basophils"]);
const PER_MICROLITRE = new Set(["wbc", "platelets"]);

function unitOf(key: string, rest: string): string | null | undefined {
  // An absolute count of a white cell type is not the percentage the app reads.
  if (DIFFERENTIAL.has(key) && !rest.includes("%") && /10\s*\^?\s*[39]|\/(µ|μ|u)l|k\/(µ|μ|u)l/.test(rest)) return undefined;
  const found = UNITS.find(([, pattern]) => pattern.test(rest))?.[0];
  if (key === "urea" && found === "mmol/L") return "urea mmol/L";
  // The names the server knows for the usual unit need no conversion.
  const usual: Record<string, string> = { hgb: "g/dL", mchc: "g/dL", ferritin: "ng/mL", vitamin_d: "ng/mL", b12: "pg/mL" };
  if (!found || usual[key] === found) return null;
  return found;
}

/** A number as people type it: Arabic digits, decimal comma, thousands separators. NaN when it is not one. */
export const toNumber = (text: string) => Number(plain(text.trim()) || NaN);

const plain = (text: string) =>
  text
    .replace(/[٠-٩]/g, (d) => String(DIGITS.indexOf(d)))
    .replace(/٫/g, ".")
    .replace(/(\d),(\d{3})\b/g, "$1$2") // 250,000
    .replace(/(\d),(\d)/g, "$1.$2"); // 13,5

export function readReport(text: string): Record<string, Read> {
  const out: Record<string, Read> = {};
  for (const raw of text.split(/\r?\n/)) {
    const line = plain(raw.toLowerCase());
    if (NOT_THESE.test(line)) continue;
    const found = NAMES.find(([, pattern]) => pattern.test(line));
    if (!found) continue;
    const [key, pattern] = found;
    if (out[key]) continue; // the first line of a test wins
    const match = pattern.exec(line)!;
    // The number after the name; some Arabic reports print it before.
    // A second name of the same test ("glycated haemoglobin HbA1c") holds digits that are not the result.
    const after = line
      .slice(match.index + match[0].length)
      .replace(new RegExp(pattern.source, "g"), " ")
      .replace(/\((25[- ]?oh|oh)[^)]*\)/, " ");
    const number = /-?\d+(\.\d+)?/.exec(after.replace(/10\s*\^\s*\d+|x\s*10\s*[³⁹]\S*/g, " ")) ?? /\d+(\.\d+)?/.exec(line.slice(0, match.index));
    if (!number) continue;
    let value = Number(number[0]);
    const unit = unitOf(key, after);
    if (unit === undefined) continue;
    // "7200 /µL" and "250000" are counts per microlitre; the app reads thousands.
    if (PER_MICROLITRE.has(key) && value >= (key === "wbc" ? 1000 : 10000)) value /= 1000;
    out[key] = { value, unit };
  }
  return out;
}
