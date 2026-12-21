"use client";

type Props = {
  fitReasons: string[];
  gaps: string[];
  unknowns: string[];
};

function EligibilityList({
  title,
  items,
  className,
}: {
  title: string;
  items: string[];
  className: string;
}) {
  if (items.length === 0) return null;
  return (
    <div className="space-y-1">
      <p className={`text-xs font-medium ${className}`}>{title}</p>
      <ul className="list-disc space-y-0.5 pl-4 text-xs text-muted-foreground" role="list">
        {items.map((item) => (
          <li key={item}>{item}</li>
        ))}
      </ul>
    </div>
  );
}

export function ScholarshipMatchEligibility({ fitReasons, gaps, unknowns }: Props) {
  if (fitReasons.length === 0 && gaps.length === 0 && unknowns.length === 0) {
    return null;
  }

  return (
    <div className="mt-2 space-y-2 border-t pt-2">
      <EligibilityList title="Why it fits" items={fitReasons} className="text-emerald-700 dark:text-emerald-400" />
      <EligibilityList title="Gaps" items={gaps} className="text-amber-700 dark:text-amber-400" />
      <EligibilityList
        title="Not in published data"
        items={unknowns}
        className="text-muted-foreground"
      />
    </div>
  );
}