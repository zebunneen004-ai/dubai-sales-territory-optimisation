// The sums and the rules, with nothing about the screen. tests/test_live_page.py checks them against the Python code.
function makeRules(data) {
  const areas = Object.keys(data.areas).map(Number);
  const reps = data.reps.map((_, rep) => rep);
  const today = Object.fromEntries(areas.map((area) => [area, data.areas[area].rep]));

  function totals(plan, what) {
    const found = reps.map(() => 0);
    for (const area of areas) found[plan[area]] += data.areas[area][what];
    return found;
  }
  const average = (values) => values.reduce((a, b) => a + b, 0) / values.length;
  const gap = (values) => (Math.max(...values) - Math.min(...values)) / average(values);
  function furthest(plan) {
    const counts = totals(plan, "count"), middle = average(counts);
    return Math.max(...counts.map((count) => Math.abs(count / middle - 1)));
  }
  function inOnePiece(plan, rep) {
    const mine = areas.filter((area) => plan[area] === rep);
    const seen = new Set(mine.slice(0, 1)), queue = mine.slice(0, 1);
    while (queue.length) {
      for (const other of data.areas[queue.pop()].next) {
        if (plan[other] === rep && !seen.has(other)) { seen.add(other); queue.push(other); }
      }
    }
    return seen.size === mine.length;
  }
  // Why a plan is not allowed, or an empty text.
  function problem(plan) {
    for (const rep of reps) {
      if (!areas.some((area) => plan[area] === rep)) return data.reps[rep] + " would have no areas left";
      if (!inOnePiece(plan, rep)) return data.reps[rep] + "'s territory would be cut in two";
    }
    if (furthest(plan) > data.limit + 1e-9) return "a rep would be over " + Math.round(data.limit * 100) + "% from the average number of facilities";
    return "";
  }
  // Every rep next to this area, or who has it today, with the reason if the move is not allowed.
  function choices(plan, area) {
    const near = new Set(data.areas[area].next.map((other) => plan[other]).concat(today[area]));
    near.delete(plan[area]);
    return [...near].sort((a, b) => a - b).map((rep) => ({ rep, problem: problem({ ...plan, [area]: rep }) }));
  }
  const option = (number) => ({ ...today, ...Object.fromEntries(data.options[number].moves) });
  const changed = (plan) => areas.filter((area) => plan[area] !== today[area]);
  return { areas, reps, today, totals, average, gap, furthest, problem, choices, option, changed };
}
if (typeof module !== "undefined") module.exports = makeRules;
