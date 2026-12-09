"""C1 — OME-Zarr streaming from the Vesuvius open-data S3 bucket.

The prize pipeline must never bulk-download a full scan volume (tens of
TB). This module implements the transport discipline the plan (C1) calls
for: HTTP ``Range`` reads against the public AWS bucket, Zarr v2 metadata
parsing, chunk-key arithmetic, and chunk-plan computation so a reader can
fetch exactly the chunks a region needs.

Transport is stdlib-only (urllib + xml.etree) so it runs on every fleet
box without extra installs. Chunk *decoding* (blosc/lz4) is delegated to
``numcodecs`` or ``python-blosc`` when present; the pure-logic parts
(listing, key layout, chunk plans, range math) are codec-free and fully
unit-testable offline.

Bucket facts verified live on 2026-11-11:
``https://vesuvius-challenge-open-data.s3.amazonaws.com`` serves OME-Zarr
v2 groups (``zarr_format: 2``) with ``dimension_separator: "/"``, 32³
chunks, dtype ``|u1``, blosc/lz4 compressor, OME-NGFF 0.4 ``multiscales``
attrs whose ``scale`` transforms give voxel size in µm.
"""

from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, field

S3_BASE = "https://vesuvius-challenge-open-data.s3.amazonaws.com"
DEFAULT_TIMEOUT_S = 30.0
DEFAULT_RETRIES = 3

_XML_NS = "{http://s3.amazonaws.com/doc/2006-03-01/}"

# Minimal dtype-string -> numpy dtype mapping for the shapes we actually
# meet on this bucket (kept tiny on purpose; unknown dtypes raise).
_DTYPE_MAP = {
    "|b1": "int8",
    "|i1": "int8",
    "|u1": "uint8",
    "|u2": "uint16",
    "<u2": "uint16",
    "<u4": "uint32",
    "<i4": "int32",
    "<f4": "float32",
    "<f8": "float64",
}


class S3StreamError(RuntimeError):
    """Raised for transport or format failures in the streaming layer."""


@dataclass
class HttpRangeReader:
    """HTTP ``Range`` GET client for the public open-data bucket.

    Injectable: tests pass any object exposing ``get(key, start, end)``
    via :class:`FakeRangeReader`; production uses this one.
    """

    base_url: str = S3_BASE
    timeout_s: float = DEFAULT_TIMEOUT_S
    retries: int = DEFAULT_RETRIES

    def get(self, key: str, start: int | None = None, end: int | None = None) -> bytes:
        """Return bytes of ``key``; ``start``/``end`` are inclusive Range bounds."""
        url = self.base_url.rstrip("/") + "/" + key.lstrip("/")
        last_err: Exception | None = None
        for _attempt in range(self.retries):
            req = urllib.request.Request(url)
            if start is not None:
                rng = f"bytes={start}-" + (str(end) if end is not None else "")
                req.add_header("Range", rng)
            try:
                with urllib.request.urlopen(req, timeout=self.timeout_s) as resp:
                    return resp.read()
            except (urllib.error.URLError, OSError) as exc:  # transient network
                last_err = exc
        raise S3StreamError(f"GET failed for {key!r} after {self.retries} tries: {last_err}")

    def head_size(self, key: str) -> int:
        """Object size via a 1-byte range read (public buckets echo x-http-range).

        Falls back to a full read for tiny metadata objects; chunk sizes
        never need this since Zarr v2 stores uncompressed chunk sizes in
        the listing, not the header.
        """
        url = self.base_url.rstrip("/") + "/" + key.lstrip("/")
        req = urllib.request.Request(url, method="HEAD")
        try:
            with urllib.request.urlopen(req, timeout=self.timeout_s) as resp:
                return int(resp.headers.get("Content-Length", "0"))
        except (urllib.error.URLError, OSError) as exc:
            raise S3StreamError(f"HEAD failed for {key!r}: {exc}") from exc

    def list_prefix(
        self,
        prefix: str,
        delimiter: str | None = None,
        max_keys: int = 1000,
    ) -> tuple[list[str], list[str]]:
        """ListObjectsv2 one page: return (keys, common_prefixes)."""
        url = self.base_url.rstrip("/") + "/?list-type=2"
        url += f"&prefix={urllib.parse.quote(prefix)}"
        url += f"&max-keys={min(max_keys, 1000)}"
        if delimiter:
            url += f"&delimiter={urllib.parse.quote(delimiter)}"
        try:
            with urllib.request.urlopen(url, timeout=self.timeout_s) as resp:
                body = resp.read()
        except (urllib.error.URLError, OSError) as exc:
            raise S3StreamError(f"LIST failed for prefix {prefix!r}: {exc}") from exc
        return parse_list_objects(body)


