"""Load MIDV-2020 template annotations (VIA format) into simple records.

Every document is keyed by (doc_type, index). Never key by filename alone:
all ten types reuse 00.jpg-99.jpg, which caused v1's 100% train/test leak.
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path

DOC_TYPES = (
    "alb_id", "aze_passport", "esp_id", "est_id", "fin_id",
    "grc_passport", "lva_passport", "rus_internalpassport", "srb_passport", "svk_id",
)


@dataclass(frozen=True)
class Box:
    x: int
    y: int
    w: int
    h: int

    def expand(self, pad: int, width: int, height: int) -> Box:
        x0, y0 = max(0, self.x - pad), max(0, self.y - pad)
        x1, y1 = min(width, self.x + self.w + pad), min(height, self.y + self.h + pad)
        return Box(x0, y0, x1 - x0, y1 - y0)


@dataclass(frozen=True)
class Field:
    name: str
    value: str
    box: Box


@dataclass(frozen=True)
class Document:
    doc_type: str
    index: int
    image_path: Path
    fields: dict[str, Field] = field(default_factory=dict, compare=False, hash=False)

    @property
    def doc_id(self) -> str:
        """Stable group id used for splits: the type is part of the key."""
        return f"{self.doc_type}/{self.index:02d}"

    @property
    def mrz_lines(self) -> tuple[str, str] | None:
        l0, l1 = self.fields.get("mrz_line0"), self.fields.get("mrz_line1")
        if l0 and l1 and l0.value and l1.value:
            return l0.value, l1.value
        return None


def load_templates(root: Path) -> Iterator[Document]:
    """Yield every template document under `root` (the extracted templates.tar)."""
    root = Path(root)
    for doc_type in DOC_TYPES:
        ann = json.loads((root / "annotations" / f"{doc_type}.json").read_text(encoding="utf-8"))
        meta = ann["_via_img_metadata"]
        for rec in meta.values():
            filename = rec["filename"]
            index = int(Path(filename).stem)
            fields: dict[str, Field] = {}
            for region in rec["regions"]:
                sa, ra = region["shape_attributes"], region["region_attributes"]
                if sa.get("name") != "rect":
                    continue
                name = ra.get("field_name", "")
                fields[name] = Field(
                    name=name,
                    value=ra.get("value", ""),
                    box=Box(int(sa["x"]), int(sa["y"]), int(sa["width"]), int(sa["height"])),
                )
            yield Document(
                doc_type=doc_type,
                index=index,
                image_path=root / "images" / doc_type / filename,
                fields=fields,
            )
