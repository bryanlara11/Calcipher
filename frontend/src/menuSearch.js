// Filtering inside one restaurant's menu, with the same rules as the Search tab: words match
// anywhere in a name ("chicken" finds "McChicken"), words of three letters or fewer match whole
// words ("pie" skips "piece"), and piece counts match however they are written ("2pc", "2-pc",
// "2 pcs", "2 pieces"). Every typed word must match the name, serving or menu note.
const normalize = text => String(text ?? "")
  .normalize("NFKD").replace(/[̀-ͯ]/g, "")
  .toLowerCase()
  .replace(/(\d+)\s*[-.‐‑–—]?\s*(?:pieces?|pcs?)\b\.?/g, "$1pc")
  .replace(/[^a-z0-9]+/g, " ")
  .trim();

const escape = word => word.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");

export function menuMatcher(query) {
  const words = normalize(query).split(" ").filter(Boolean);
  if (!words.length) return () => true;
  const tests = words.map(word => /^\d+pc$/.test(word) || word.length <= 3
    ? new RegExp(`\\b${escape(word)}(?:e?s)?\\b`)
    : new RegExp(escape(word)));
  return item => {
    const text = normalize([item.food_item, item.serving_size, item.menu_note].filter(Boolean).join(" "));
    return tests.every(test => test.test(text));
  };
}