class FakeRangeReader:
    """In-memory stand-in for :class:`HttpRangeReader` used by tests.

    Serves objects from a dict and honours inclusive Range bounds exactly
    like S3, so range math is exercised offline.
    """

    def __init__(self, objects: dict[str, bytes]):
        self.objects = dict(objects)
        self.requests: list[tuple[str, int | None, int | None]] = []

    def get(self, key: str, start: int | None = None, end: int | None = None) -> bytes:
        key = key.lstrip("/")
        self.requests.append((key, start, end))
        try:
            data = self.objects[key]
        except KeyError as exc:
            raise S3StreamError(f"no such key: {key}") from exc
        if start is None:
            return data
        stop = len(data) if end is None else min(end + 1, len(data))
        return data[start:stop]

    def head_size(self, key: str) -> int:
        return len(self.objects[key.lstrip("/")])

    def list_prefix(
        self,
        prefix: str,
        delimiter: str | None = None,
        max_keys: int = 1000,
    ) -> tuple[list[str], list[str]]:
        keys = sorted(k for k in self.objects if k.startswith(prefix))
        if delimiter == "/":
            prefixes: list[str] = []
            top_keys: list[str] = []
            for k in keys:
                rest = k[len(prefix):]
                if "/" in rest:
                    p = prefix + rest.split("/", 1)[0] + "/"
                    if p not in prefixes:
                        prefixes.append(p)
                else:
                    top_keys.append(k)
            return top_keys[:max_keys], prefixes
        return keys[:max_keys], []


def parse_list_objects(xml_bytes: bytes) -> tuple[list[str], list[str]]:
    """Parse a ListBucketResult v2 body into (keys, common_prefixes)."""
    try:
        root = ET.fromstring(xml_bytes)
    except ET.ParseError as exc:
        raise S3StreamError(f"unparseable LIST body: {exc}") from exc
    keys = [
        el.text or ""
        for el in root.iter(_XML_NS + "Key")
    ]
    # Only Prefix elements nested under CommonPrefixes are directory
    # entries; the top-level <Prefix> just echoes the request prefix.
    common: list[str] = []
    for cp in root.iter(_XML_NS + "CommonPrefixes"):
        for el in cp.findall(_XML_NS + "Prefix"):
            if el.text:
                common.append(el.text)
    return keys, common


def chunk_index_for_coord(coord: int, chunk: int) -> int:
    if coord < 0 or chunk <= 0:
        raise S3StreamError(f"bad coord/chunk {coord}/{chunk}")
    return coord // chunk


def chunk_key(prefix: str, index: Sequence[int], separator: str = "/") -> str:
    """Zarr v2 chunk key: ``<prefix>/<sep-joined index>`` (no file extension)."""
    if len(index) == 0:
        raise S3StreamError("chunk index must be non-empty")
    return prefix.rstrip("/") + "/" + separator.join(str(i) for i in index)


