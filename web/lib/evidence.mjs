// evidence.mjs -- helpers for the /evidence page. No imports.

export function percent(x) {
  return Math.round(x * 100) + "%";
}

export function systemRows(split) {
  const order = ["engine", "keyword", "never"];
  const names = { engine: "Heard", keyword: "Keyword search", never: "Never plays" };
  return order.map((key) => {
    const sys = split.systems[key];
    const [low, high] = sys.interval95;
    return {
      name: names[key],
      right: sys.right,
      n: split.n,
      interval: percent(low) + " to " + percent(high),
      wrong: sys.wrong_clip,
      missed: sys.missed,
      falseCard: sys.false_card,
    };
  });
}

export function splitTitle(name) {
  if (name === "dev") return "Dev questions (used while building)";
  if (name === "test") return "Test questions (scored once, at the end)";
  return name;
}
