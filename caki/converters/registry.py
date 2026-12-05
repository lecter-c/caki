"""ConversionRegistry: resolves file selections into wheel slices and dispatches jobs."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from caki.converters.base import (
    ConversionAction,
    ConversionRequest,
    ConversionResult,
    Converter,
)

MAX_PRIMARY_SLICES = 7


@dataclass
class WheelMenuPlan:
    primary: list[ConversionAction]
    overflow: list[ConversionAction]
    summary: str


class ConversionRegistry:
    def __init__(self) -> None:
        self.converters: list[Converter] = []

    def register(self, converter: Converter) -> None:
        self.converters.append(converter)

    def _summarize(self, sources: list[Path]) -> str:
        if not sources:
            return "Dosya yok"
        if len(sources) == 1:
            name = sources[0].name
            return name if len(name) <= 22 else f"{name[:19]}..."
        return f"{len(sources)} dosya"

    def plan_wheel(
        self,
        sources: list[Path],
        favorites: dict[str, list[str]] | None = None,
    ) -> WheelMenuPlan:
        if not sources:
            return WheelMenuPlan([], [], "Dosya yok")

        seen_ids: set[str] = set()
        actions: list[ConversionAction] = []
        for conv in self.converters:
            for act in conv.actions_for(sources):
                if act.id not in seen_ids:
                    seen_ids.add(act.id)
                    actions.append(act)

        favs = favorites or {}

        def _sort_key(act: ConversionAction) -> tuple[int, int, str]:
            cat_favs = favs.get(act.category, [])
            if act.id in cat_favs:
                return (0, cat_favs.index(act.id), act.label)
            return (1, act.priority, act.label)

        actions.sort(key=_sort_key)

        if len(actions) <= MAX_PRIMARY_SLICES + 1 and len(actions) <= MAX_PRIMARY_SLICES:
            return WheelMenuPlan(actions, [], self._summarize(sources))

        if len(actions) > MAX_PRIMARY_SLICES:
            return WheelMenuPlan(
                primary=actions[:MAX_PRIMARY_SLICES],
                overflow=actions[MAX_PRIMARY_SLICES:],
                summary=self._summarize(sources),
            )

        return WheelMenuPlan(actions, [], self._summarize(sources))

    def execute(self, req: ConversionRequest) -> ConversionResult:
        if not req.sources:
            return ConversionResult(False, [], "Dönüştürülecek dosya seçilmedi.")
        for conv in self.converters:
            valid_ids = {a.id for a in conv.actions_for(req.sources)}
            if req.action_id in valid_ids:
                try:
                    return conv.convert(req)
                except Exception as exc:
                    return ConversionResult(False, [], f"Dönüştürme hatası: {exc}")
        return ConversionResult(False, [], f"Desteklenmeyen işlem: {req.action_id}")
