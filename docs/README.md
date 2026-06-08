# Auth101 documentation site

React + Vite site that renders project docs from MDX.

## Development

```bash
cd docs
npm install
npm run dev
```

## Content

Documentation pages live in `src/docs/`. The dashboard renders them via MDX
imports (see `src/pages/dashboard.tsx`).

Current pages:

- `getting-started.mdx` - install, backend setup, HTTP endpoints, TypeScript client

## Build

```bash
npm run build
```
