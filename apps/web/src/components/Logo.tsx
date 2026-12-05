/**
 * Logo: Adrian's mark and its lockup (mark + wordmark), drawn as inline SVG (ADR-0027).
 *
 * Big picture: the mark is a soft chevron "A" with a lens in its counter: Adrian looking
 * inside a website. The chevron takes the current text colour and the lens takes the
 * accent, so both follow light and dark mode through the design tokens. The wordmark is
 * outlined Inter letters, so the logo never depends on which font the visitor has.
 *
 * Used by: SiteHeader (lockup) and the report's print cover (lockup). The favicon set in
 * src/app (icon.svg, apple-icon.tsx) is the same mark on an iris tile.
 */

// The chevron "A" on a 32-unit grid; the lens sits in its counter. Shared by both exports.
const CHEVRON = "M7 26 16 7l9 19";
const WORDMARK = "M12.1 0 542.3 -1490H887.3L1415.8 0H1114.5L859.3 -771.3Q819.2 -899.5 775.8 -1041.3Q732.3 -1183.1 677.7 -1373.9H753.4Q698 -1183.1 654.2 -1041.3Q610.3 -899.5 568.8 -771.3L305.8 0ZM331.3 -349.5V-572.9H1097V-349.5ZM1912.9 21.6Q1775.5 21.6 1672.4 -47.5Q1569.3 -116.6 1512.5 -240.5Q1455.7 -364.4 1455.7 -528.8Q1455.7 -691.4 1513.1 -815.1Q1570.5 -938.8 1673.4 -1008.2Q1776.3 -1077.6 1911.3 -1077.6Q1980.3 -1077.6 2039.5 -1058.9Q2098.6 -1040.2 2146.2 -1002.6Q2193.9 -964.9 2227.5 -907.1H2229.1V-1490H2490.2V0H2233.1V-161.6H2231.5Q2199 -100.2 2150.8 -59.4Q2102.5 -18.6 2042.4 1.5Q1982.3 21.6 1912.9 21.6ZM1975.7 -195.2Q2056.7 -195.2 2116.8 -236.4Q2177 -277.7 2210 -352.9Q2243.1 -428 2243.1 -528.8Q2243.1 -630.2 2210 -704.9Q2177 -779.7 2116.8 -820.9Q2056.7 -862.2 1975.7 -862.2Q1899.4 -862.2 1841.6 -823.4Q1783.7 -784.5 1751.7 -710.4Q1719.6 -636.2 1719.6 -528.8Q1719.6 -422 1751.7 -347.4Q1783.7 -272.9 1841.6 -234Q1899.4 -195.2 1975.7 -195.2ZM2676.2 0V-1056H2927.7V-879.7H2930.9Q2959.9 -971.6 3022.1 -1018.6Q3084.3 -1065.7 3187.2 -1065.7Q3212.6 -1065.7 3233.7 -1064.5Q3254.8 -1063.2 3270.3 -1062V-832.6Q3256 -834.5 3221.5 -837.2Q3187.1 -839.9 3149.7 -839.9Q3090.1 -839.9 3041.7 -812.5Q2993.3 -785.1 2965.3 -730.3Q2937.2 -675.5 2937.2 -593V0ZM3378.2 0V-1056H3639.2V0ZM3508.3 -1208.1Q3442.1 -1208.1 3398 -1250.2Q3353.9 -1292.3 3353.9 -1354.5Q3353.9 -1416.9 3398 -1458.6Q3442.1 -1500.3 3507.8 -1500.3Q3574.4 -1500.3 3618.6 -1458.7Q3662.7 -1417 3662.7 -1354.1Q3662.7 -1292 3618.5 -1250.1Q3574.3 -1208.1 3508.3 -1208.1ZM4148 17.2Q4042.6 17.2 3960.3 -18Q3878.1 -53.2 3830.6 -123.7Q3783.1 -194.2 3783.1 -299.2Q3783.1 -389.5 3816.8 -448.2Q3850.6 -507 3908.5 -542.3Q3966.4 -577.6 4041.3 -595.9Q4116.2 -614.3 4197.6 -622.8Q4295.4 -633.6 4352.8 -642Q4410.2 -650.4 4434.9 -667.1Q4459.6 -683.9 4459.6 -719.6V-727.2Q4459.6 -771.3 4437.1 -805Q4414.5 -838.6 4372.3 -857.7Q4330.1 -876.9 4270.8 -876.9Q4211.2 -876.9 4165.8 -857.7Q4120.4 -838.6 4093.8 -804.7Q4067.3 -770.8 4063.3 -726.5H3813.8Q3820.4 -832.6 3877.4 -911.3Q3934.4 -990 4035.9 -1033.8Q4137.4 -1077.6 4277.1 -1077.6Q4381 -1077.6 4463 -1052.8Q4545 -1028 4601.9 -981.2Q4658.7 -934.4 4688.3 -868.2Q4717.9 -802 4717.9 -719.3V0H4462V-149.2H4458Q4432.7 -101.3 4392.5 -63.6Q4352.3 -25.9 4292.6 -4.4Q4232.9 17.2 4148 17.2ZM4213.9 -173.2Q4293.8 -173.2 4349.1 -202.4Q4404.4 -231.6 4432.8 -280.5Q4461.2 -329.4 4461.2 -389.7V-502.7Q4449.2 -495.3 4426.7 -488.5Q4404.1 -481.7 4373.4 -475.3Q4342.6 -469 4306.6 -463Q4270.6 -457 4232.3 -451.4Q4179.3 -443.8 4134.7 -426.5Q4090.1 -409.2 4063.2 -379.4Q4036.3 -349.6 4036.3 -302.7Q4036.3 -262.4 4058.3 -233.3Q4080.2 -204.1 4120.1 -188.7Q4160 -173.2 4213.9 -173.2ZM5165.2 -595V0H4904.2V-1056H5160.8V-786.1H5111.3Q5162.1 -927.2 5254.8 -1002.4Q5347.5 -1077.6 5486.3 -1077.6Q5597.7 -1077.6 5682.1 -1029.5Q5766.6 -981.4 5814.1 -888.4Q5861.7 -795.4 5861.7 -660V0H5600.6V-617.1Q5600.6 -731.5 5546 -790.5Q5491.4 -849.5 5391.4 -849.5Q5326.2 -849.5 5275.1 -822.9Q5224 -796.2 5194.6 -740Q5165.2 -683.8 5165.2 -595Z";

