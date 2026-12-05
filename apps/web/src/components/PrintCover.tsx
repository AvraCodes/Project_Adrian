/**
 * PrintCover: the title block on the PDF's cover (print only).
 *
 * Big picture: the PDF is what agencies hand to clients, so it opens like a document. The
 * report's own header does the rest on paper (logo, "Website privacy report", the site's
 * name); this adds the ruled title block below it, borrowed from the "Benchmark" direction
 * (ADR-0027): when the site was scanned, how many pages the score is based on, the
 * standard, and who prepared it. There is no running footer (M9 plan §11 F): the cover
 * and the closing "About this report" already say it is not legal advice. On screen none
 * of this shows.
 */

type PrintCoverProps = {
  scannedOn: string;
  // How many pages the score rests on; null when there is no score (a blocked site).
  pages: string | null;
  preparedBy: string;
};

export function PrintCover({ scannedOn, pages, preparedBy }: PrintCoverProps) {
  const cells: [string, string][] = [
    ["Scanned", scannedOn || "Not finished"],
    ["Standard", "DPDP Act 2023 and Rules 2025"],
  ];
  if (pages !== null) cells.splice(1, 0, ["Score based on", pages]);
  if (preparedBy.trim()) cells.push(["Prepared by", preparedBy.trim()]);
  return (
    <dl className="mt-6 hidden auto-cols-fr grid-flow-col overflow-hidden rounded-control border border-line print:grid">
      {cells.map(([label, value]) => (
        <div key={label} className="border-l border-line px-4 py-3 first:border-l-0">
          <dt className="text-label font-normal text-text-2">{label}</dt>
          <dd className="text-body-sm font-semibold">{value}</dd>
        </div>
      ))}
    </dl>
  );
}
