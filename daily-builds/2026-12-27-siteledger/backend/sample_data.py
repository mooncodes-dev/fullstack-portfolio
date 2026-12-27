"""SiteLedger 샘플 프로젝트 데이터 로더.

샘플 데이터는 저장소 루트의 ``samples/`` 디렉터리에 있는 JSON 파일에서
함수 호출 시점에 읽는다. 모듈 import 시에는 파일 IO를 수행하지 않는다.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

SAMPLES_DIR = Path(__file__).resolve().parent.parent / "samples"

SAMPLE_FILES = {
    "cafe_interior": "cafe_interior.json",
    "apartment_remodel": "apartment_remodel.json",
    "neighborhood_building": "neighborhood_building.json",
}

_COUNT_KEYS = (
    "bom_items",
    "unit_prices",
    "schedule_tasks",
    "schedule_deps",
    "change_orders",
    "risks",
    "vendors",
)

_cache: dict[str, dict[str, Any]] = {}


def list_sample_keys() -> list[str]:
    """UI 카드 순서대로 샘플 키 목록을 반환한다."""
    return list(SAMPLE_FILES.keys())


def load_sample(key: str) -> dict:
    """키에 해당하는 샘플 JSON을 읽어 dict로 반환한다.

    없는 키이면 ``KeyError(key)``를, 파일이 누락되면
    ``FileNotFoundError``를 발생시킨다. 반환값은 캐시와 분리된
    깊은 복사본이므로 호출자가 자유롭게 수정할 수 있다.
    """
    if key not in SAMPLE_FILES:
        raise KeyError(key)

    if key not in _cache:
        path = SAMPLES_DIR / SAMPLE_FILES[key]
        if not path.is_file():
            raise FileNotFoundError(path)
        with path.open("r", encoding="utf-8") as fh:
            data = json.load(fh)
        if not isinstance(data, dict):
            raise ValueError(f"샘플 파일의 최상위 값은 객체여야 합니다: {path}")
        _cache[key] = data

    # JSON 왕복으로 깊은 복사본을 만들어 캐시 오염을 방지한다.
    return json.loads(json.dumps(_cache[key], ensure_ascii=False))


def list_samples() -> list[dict]:
    """샘플 목록을 SAMPLE_FILES 순서대로 반환한다.

    파일이 없거나 깨진 샘플은 건너뛰고 계속 진행하며,
    예외를 전파하지 않는다.
    """
    samples: list[dict] = []
    for key in SAMPLE_FILES:
        try:
            data = load_sample(key)
        except (OSError, ValueError, KeyError):
            continue

        project = data.get("project") if isinstance(data.get("project"), dict) else {}
        counts = {
            count_key: len(data[count_key])
            if isinstance(data.get(count_key), list)
            else 0
            for count_key in _COUNT_KEYS
        }
        samples.append(
            {
                "key": data.get("key") or key,
                "name": data.get("name") or project.get("name") or key,
                "description": data.get("description") or "",
                "kind": data.get("kind") or project.get("kind") or "",
                "counts": counts,
            }
        )
    return samples


def clear_cache() -> None:
    """로드된 샘플 JSON 캐시를 비운다."""
    _cache.clear()
