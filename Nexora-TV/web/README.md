# AstraPlay web app

A standalone responsive IPTV web interface added alongside the original IPTV playlist repository. The original TypeScript scripts, stream data, workflows, tests, and license are retained.

## Run locally

Because the app fetches playlists from remote URLs, serve this folder over HTTP (opening `index.html` as a `file://` URL can block requests):

```bash
cd web
python -m http.server 4173
```

Then open http://localhost:4173.

## Features

- Responsive dark interface with animated hero artwork, channel cards, hover motion, and reduced-motion support
- Loads the public IPTV-org M3U playlist by default
- Add a custom public M3U/M3U8 playlist URL
- Search, category filters, HD/4K filters, and favourites saved in local storage
- English/Hindi interface toggle
- HLS playback through native browser support or hls.js

## Notes

- This is a playlist browser/player interface, not a provider of TV channels. Stream availability, geographic restrictions, CORS policy, and playback support depend on each third-party stream.
- Only use streams you are authorised to access. The upstream project describes its repository as a collection of publicly available channel links and provides a copyright-claim process.
- hls.js and Google Fonts are loaded from CDNs; an internet connection is required for those features.
