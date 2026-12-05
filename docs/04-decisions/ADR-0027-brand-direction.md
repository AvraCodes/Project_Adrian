# ADR-0027: Brand direction "Clarity"

- Date: 2026-12-04
- Status: Accepted
- Asked Avra? Yes. Brand questions Q16–Q20 (design phase 1), answered 2026-12-04.

## Context
The v1 web app was clean but had no brand: no mark, no favicon, no sharing card, no type
scale and nothing wider than one 48 rem column. Avra's brief: "good but lacks
professionalism; the frontend is the first impression." He asked for something
Apple-*inspired* in Adrian's own way: restraint, typography first, a precise grid, calm
motion, the product as the hero, light and dark. Privacy is Adrian's first module; Security
follows in v3–v4, so the brand must not be privacy-only.

Phase 1 produced three directions (Clarity, Benchmark, Pagemap), a design audit (31
findings) and an implementation plan.

## Decision
- **Direction:** Clarity, plus Benchmark's title block on the PDF cover. No page map yet.
- **Mark:** a soft chevron "A" with a lens in its counter; on an iris tile for icons. The
  wordmark is outlined Inter, so the logo never depends on the visitor's fonts.
- **Colour:** one accent, iris `#4B44D8` (dark mode `#A5A0FF`). Red, orange, amber and green
  stay reserved for severity and results. Neutrals: white / true black pages, ink `#16161A`.
- **Type:** the system font (San Francisco on Apple devices) with Inter, self-hosted through
  `next/font`, everywhere else. Named roles (`display`, `title-1…3`, `body`, `body-sm`,
  `label`, `score`) replace raw sizes; nothing smaller than 13 px.
- **Layout:** 8-point grid; three widths (prose, content, wide); one radius per tier; one
  soft shadow, kept for the single "object" on a page (the score).
- **Dark mode** follows the system setting (no toggle). Print always uses the light values.
- **Words:** hero "Find the privacy gaps on your website before May 2027.", tagline
  "Website privacy checks for India". Brand-level names ("Adrian", the title template, the
  mark) carry no privacy-specific words.
- **Security:** a quiet "Security: coming later" tag in the report's module control and one
  line on the home page. No waitlist.
- **Operator:** the privacy page names Avra Paul, an individual, until a company is
  registered. No company name is shown anywhere. The contact shows "coming soon" until an
  address exists.

## Options considered
| Option | Advantages | Trade-offs |
| --- | --- | --- |
| A: Clarity (chosen, with the PDF title block) | Matches the brief; cheapest to build well; calm with bad news; modules are copies of one object | Least distinctive; identity rests on the mark, the score object and the copy |
| B: Benchmark | Most ownable; official-document PDF; bilingual type | Further from the brief; web fonts to load |
| C: Pagemap | Most distinctive report; fits security | Dense; can alarm founders; most build work |

## Consequences
- Tokens stay the only source of colour (ADR-0009 still holds); dark mode is a second set
  of values for the same tokens, so components never use `dark:` classes.
- No new dependencies: `next/font` and `next/og` ship with Next.js. One Inter TTF (OFL) is
  committed for the sharing image only and is never sent to visitors.
- A professional identity designer can replace the mark later by swapping one SVG and
  re-rendering the icon files.
- When Security ships, the home hero and meta description become "website privacy and
  security checks"; the score object gains a module prop (plan §10).
