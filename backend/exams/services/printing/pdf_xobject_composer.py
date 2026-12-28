"""
Low-level pypdf Form XObject composer with lossless stream deduplication
and a bounded thread-safe LRU cache of parsed Master Base PdfReaders.
"""
from __future__ import annotations

from collections import OrderedDict
import hashlib
import io
import threading
from typing import Optional

import pypdf
from pypdf.generic import (
    ArrayObject,
    DecodedStreamObject,
    DictionaryObject,
    EncodedStreamObject,
    FloatObject,
    IndirectObject,
    NameObject,
    NumberObject,
    StreamObject,
)

_PARSED_MASTER_CACHE: OrderedDict[str, tuple[pypdf.PdfReader, list[int]]] = OrderedDict()
PARSED_MASTER_LOCK = threading.Lock()
_PARSED_MASTER_MAX = 64


def fast_clone_dedup(obj, writer: pypdf.PdfWriter, seen_refs: dict, seen_streams: dict):
    """Clone PDF objects into `writer` while preserving ALL StreamObjects and deduplicating identical streams."""
    if isinstance(obj, IndirectObject):
        key = (id(obj.pdf), obj.idnum)
        if key in seen_refs:
            return seen_refs[key]
        new_obj = fast_clone_dedup(obj.get_object(), writer, seen_refs, seen_streams)
        if isinstance(new_obj, EncodedStreamObject) and len(new_obj._data) > 256:
            meta = tuple(sorted((str(k), repr(v)) for k, v in new_obj.items() if k != "/Length"))
            skey = (len(new_obj._data), hashlib.sha256(new_obj._data).digest(), meta)
            existing = seen_streams.get(skey)
            if existing is not None:
                seen_refs[key] = existing
                return existing
            ref = writer._add_object(new_obj)
            seen_refs[key] = ref
            seen_streams[skey] = ref
            return ref
        ref = writer._add_object(new_obj)
        seen_refs[key] = ref
        return ref
    if isinstance(obj, StreamObject):
        if isinstance(obj, EncodedStreamObject):
            st: StreamObject = EncodedStreamObject()
            st._data = obj._data
        else:
            st = DecodedStreamObject()
            st.set_data(obj.get_data())
        for k, v in obj.items():
            st[k] = fast_clone_dedup(v, writer, seen_refs, seen_streams)
        return st
    if isinstance(obj, DictionaryObject):
        d = DictionaryObject()
        for k, v in obj.items():
            if k in ("/Parent", "/StructParents", "/B"):
                continue
            d[k] = fast_clone_dedup(v, writer, seen_refs, seen_streams)
        return d
    if isinstance(obj, ArrayObject):
        return ArrayObject(fast_clone_dedup(x, writer, seen_refs, seen_streams) for x in obj)
    return obj


def page_to_shared_form_xobject(
    writer: pypdf.PdfWriter,
    base_page: pypdf.PageObject,
    seen_refs: Optional[dict] = None,
    seen_streams: Optional[dict] = None,
):
    """Register `base_page` ONCE in `writer` as a compressed PDF Form XObject sharing deduplicated assets."""
    s_refs = seen_refs if seen_refs is not None else {}
    s_streams = seen_streams if seen_streams is not None else {}

    raw_contents = base_page.get("/Contents")
    c_obj = raw_contents.get_object() if hasattr(raw_contents, "get_object") else raw_contents
    if isinstance(c_obj, EncodedStreamObject):
        form_xobj = fast_clone_dedup(c_obj, writer, s_refs, s_streams)
    else:
        content_obj = base_page.get_contents()
        raw_data = content_obj.get_data() if content_obj is not None else b""
        tmp = DecodedStreamObject()
        tmp.set_data(raw_data)
        form_xobj = tmp.flate_encode()

    mb = base_page.mediabox
    form_xobj[NameObject("/Type")] = NameObject("/XObject")
    form_xobj[NameObject("/Subtype")] = NameObject("/Form")
    form_xobj[NameObject("/FormType")] = NumberObject(1)
    form_xobj[NameObject("/BBox")] = ArrayObject([
        FloatObject(float(mb.left)), FloatObject(float(mb.bottom)),
        FloatObject(float(mb.right)), FloatObject(float(mb.top)),
    ])
    resources = base_page.get("/Resources")
    form_xobj[NameObject("/Resources")] = (
        fast_clone_dedup(resources, writer, s_refs, s_streams) if resources is not None else DictionaryObject()
    )
    if base_page.get("/Group") is not None:
        form_xobj[NameObject("/Group")] = fast_clone_dedup(base_page.get("/Group"), writer, s_refs, s_streams)
    return writer._add_object(form_xobj)


def place_form_xobject_under_page(
    writer: pypdf.PdfWriter, target_page: pypdf.PageObject, xobj_ref, xobj_key: str
) -> None:
    """Attach `xobj_ref` to `target_page` resources and paint it underneath overlay content."""
    res_ref = target_page.get("/Resources")
    if res_ref is None:
        res_dict = DictionaryObject()
        target_page[NameObject("/Resources")] = res_dict
    else:
        res_dict = res_ref.get_object() if hasattr(res_ref, "get_object") else res_ref

    xobj_container = res_dict.get("/XObject")
    if xobj_container is None:
        xobj_dict = DictionaryObject()
        res_dict[NameObject("/XObject")] = xobj_dict
    else:
        xobj_dict = xobj_container.get_object() if hasattr(xobj_container, "get_object") else xobj_container

    xobj_dict[NameObject(f"/{xobj_key}")] = xobj_ref

    ov_contents = target_page.get_contents()
    ov_bytes = ov_contents.get_data() if ov_contents is not None else b""
    stream = DecodedStreamObject()
    prefix = f"q /{xobj_key} Do Q\n".encode("ascii")
    stream.set_data(prefix + (b"q\n" + ov_bytes + b"\nQ\n" if ov_bytes else b""))
    target_page[NameObject("/Contents")] = writer._add_object(stream.flate_encode())


def is_blank_spillover_page(page: pypdf.PageObject) -> bool:
    """Detect an empty trailing page caused by 0.01px CSS height sub-pixel rounding."""
    if (page.extract_text() or "").strip():
        return False
    res = page.get("/Resources")
    res_obj = res.get_object() if hasattr(res, "get_object") else (res or {})
    if res_obj.get("/XObject"):
        return False
    contents = page.get_contents()
    raw = contents.get_data() if contents is not None else b""
    return len(raw.strip()) < 140


def get_parsed_master_reader(tpl_hash: str, pdf_b: bytes) -> tuple[pypdf.PdfReader, list[int]]:
    """Cache parsed `PdfReader` + valid page indices in memory so envelopes 2..53 skip re-parsing."""
    entry = _PARSED_MASTER_CACHE.get(tpl_hash)
    if entry is not None:
        _PARSED_MASTER_CACHE.move_to_end(tpl_hash)
        return entry
    reader = pypdf.PdfReader(io.BytesIO(pdf_b))
    indices = list(range(len(reader.pages)))
    while len(indices) > 1 and is_blank_spillover_page(reader.pages[indices[-1]]):
        indices.pop()
    _PARSED_MASTER_CACHE[tpl_hash] = (reader, indices)
    while len(_PARSED_MASTER_CACHE) > _PARSED_MASTER_MAX:
        _PARSED_MASTER_CACHE.popitem(last=False)
    return reader, indices