// title is what screen readers hear. Pass title="" when the logo sits next to words that
// already say "Adrian", and it is hidden from screen readers instead.
// drawOnLoad: the header's lockup draws its mark once when the page loads (globals.css).
type LogoProps = { className?: string; title?: string; drawOnLoad?: boolean };

function a11y(title: string) {
  return title ? { role: "img", "aria-label": title } : { "aria-hidden": true };
}

/** The chevron and lens, as SVG children (no wrapper), so both exports draw the same thing. */
function MarkShapes() {
  return (
    <>
      <path
        d={CHEVRON}
        pathLength={1}
        className="mark-stroke"
        fill="none"
        stroke="currentColor"
        strokeWidth="4.4"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
      <circle cx="16" cy="21.6" r="2.7" className="mark-lens fill-accent" />
    </>
  );
}

/** The mark on its own (32 × 32 units). Size it with className (e.g. size-8). */
export function Mark({ className, title = "Adrian" }: LogoProps) {
  return (
    <svg viewBox="0 0 32 32" {...a11y(title)} className={className}>
      <MarkShapes />
    </svg>
  );
}

/** The mark followed by the word "Adrian". Set its height with className (e.g. h-6 w-auto). */
export function Lockup({ className = "", title = "Adrian", drawOnLoad = false }: LogoProps) {
  return (
    <svg viewBox="0 -120 570.6 140" {...a11y(title)} className={`${drawOnLoad ? "mark-draw" : ""} ${className}`}>
      <g transform="translate(0 -116) scale(4.125)">
        <MarkShapes />
      </g>
      <path transform="translate(175.2 0) scale(0.06711)" d={WORDMARK} fill="currentColor" />
    </svg>
  );
}
