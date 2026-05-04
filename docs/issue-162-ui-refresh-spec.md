# Issue 162 UI Refresh Spec

## Direction

- Visual language: efficient and professional, with restrained warm feedback for risk and planning moments.
- Structure: keep the existing information architecture and page routes.
- Containers: prefer light surfaces, separators, and typography over large cards and decorative gradients.
- Lists: task, Today, and planning items should read as borderless rows with hover-only secondary actions.
- Priority: desktop density first, with mobile preserving the same hierarchy and always-visible row actions where hover is unavailable.

## Tokens

- Background: `#f7f7f4` for app chrome, `#ffffff` for work surfaces.
- Border: `#e0dfd8` for normal separators, `#e7e5dd` for row dividers.
- Text: `#1d1d1b` primary, `#64645d` secondary, `#8b8a82` metadata.
- Brand: `#335cff` only for primary actions, active states, and snap/drop feedback.
- Status: semantic colors only for success, danger, warning, and task status badges.
- Radius: 8-14px, with large rounded panels avoided for normal rows.
- Shadow: only popovers, modals, and floating capture use elevated shadows.
- Motion: 150ms for hover, focus, menu, and drag feedback.

## Component Rules

- Primary buttons are solid brand color, not gradients.
- Ghost buttons use neutral fills and become slightly darker on hover.
- Navigation active states use a light brand background plus an inset left accent.
- List rows are separated by 1px dividers, not individual cards.
- Secondary row actions are hidden until hover or focus on desktop.
- Modals and popovers remain light containers with the only meaningful elevation.
- Capacity and timeline bars use flat semantic fills instead of gradients.

## Page Rules

- Tasks page keeps the three-region layout but reduces sidebar and list container weight.
- Task detail sections read as divided groups: summary, time plan, and execution settings.
- Today keeps the task pool plus timeline relationship, with clearer drop and snap feedback.
- Drift warnings use warm light panels and action-first buttons.
- Planning proposals should lead with accept, reject, feedback, and preview states before explanations.
- Planning agenda uses day columns with row-like entries and compact inline metadata.

## Acceptance Checklist

- No large decorative gradients remain in core task, Today, and planning surfaces.
- Task and planning lists use separator-first row styling.
- Primary actions are visually consistent across pages.
- Hover-only secondary actions stay accessible through focus and mobile visibility.
- Timeline drag, snap line, and drop states remain visually clear.
- Mobile layout remains single-column where desktop has side-by-side planning or Today panels.
