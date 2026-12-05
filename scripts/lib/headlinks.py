"""The README head link row (house style: the row under the tagline opens with «▶︎ demo video, N s») and the BUIDL
video lines.

Pure: config in, text out. Before the owner uploads the video the row holds the judge links only, so the README never
shows a dead or placeholder video link; once `submission.video_url` is set the row opens with the video and its
length. When `submission.youtube_url` is also set the YouTube copy is the main link (judges watch without
downloading), the MP4 stays next to it as a backup, and the YouTube thumbnail sits clickable under the row.
"""

import re

YOUTUBE_ID = re.compile(r"(?:youtu\.be/|[?&]v=|/shorts/|/embed/)([\w-]{11})")


def youtube_id(url):
    m = YOUTUBE_ID.search(url or "")
    return m.group(1) if m else None


def _urls(sub):
    """(main video URL, MP4 backup URL or ''). The backup only exists when both are set and differ."""
    mp4, yt = sub.get("video_url") or "", sub.get("youtube_url") or ""
    if yt and mp4 and yt != mp4:
        return yt, mp4
    return (yt or mp4), ""


def head_links(cfg, pending):
    """HTML for the head row. `pending(what)` gives the visible pending mark used everywhere else."""
    sub, links = cfg["submission"], cfg["readme"]["head_links"]
    parts = [f'<a href="{href}">{label}</a>' for label, href in links]
    url, backup = _urls(sub)
    thumb = ""
    if url:
        secs = sub.get("video_seconds")
        length = f"{int(secs)} s" if secs else pending("submission.video_seconds is empty")
        lead = f'▶︎ <a href="{url}"><b>demo video, {length}</b></a>'
        if backup:
            lead += f' (<a href="{backup}">MP4</a>)'
        parts.insert(0, lead)
        vid = youtube_id(url)
        if vid:
            thumb = (f'\n\n<p align="center"><a href="{url}"><img src="https://i.ytimg.com/vi/{vid}/maxresdefault.jpg"'
                     f' width="640" alt="Sekejap demo video"></a></p>')
    return '<p align="center">' + " · ".join(parts) + "</p>" + thumb + "\n"


def video_links(sub, missing):
    """Markdown list lines for the BUIDL «Links» section; `missing` stands in while no video is set."""
    url, backup = _urls(sub)
    if not url:
        return f"- Demo video: {missing}"
    if backup:
        return f"- Demo video (YouTube): {url}\n- Demo video (MP4 file, same film): {backup}"
    return f"- Demo video: {url}"
