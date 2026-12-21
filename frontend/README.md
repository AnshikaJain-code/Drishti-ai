# DRISHTI AI Frontend

## API configuration

The frontend uses `VITE_API_BASE_URL` for backend requests. It defaults to
`http://localhost:8000/api/v1`. Copy `.env.example` to `.env.local` and set
the URL for the environment you are running. Do not add credentials or tokens
to frontend environment files.

Authentication uses the backend signup, login, and user-profile endpoints.
JWTs are stored in `sessionStorage` only and are cleared when the session ends;
passwords are never persisted by the frontend. `sessionStorage` remains
accessible to JavaScript running on this origin, so this does not prevent an
XSS vulnerability from stealing an active token. The frontend does not use
HttpOnly cookies because the current backend returns JWTs in its response body.

## Development

Run `npm run dev`, `npm run build`, and `npm run lint` from this directory.

## Vite template notes

The project uses React, TypeScript, Vite, Tailwind CSS, and Oxlint.

Currently, two official plugins are available:

- [@vitejs/plugin-react](https://github.com/vitejs/vite-plugin-react/blob/main/packages/plugin-react) uses [Oxc](https://oxc.rs)
- [@vitejs/plugin-react-swc](https://github.com/vitejs/vite-plugin-react/blob/main/packages/plugin-react-swc) uses [SWC](https://swc.rs/)

## React Compiler

The React Compiler is not enabled on this template because of its impact on dev & build performances. To add it, see [this documentation](https://react.dev/learn/react-compiler/installation).

## Expanding the Oxlint configuration

If you are developing a production application, we recommend enabling type-aware lint rules by installing `tsrs` and editing `.oxlintrc.json`:

```json
{
  "$schema": "./node_modules/oxlint/configuration_schema.json",
  "plugins": ["react", "typescript", "oxc"],
  "options": {
    "typeAware": true
  },
  "rules": {
    "react/rules-of-hooks": "error",
    "react/only-export-components": ["warn", { "allowConstantExport": true }]
  }
}
```

See the [Oxlint rules documentation](https://oxc.rs/docs/guide/usage/linter/rules) for the full list of rules and categories.
