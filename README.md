# Endstep Tournaments

Static tournament archive for GitHub Pages.

Public site: https://tiagopenacho.github.io/endstep/

## What the site shows

- The main menu lists every format, then Endstep, Stream, and Videos
- Each format page lists every finished tournament in that format
- Each tournament page shows the top cut when the event had elimination rounds
- Every round is listed, with match video links when a video is uploaded

## Update the page

```
python build_data.py
python publish_site.py
```

That rebuild also runs after a tournament finishes, and again after a video is uploaded so new links appear. The public GitHub site is pushed after each of those updates.

## GitHub Pages

The repository is `TiagoPenacho/endstep`. In the repository settings, open Pages and publish from the `main` branch, root folder.
