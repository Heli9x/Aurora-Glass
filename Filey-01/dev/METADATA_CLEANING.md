# Metadata Cleaning on Upload

Status: specified, implementation pending.

This document describes the upload-time metadata cleaner for Filey. The cleaner
removes metadata that Filey does not use, while preserving the small amount of
structural stream data needed for correct playback and rendering.

## Purpose

Uploaded media often carries tags that Filey never reads: camera and GPS data,
authoring software, comments, encoder settings, ReplayGain values, chapter
titles, and similar fields. These fields can expose private information and
serve no purpose in the library.

The cleaner runs on new uploads only. It is not a general file rewriter and it
does not touch existing library records.

## Scope

- Applies to files uploaded through `POST /api/upload`.
- Applies to managed uploads only. Linked files, scanned libraries, and existing
  records are never modified.
- Does not replace `POST /api/clean`. The existing clean-library action still
  removes missing records and stale caches only.
- Custom and `other` uploads are left untouched because Filey cannot safely
  interpret arbitrary formats.
- Audio metadata is imported into Filey before the source file is cleaned, so
  tags, cover art, and lyrics remain available in the UI.

## What is removed

| Upload type | Removed |
|---|---|
| Music | ID3, Vorbis comment, MP4, APE and similar tags; embedded cover art; embedded lyrics; comments; track/disc numbers; encoder and ReplayGain fields; every other descriptive tag |
| Photos | EXIF, GPS, XMP, IPTC, ICC profile, camera and software fields, comments, embedded thumbnails, and other descriptive metadata |
| Video | Global and stream tags such as title, comment, creation time, location, and encoder fields; chapters; descriptive attachment metadata |
| Other / custom | Nothing; cleaning is skipped |

### Preserved playback data

The cleaner preserves only structural data that Filey needs to play the file
correctly:

- Video rotation / display matrix.
- Audio stream language tags used by the HLS audio-track picker.

Everything else is treated as removable metadata. For example, a cleaned video
retains its streams, language tags, and rotation, but loses its title, comment,
creation time, and chapter descriptions.

## Music import order

Music requires an extract-then-clean sequence:

1. `MediaLibrary.add_upload()` saves the uploaded file and writes its pointer.
2. `AudioService.ingest_upload()` reads embedded tags, cover art, lyrics, and
   duration into the pointer and the music asset folder.
3. `MetadataCleaner` strips all embedded metadata from the source file.
4. The media cache is invalidated and the record is re-read so size fields
   reflect the cleaned file.

Cleaning before the import would destroy the tags and artwork that Filey is
supposed to keep.

## Rescan protection

A cleaned music file no longer contains embedded defaults. Without protection, a
later `AudioService.sync_embedded()` call would overwrite the imported
`embedded` values with empty data.

Cleaned tracks therefore receive a pointer flag such as `metadata_stripped`.
`sync_embedded()` must not clear imported defaults for these tracks. A forced
rescan may refresh values only when the file actually contains new embedded
tags, for example after the administrator replaces the source file.

## API behavior

`POST /api/upload` keeps its current response shape:

```json
{
  "file": { "...": "public file record" },
  "warnings": ["metadata cleaning skipped: unsupported or corrupt media"]
}
```

- `warnings` is optional and non-fatal.
- A cleaning failure must not reject the upload. The original file is preserved
  and a warning explains why cleaning was skipped.
- Warnings are combined with existing upload warnings, such as an invalid cover
  image or ignored lyrics file.
- No new route, permission, CSRF rule, or audit event is introduced.

## Failure handling

- `ffprobe` and `ffmpeg` failures return a warning; the original file stays in
  place.
- Cleaning uses a hidden temporary file in the same directory and replaces the
  source atomically only after a successful conversion.
- Temporary files are removed on failure.
- Subprocesses run without a shell and with a timeout.
- Files are not cleaned in place if the record is not a managed upload.

## Planned implementation map

| Area | File |
|---|---|
| Cleaner service | `backend/library/metadata.py` |
| Service construction and upload route | `server.py` |
| Rescan protection | `backend/audio/service.py` |
| Upload warning display | `frontend/static/js/components/upload.js` |
| Regression tests | `tests/test_metadata.py` |
| API, frontend, and architecture docs | `dev/API.md`, `dev/FRONTEND.md`, `AGENTS.md` |

The cleaner should use `ffprobe` to inspect stream types, rotation, and audio
languages, then `ffmpeg` to remux without metadata:

- Music: map audio streams only, clear metadata and chapters, stream-copy the
  codec. This drops cover-art streams, lyrics, and all tags.
- Video: map the existing streams, clear metadata and chapters, stream-copy the
  codecs, then restore audio language tags from the probe.
- Photos: clear metadata and stream-copy the image. Re-encode only when
  orientation must be baked in or stream-copying the image fails.

## Tests

Planned coverage:

- A valid MP3 with tags, cover art, and lyrics keeps those values in Filey after
  upload, while the source file no longer contains them.
- A cleaned music track survives a forced rescan without losing its imported
  artist, album, cover, or lyrics.
- A JPEG carrying EXIF/GPS data has no metadata after upload and still renders
  through `/api/files/{id}/view` and `/api/files/{id}/thumbnail`.
- An MP4 with title/comment metadata and multiple language-tagged audio streams
  loses descriptive tags but keeps the language tags and remains streamable.
- Invalid or corrupt media uploads successfully with a cleaning warning and an
  unchanged file.
- Existing upload tests continue to pass; fake test media simply produces a
  warning when it cannot be cleaned.

Verification:

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python3 -m unittest discover -s tests -v
node --check frontend/static/js/components/upload.js
```

## Limitations

- Existing files are not cleaned retroactively.
- Custom and `other` file formats are not inspected.
- Cleaned downloads no longer contain the original descriptive tags, cover art,
  or lyrics. Filey keeps its own copies of the music values it imports.
- Photo color profiles are removed. Images that depend on a non-sRGB profile may
  render with slightly different colors after upload.
- Rotation is preserved or baked into the image so Filey previews remain
  correctly oriented; downloaded cleaned photos may no longer carry the
  original orientation tag.
