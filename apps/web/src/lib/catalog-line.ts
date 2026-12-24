type CatalogCounts = {
  universities: number;
  open_scholarships: number;
};

function plural(count: number, singular: string, many: string): string {
  return `${count} ${count === 1 ? singular : many}`;
}

export function catalogLine(counts: CatalogCounts | null): string {
  if (!counts) return "Search universities and open scholarships in one catalog";
  return `${plural(counts.universities, "university", "universities")} and ${plural(
    counts.open_scholarships,
    "open scholarship",
    "open scholarships",
  )} in the catalog`;
}
