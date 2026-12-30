---
name: spendly-ui-designer
description: Designs and builds UI pages and components for Spendly, a personal expense tracker (Flask + Jinja2 + vanilla CSS). Use whenever the user says "design the X page", "create UI for X", "build a component for X", "redesign X" or "improve X" about Spendly, or asks for any Spendly screen, layout, styling or visual polish, even without naming Spendly when the project is clearly Spendly.
---

# Spendly UI Designer

Build production-ready UI that looks like it already belongs in Spendly: minimal, clean fintech style, clear hierarchy.

## Inputs
Page or component name (required). Constraints, data and visual references (optional).

## 1. Read the existing design first
Read `CLAUDE.md`, `templates/base.html`, `static/css/style.css`, and the template and CSS closest to the request (`profile.*` for dashboards, cards and tables; `add_expense.*` for forms).
The code is the source of truth; the notes below may be out of date.
If you cannot read the files and have no screenshots, ask for photos of the existing design before writing code. If only minor details are unclear, state your assumption and continue.

## 2. Design rules
- Colors: use the `:root` tokens in `static/css/style.css` (`--ink*`, `--paper*`, `--accent*`, `--danger*`, `--border*`) and zero hardcoded `#` hex literals in page CSS. No new random colors.
- Type: `--font-display` (DM Serif Display) for page titles, `--font-body` (DM Sans) for everything else.
- Radius: `--radius-sm` for inputs and buttons, `--radius-md` for cards.
- Cards: `--paper-card`, 1px `--border`, soft shadow like `0 2px 8px rgba(0,0,0,0.04)`.
- Spacing: 8px grid (4px half-steps allowed) for new CSS. Do not restyle existing classes just to fit it.
- Reuse existing classes (`.btn-primary`, `.btn-ghost`, `.form-group`, `.form-input`, `.flash-*`) before adding new ones.
- Money: show ₹, use `font-variant-numeric: tabular-nums`, right-align amounts in tables.
- Responsive: use `var(--max-width)` for dashboard/profile pages with side-by-side panels on laptop/iPad viewports; stack grids below `820px`/`600px`, ensure 360px support, and scroll tables inside their own wrapper.
- Include empty, error, hover and keyboard-focus states where they apply.

## 3. Icons
Use Lucide (or inline Heroicons SVG if the file already uses them), only where an icon adds meaning. Icon-only buttons need an `aria-label`.
Lucide is not assumed to be installed. If `base.html` lacks it, add before `{% block scripts %}`:
```html
<script src="https://unpkg.com/lucide@0.468.0/dist/umd/lucide.min.js"></script>
<script>lucide.createIcons();</script>
```

## 4. Stack rules
- Templates extend `base.html`; internal links use `url_for()`.
- Page styles go in `static/css/<page>.css`, linked in `{% block head %}`. No inline styles, except a computed value such as a bar width.
- Vanilla JS only. No React, Tailwind, Bootstrap or new packages.
- Split repeated markup into Jinja includes or macros.
- UI work only: do not add routes or database logic unless asked. List the variables the template expects.
- Auth redirect consistency: signed-in users visiting `/login` or `/register` redirect to `/profile`.

## 5. Output
1. **UI structure**: 2 to 5 bullets covering layout, key sections and important UX decisions.
2. **Code**: each file separate and labelled with its path, minimal boilerplate. If you can edit the repo, edit the files and summarise instead of pasting everything.
3. **Integration note**: route, variables and any `base.html` change.

## Avoid
Generic or dated UI, unstructured code dumps, clutter, gradients and heavy shadows, mixed styles.