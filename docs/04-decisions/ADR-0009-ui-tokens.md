# ADR-0009: Hand-written UI with design tokens

- Date: 2026-12-02
- Status: Accepted
- Asked Avra? He asked for a basic, clean, easily modifiable v1 frontend with no AI slop.

## Context
v1 must look trustworthy and simple; v2 will get a real brand. We want restyling to be cheap.

## Decision
About ten small hand-written components with Tailwind classes that read CSS variables from
`styles/tokens.css`. No component library, no animation library, no icon pack beyond a few
inline SVGs.

## Options considered
| Option | Advantages | Trade-offs |
| --- | --- | --- |
| Hand-written + tokens (chosen) | Distinct look, tiny bundle, one-file restyle | A bit more work for complex widgets |
| shadcn/ui | Fast, accessible primitives | Recognisable default look; many files to maintain |
| MUI / Chakra | Complete kits | Heavy, opinionated, hard to make look custom |

## Consequences
If v2 needs complex widgets (dialogs, comboboxes), adopt headless primitives (e.g. Radix)
then — styled with the same tokens.
