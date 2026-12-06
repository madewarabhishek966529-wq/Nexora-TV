# Frequently Asked Questions

### My favorite channel is not on the playlist.

Start by asking your community for help (a discussion board or chat). Someone may already have a working link that simply has not been added yet. Keep in mind that not every TV channel is available online.

### Are you planning to include Video On Demand (VOD) in the playlists?

No. Zapline only deals with live channels.

### Why is a channel in the database but not in the playlists?

The database is a catalogue of all known TV channels. Only channels that have at least one working stream link appear in the playlists.

### Can I add a radio broadcast?

Yes, if it is a [visual radio](https://en.wikipedia.org/wiki/Visual_radio) where video and audio are shown at the same time.

### Why don't you accept links to Xtream Codes servers?

Xtream Codes streams tend to be unstable and their links often expire quickly, so it is easier to exclude them from the start than to hunt for expired ones every day. See [Xtream Codes](docs/xtream-codes.md).

### Do I need to install anything besides Python?

No. Zapline has **no third-party runtime dependencies**; it needs Python 3.10 or newer.

### Is this the same as iptv-org/iptv?

It is a Python re-implementation of the tooling around that project's data format. The playlists in `streams/` are the same format, and the channel database is read from the same public JSON API by default. See [Porting notes](docs/porting-notes.md).
