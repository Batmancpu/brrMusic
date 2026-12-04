const { guard } = require("./_guard");

// Album counterpart of apple-artist.js. iTunes search finds the album for the
// pasted artist and album name, the lookup endpoint gives its track list, and
// the album's music.apple.com page is read (best effort) for Apple's own colour.
// The web preview is drawn from this the way the app draws AlbumHero.
const UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36";
const COVER_PX = 1000;
const TTL = 6 * 60 * 60 * 1000;
const cache = new Map();

// Case, accents and punctuation do not make two names different; "$" reads as "s".
function matchKey(name) {
  return String(name || "")
    .toLowerCase()
    .replace(/\$/g, "s")
    .normalize("NFD")
    .replace(/[^\p{L}\p{N}]/gu, "");
}

async function getText(url) {
  const r = await fetch(url, { headers: { "User-Agent": UA }, signal: AbortSignal.timeout(8000) });
  if (!r.ok) return null;
  return r.text();
}

function coverUrl(url) {
  const s = String(url || "");
  const re = /\d+x\d+bb\.(jpg|png)$/;
  return re.test(s) ? s.replace(re, COVER_PX + "x" + COVER_PX + "bb.jpg") : "";
}

// Apple's colours are six hex digits with no prefix.
function hex(s) {
  return /^[0-9a-fA-F]{6}$/.test(String(s || "")) ? "#" + String(s).toLowerCase() : null;
}

function findColours(node) {
  if (Array.isArray(node)) {
    for (const v of node) {
      const f = findColours(v);
      if (f) return f;
    }
  } else if (node && typeof node === "object") {
    const d = node.artwork && node.artwork.dictionary;
    if (d && hex(d.bgColor)) return { bg: hex(d.bgColor), key: hex(d.textColor1) };
    for (const k of Object.keys(node)) {
      const f = findColours(node[k]);
      if (f) return f;
    }
  }
  return null;
}

async function coloursOf(link) {
  try {
    const page = String(link || "").split("?")[0];
    if (!/^https:\/\/music\.apple\.com\//.test(page)) return null;
    const html = await getText(page);
    if (!html) return null;
    const marker = html.indexOf('id="serialized-server-data"');
    if (marker < 0) return null;
    const start = html.indexOf(">", marker) + 1;
    const end = html.indexOf("</script>", start);
    if (start <= 0 || end < 0) return null;
    return findColours(JSON.parse(html.slice(start, end)));
  } catch (error) {
    return null;
  }
}

async function tracksOf(id) {
  try {
    const text = await getText("https://itunes.apple.com/lookup?id=" + id + "&entity=song&limit=200");
    if (!text) return [];
    return (JSON.parse(text).results || [])
      .filter((r) => r.wrapperType === "track" && r.trackName)
      .sort((a, b) => (a.discNumber || 1) - (b.discNumber || 1) || (a.trackNumber || 0) - (b.trackNumber || 0))
      .slice(0, 8)
      .map((r) => ({ name: String(r.trackName), explicit: r.trackExplicitness === "explicit" }));
  } catch (error) {
    return [];
  }
}

async function lookup(artist, album, wantId) {
  const ak = matchKey(artist);
  const bk = matchKey(album);
  const text = await getText(
    "https://itunes.apple.com/search?term=" + encodeURIComponent(artist + " " + album) + "&entity=album&limit=15"
  );
  if (!text) throw new Error("search_failed");
  const results = JSON.parse(text).results || [];
  const ranked = [];
  for (const r of results) {
    if (r.wrapperType !== "collection" || !(Number(r.collectionId) > 0)) continue;
    const rk = matchKey(r.artistName);
    const nk = matchKey(r.collectionName);
    if (!ak || !bk || !rk || !(rk.includes(ak) || ak.includes(rk))) continue;
    let rank = -1;
    if (nk === bk) rank = 0;
    else if (Math.min(nk.length, bk.length) >= 4 && (nk.startsWith(bk) || bk.startsWith(nk))) rank = 1;
    if (rank >= 0) ranked.push({ rank, r });
  }
  ranked.sort((a, b) => a.rank - b.rank);
  const candidates = ranked.slice(0, 5).map(({ r }) => ({
    id: Number(r.collectionId),
    name: r.collectionName,
    artist: r.artistName,
    genre: r.primaryGenreName || "",
    year: String(r.releaseDate || "").slice(0, 4),
    cover: coverUrl(r.artworkUrl100),
    link: r.collectionViewUrl || ""
  }));
  if (!candidates.length) return { candidates: [], idx: -1, art: null };

  const idx = wantId ? Math.max(0, candidates.findIndex((c) => c.id === wantId)) : 0;
  const pick = candidates[idx];
  if (!pick.cover) return { candidates, idx, art: null };
  const [tracks, colours] = await Promise.all([tracksOf(pick.id), coloursOf(pick.link)]);
  return {
    candidates,
    idx,
    art: {
      cover: pick.cover,
      bg: colours ? colours.bg : null,
      key: colours ? colours.key : null,
      tracks
    }
  };
}

module.exports = async (req, res) => {
  res.setHeader("Cache-Control", "no-store");
  if (!guard(req, res, "apple-album", 30, 60 * 1000)) return;
  if (req.method !== "GET") {
    res.status(405).json({ error: "method_not_allowed" });
    return;
  }
  const artist = String((req.query && req.query.artist) || "").trim().slice(0, 120);
  const album = String((req.query && req.query.album) || "").trim().slice(0, 160);
  const wantId = Number((req.query && req.query.id) || 0) || 0;
  if (!artist || !album) {
    res.status(400).json({ error: "name_required" });
    return;
  }
  const id = matchKey(artist) + "|" + matchKey(album) + "|" + wantId;
  const hit = cache.get(id);
  if (hit && Date.now() - hit.at < TTL) {
    res.status(200).json({ ok: true, ...hit.data });
    return;
  }
  try {
    const data = await lookup(artist, album, wantId);
    const out = {
      idx: data.idx,
      candidates: data.candidates.map((c) => ({
        id: c.id, name: c.name, artist: c.artist, genre: c.genre, year: c.year
      })),
      art: data.art
    };
    cache.set(id, { at: Date.now(), data: out });
    if (cache.size > 300) cache.delete(cache.keys().next().value);
    res.status(200).json({ ok: true, ...out });
  } catch (error) {
    res.status(502).json({ error: "lookup_failed" });
  }
};