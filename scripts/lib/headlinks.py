"""The README head link row (house style: the row under the tagline opens with «▶︎ demo video, N s»).

Pure: config in, HTML out. Before the owner uploads the video the row holds the judge links only, so the README never
shows a dead or placeholder video link; once `submission.video_url` is set the row opens with the video and its
length, and a YouTube URL also gets a clickable thumbnail under the row.
"""

import re

YOUTUBE_ID = re.compile(r"(?:youtu\.be/|[?&]v=|/shorts/|/embed/)([\w-]{11})")


def youtube_id(url):
    m = YOUTUBE_ID.search(url or "")
    return m.group(1) if m else None


def head_links(cfg, pending):
    """HTML for the head row. `pending(what)` gives the visible pending mark used everywhere else."""
    sub, links = cfg["submission"], cfg["readme"]["head_links"]
    parts = [f'<a href="{href}">{label}</a>' for label, href in links]
    url = sub.get("video_url") or ""
    thumb = ""
    if url:
        secs = sub.get("video_seconds")
        length = f"{int(secs)} s" if secs else pending("submission.video_seconds is empty")
        parts.insert(0, f'▶︎ <a href="{url}"><b>demo video, {length}</b></a>')
        vid = youtube_id(url)
        if vid:
            thumb = (f'\n\n<p align="center"><a href="{url}"><img src="https://i.ytimg.com/vi/{vid}/maxresdefault.jpg"'
                     f' width="640" alt="Sekejap demo video"></a></p>')
    return '<p align="center">' + " · ".join(parts) + "</p>" + thumb + "\n"
