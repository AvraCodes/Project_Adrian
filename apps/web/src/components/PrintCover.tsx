/**
 * PrintCover: the title block at the top of the PDF (print only).
 *
 * Big picture: the PDF is what agencies hand to clients, so it opens like a document:
 * Adrian's logo, "Website privacy report", the site, and a ruled title block (borrowed from
 * the "Benchmark" direction, ADR-0027) with the scan date, pages checked, the standard and
 * who prepared it. It also sets a running footer on every page (site, date, "not legal
 * advice", page numbers) where the browser supports page margin boxes; others skip it.
 * On screen none of this shows.
 */
import { Lockup } from "./Logo";

type PrintCoverProps = {
  site: string;
  scannedOn: string;
  pages: string;
  preparedBy: string;
};

/**
 * The running footer as a print stylesheet. Site names and dates contain no quotes. Page
 * margin boxes can't read our CSS variables, so the grey (text-2) is written out here.
 */
function runningFooter(site: string, scannedOn: string): string {
  const left = `${site}, ${scannedOn}. Adrian finds gaps. It is not legal advice.`.replace(/"/g, "");
  return `@page { @bottom-left { content: "${left}"; font: 9pt -apple-system, sans-serif; color: #5c5d66; }
    @bottom-right { content: counter(page) " of " counter(pages); font: 9pt -apple-system, sans-serif; color: #5c5d66; } }`;
}

export function PrintCover({ site, scannedOn, pages, preparedBy }: PrintCoverProps) {
  const cells: [string, string][] = [
    ["Scanned", scannedOn || "Not finished"],
    ["Pages", pages],
    ["Standard", "DPDP Act 2023 and Rules 2025"],
  ];
  if (preparedBy.trim()) cells.push(["Prepared by", preparedBy.trim()]);
  return (
    <div className="mb-10 hidden space-y-6 print:block">
      <style media="print">{runningFooter(site, scannedOn)}</style>
      <Lockup className="h-7 w-auto text-text" />
      <div className="space-y-1">
        <p className="text-body text-text-2">Website privacy report</p>
        <p className="text-title-1 break-words">{site}</p>
      </div>
      <dl className="grid auto-cols-fr grid-flow-col overflow-hidden rounded-control border border-line">
        {cells.map(([label, value]) => (
          <div key={label} className="border-l border-line px-4 py-3 first:border-l-0">
            <dt className="text-label font-normal text-text-2">{label}</dt>
            <dd className="text-body-sm font-semibold">{value}</dd>
          </div>
        ))}
      </dl>
    </div>
  );
}
