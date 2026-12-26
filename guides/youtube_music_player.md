---
name: youtube_music_player
description: Play songs on YouTube, find YouTube videos, and control YouTube Music using the existing browser window and keyboard/mouse tools.
---

# YouTube & YouTube Music Skill

Follow these exact steps whenever the user asks to **play a song**, **find a YouTube video**, or **use YouTube Music**. Keep everything in a **single browser window** and reply in **1 short sentence**.

## 0. General Rules
- **Always reuse the existing browser window**: Prefer `open_website` or navigate inside the active tab (`press_hotkey` `ctrl+l` then `type_text` URL + Enter). Do not spawn extra windows unnecessarily.
- **Accept Cantonese, Mandarin, and English song names**: Search using the exact title/artist the user gave (e.g. `陳奕迅 浮誇`, `Eason Chan`, `lo-fi beats`).
- **Verify playback**: After clicking play, call `wait_seconds(1.5)` and `capture_screen` once to confirm the video or track is actually playing (not paused or stuck on a search list).
- **Reply briefly**: Say only 1 short sentence like `Playing <song> on YouTube Music.` or `Found <video> on YouTube.`

---

## 1. Find a YouTube Video
Use this when the user asks to *find*, *search*, or *look up* a YouTube video.

### Method A: Fast direct search (no extra clicks)
1. Call `search_web` with `site:youtube.com <query>` to get real video titles and `youtube.com/watch?v=...` links immediately.
2. To open the best matching video directly: call `open_website` with that exact `https://www.youtube.com/watch?v=...` URL.

### Method B: Open YouTube search results page
1. Build the search URL with spaces replaced by `+`:
   `https://www.youtube.com/results?search_query=<encoded_query>`
2. Call `open_website` with that URL.
3. Call `wait_seconds(2)` then `capture_screen`.
4. Read the visible results and either report the best match or click its title/thumbnail with `click_mouse`.

---

## 2. Play a Song on YouTube
Use this when the user asks to *play a song* on regular YouTube.

1. Call `search_web` with `site:youtube.com/watch <song name> <artist>` first if you want to jump straight to the song page with zero searching clicks.
2. If you get a valid `https://www.youtube.com/watch?v=...` link:
   - Call `open_website` with that URL.
   - Wait `2` seconds (`wait_seconds(2)`).
   - Call `capture_screen` to verify it is playing.
   - If the player is paused or an autoplay prompt appears, press `k` or `space` via `press_hotkey`, or click the play button.
3. Otherwise (fallback via search page):
   - Call `open_website` with `https://www.youtube.com/results?search_query=<song>+<artist>`.
   - Wait `2` seconds, call `capture_screen`.
   - Click the first relevant music/official video result (skip ads/sponsored items at the top).
   - Wait `2` seconds and `capture_screen` to confirm playback started.

### Skipping Ads & Handling Popups
- If a **Skip** / **Skip Ad** button is visible after `capture_screen`, click it with `click_mouse`.
- If a cookie/sign-in popup blocks playback, click **Dismiss** / **Not now** / **Reject all** and continue.

---

## 3. Use YouTube Music (`music.youtube.com`)
Use this when the user explicitly says **YouTube Music**, wants **music-only audio**, **albums**, **playlists**, or **liked music**.

### Play a song / artist / album on YouTube Music
1. Open the YouTube Music search page directly:
   `https://music.youtube.com/search?q=<encoded_query>`
   (If navigating in the current tab: `press_hotkey("ctrl+l")` → `type_text` URL → press `enter`.)
2. Call `wait_seconds(2.5)` then `capture_screen`.
3. Look at the **Top result** card or the **Songs** section:
   - Click the **Play** button on the Top result or click the song row/thumbnail using `click_mouse`.
   - To filter specifically for songs, playlists, or albums, click the **Songs**, **Playlists**, **Albums**, or **Artists** filter chip near the top of the results.
4. Wait `1.5` seconds and `capture_screen` to verify the bottom player bar shows the track title and advancing time / pause icon (`||`).

### Common YouTube Music Pages
- **Home**: `https://music.youtube.com/`
- **Explore / Charts**: `https://music.youtube.com/explore`
- **Library**: `https://music.youtube.com/library`
- **Liked Music playlist**: `https://music.youtube.com/playlist?list=LM`
- **Search**: `https://music.youtube.com/search?q=<query>`

### If the user wants their own playlists / liked songs
- Open `https://music.youtube.com/library` or `https://music.youtube.com/playlist?list=LM`.
- Wait `2` seconds, call `capture_screen`.
- If the browser is **not signed in**, inform the user in 1 short sentence (`Please sign in to YouTube Music first.`). Never try to enter passwords automatically.

---

## 4. Playback Controls (Keyboard Shortcuts)
Focus the YouTube / YouTube Music browser tab first if needed, then use `press_hotkey`:

| Action | YouTube | YouTube Music |
|---|---|---|
| Play / Pause | `space` or `k` | `space` |
| Next track | `shift+n` | `shift+n` |
| Previous track | `shift+p` | `shift+p` |
| Mute / Unmute | `m` | `m` |
| Seek back / forward | `left` / `right` (5s) or `j` / `l` (10s) | `left` / `right` |
| Volume up / down | `up` / `down` | `up` / `down` |
| Fullscreen | `f` | `f` |
| Miniplayer / queue | `i` | `q` (queue) |
| Toggle captions | `c` | — |
| Repeat / Shuffle | — | Click repeat/shuffle icon in bottom player bar |

*Tip*: For Windows global media control without switching windows, you can also use media keys (`playpause`, `nexttrack`, `prevtrack`, `volumeup`, `volumedown`, `volumemute`).

---

## 5. Quick Decision Flow
1. **User says "find a video about X"** → `search_web("site:youtube.com X")` → return best link or open it in the existing browser window.
2. **User says "play X on YouTube"** → `search_web("site:youtube.com/watch X")` → `open_website` direct watch URL → verify playing.
3. **User says "play X on YouTube Music" (or "play song X")** → `open_website("https://music.youtube.com/search?q=X")` → `capture_screen` → click **Play** on Top result / first song → verify bottom player bar is playing.
4. **User says "pause / next / previous / mute / louder"** → send the matching shortcut or media key immediately without searching.