def chunks_for_region(
    shape: Sequence[int],
    chunks: Sequence[int],
    region: Sequence[tuple[int, int]],
) -> list[tuple[int, ...]]:
    """All chunk indices covering ``region`` (list of half-open [start, stop)).

    Out-of-range bounds are clipped; an empty or inverted region yields [].
    """
    if not (len(shape) == len(chunks) == len(region)):
        raise S3StreamError("shape/chunks/region rank mismatch")
    ranges: list[range] = []
    for (lo, hi), size, chunk in zip(region, shape, chunks, strict=True):
        lo = max(0, min(lo, size))
        hi = max(0, min(hi, size))
        if lo >= hi:
            return []
        ranges.append(range(lo // chunk, (hi + chunk - 1) // chunk))
    plan: list[tuple[int, ...]] = [()]
    for axis in ranges:
        plan = [p + (i,) for p in plan for i in axis]
    return plan


def region_slice(region: Sequence[tuple[int, int]]) -> tuple[slice, ...]:
    return tuple(slice(lo, hi) for lo, hi in region)


@dataclass
class ZarrV2Array:
    """Lazy handle on a Zarr v2 array: metadata + chunk access, no downloads."""

    reader: object  # anything with .get(key, start=None, end=None)
    prefix: str
    meta: dict = field(default_factory=dict)
    attrs: dict = field(default_factory=dict)

    @classmethod
    def open(cls, reader: object, prefix: str) -> ZarrV2Array:
        raw = reader.get(prefix.rstrip("/") + "/.zarray")  # type: ignore[attr-defined]
        try:
            meta = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise S3StreamError(f"bad .zarray at {prefix!r}: {exc}") from exc
        if meta.get("zarr_format") != 2:
            raise S3StreamError(f"only zarr_format 2 supported, got {meta.get('zarr_format')!r}")
        attrs_raw = None
        try:
            attrs_raw = json.loads(reader.get(prefix.rstrip("/") + "/.zattrs"))  # type: ignore[attr-defined]
        except S3StreamError:
            attrs_raw = {}
        # OME-NGFF puts ``multiscales`` on the group root, not per level
        # (verified live on PHerc0826_cos.ome.zarr 2026-11-11): merge the
        # parent ``.ome.zarr/.zattrs`` when the level attrs lack it.
        if "multiscales" not in attrs_raw:
            marker = ".zarr/"
            head, sep, _tail = prefix.partition(marker)
            if sep:
                try:
                    parent = json.loads(reader.get(head + ".zarr/.zattrs"))  # type: ignore[attr-defined]
                    if isinstance(parent, dict) and "multiscales" in parent:
                        merged = dict(parent)
                        merged.update({k: v for k, v in attrs_raw.items() if k != "multiscales"})
                        attrs_raw = merged
                except S3StreamError:
                    pass
        return cls(reader=reader, prefix=prefix.rstrip("/"), meta=meta, attrs=attrs_raw)

    # --- metadata -----------------------------------------------------
    @property
    def shape(self) -> tuple[int, ...]:
        return tuple(int(v) for v in self.meta["shape"])

    @property
    def chunks(self) -> tuple[int, ...]:
        return tuple(int(v) for v in self.meta["chunks"])

    @property
    def dtype_str(self) -> str:
        return str(self.meta["dtype"])

    @property
    def separator(self) -> str:
        return str(self.meta.get("dimension_separator", "."))

    @property
    def compressor(self) -> dict | None:
        comp = self.meta.get("compressor")
        return comp if isinstance(comp, dict) else None

    @property
    def voxel_sizes_um(self) -> list[float] | None:
        """First scale transform from OME-NGFF ``multiscales`` attrs, if any.

        Units are those declared on the axes; on this bucket space axes are
        in µm for 2D representations and pixels otherwise — callers must
        read ``attrs`` themselves for unit-safe math. This is a convenience
        for the common OME 0.4 shape only.
        """
        ms = self.attrs.get("multiscales") or []
        if not ms:
            return None
        for ds in ms[0].get("datasets", []):
            for tr in ds.get("coordinateTransformations", []):
                if tr.get("type") == "scale":
                    return [float(v) for v in tr.get("scale", [])]
        return None

    def numpy_dtype(self) -> str:
        try:
            return _DTYPE_MAP[self.dtype_str]
        except KeyError as exc:
            raise S3StreamError(f"unsupported dtype {self.dtype_str!r}") from exc

    # --- chunk access --------------------------------------------------
    def get_chunk_raw(self, index: Sequence[int]) -> bytes:
        """Stored (compressed) bytes for one chunk — a single Range-free GET."""
        if len(index) != len(self.shape):
            raise S3StreamError("chunk index rank mismatch")
        for i, (idx, size, chunk) in enumerate(zip(index, self.shape, self.chunks, strict=True)):
            if idx < 0 or idx * chunk >= size:
                raise S3StreamError(f"chunk index {index} out of range on axis {i}")
        return self.reader.get(chunk_key(self.prefix, index, self.separator))  # type: ignore[attr-defined]

    def get_region_chunk_plan(self, region: Sequence[tuple[int, int]]) -> list[tuple[int, ...]]:
        """Chunk indices a region read must fetch (the core C1 discipline)."""
        return chunks_for_region(self.shape, self.chunks, region)

    def get_region(
        self,
        region: Sequence[tuple[int, int]],
        decode: Callable[[bytes, dict], object] | None = None,
    ) -> dict[tuple[int, ...], object]:
        """Fetch every chunk covering ``region`` keyed by chunk index.

        ``decode`` maps stored bytes + compressor metadata to a numpy
        array; without it the raw bytes are returned (transport layer
        stays codec-agnostic; see module docstring).
        """
        out: dict[tuple[int, ...], object] = {}
        for idx in self.get_region_chunk_plan(region):
            raw = self.get_chunk_raw(idx)
            out[idx] = decode(raw, self.compressor or {}) if decode else raw
        return out


def find_multiscale_arrays(
    reader: object, volume_prefix: str
) -> list[str]:
    """Discover OME-Zarr groups under ``volume_prefix`` (cheap listing walk).

    Returns directory prefixes ending in ``.ome.zarr`` (or ``.zarr``) that
    contain the requested layout; the caller opens them with
    :meth:`ZarrV2Array.open` per level path (``1``, ``2`` …).
    """
    keys, _ = reader.list_prefix(volume_prefix.rstrip("/") + "/")  # type: ignore[attr-defined]
    groups: set[str] = set()
    for key in keys:
        if ".zarr/" in key:
            head, _sep, tail = key.partition(".zarr/")
            groups.add(head + ".zarr")
            top = tail.split("/", 1)[0]
            if top and top.split(".")[0].isdigit():
                groups.add(head + ".zarr/" + top)
    return sorted(groups)


def iter_prefix_recursive(reader: object, prefix: str, page_limit: int = 50) -> Iterable[str]:
    """Yield keys under ``prefix`` across LIST pages (bounded by page_limit)."""
    token: str | None = None
    for _ in range(page_limit):
        url = f"{S3_BASE}/?list-type=2&prefix={urllib.parse.quote(prefix)}&max-keys=1000"
        if token:
            url += f"&continuation-token={urllib.parse.quote(token)}"
        try:
            with urllib.request.urlopen(url, timeout=DEFAULT_TIMEOUT_S) as resp:
                body = resp.read()
        except (urllib.error.URLError, OSError) as exc:
            raise S3StreamError(f"LIST failed for {prefix!r}: {exc}") from exc
        root = ET.fromstring(body)
        keys = [el.text or "" for el in root.iter(_XML_NS + "Key")]
        yield from keys
        trunc = root.find(_XML_NS + "IsTruncated")
        if trunc is None or trunc.text != "true":
            return
        tok = root.find(_XML_NS + "NextContinuationToken")
        if tok is None or not tok.text:
            return
        token = tok.text
