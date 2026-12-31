# AgriLink client

The React 19 and Vite website for AgriLink, in JavaScript with Tailwind CSS 4 and TanStack Query. The
[main README](../README.md) covers the whole project, the server and the settings.

## Run it

```sh
npm install
cp .env.example .env      # VITE_API_URL points at the server on port 5000
npm run dev
```

## Checks

```sh
npm run lint
npm test
npm run build
```

## Layout

- `src/pages/`: one file per screen, with the admin screens in `pages/admin/`
- `src/components/`: the parts they share
- `src/config/api.js`: the server's addresses and `apiRequest`
- `src/context/`, `src/hooks/`: sign-in, theme, the feed and posts waiting to be sent
- `src/services/register-sw.js`, `public/sw.js`: installing and offline use
- `src/test/`: test helpers and the app's tests

Everything named `VITE_` is readable in the published page, so passwords and secret keys belong on the server.
