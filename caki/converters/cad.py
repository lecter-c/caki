"""CAD converter: DXF ↔ DWG (ODA File Converter), AutoCAD accoreconsole.exe CTB/Layout plotting, and ezdxf fallback."""

from __future__ import annotations

import shutil
import subprocess
import tempfile
from pathlib import Path

import ezdxf
from ezdxf.addons.drawing import Frontend, RenderContext
from ezdxf.addons.drawing.matplotlib import MatplotlibBackend

from caki.converters.base import (
    ConversionAction,
    ConversionRequest,
    ConversionResult,
    Converter,
)
from caki.paths import unique_output_path

CAD_EXTS = {".dxf", ".dwg"}


def _creation_flags() -> int:
    return getattr(subprocess, "CREATE_NO_WINDOW", 0)


def build_autocad_plot_script(dest: Path, fmt: str = "pdf") -> str:
    """Build an AutoCAD accoreconsole.exe -PLOT script preserving CTB plot styles and lineweights."""
    device = "DWG To PDF.pc3" if fmt == "pdf" else "PublishToWeb PNG.pc3"
    paper = "ISO full bleed A3 (420.00 x 297.00 MM)" if fmt == "pdf" else "Sun Hi-Res (1600.00 x 1280.00 Pixels)"
    lines = [
        "-PLOT",
        "Y",              # Detailed plot configuration? Yes
        "",               # Current layout / Model
        device,           # Output device
        paper,            # Paper size
        "M" if fmt == "pdf" else "P",  # Millimeters / Pixels
        "L",              # Landscape
        "N",              # Plot upside down? No
        "E",              # Plot area: Extents
        "F",              # Fit to paper
        "C",              # Center the plot
        "Y",              # Plot with plot styles (CTB/STB)? Yes
        ".",              # Keep assigned CTB plot style table
        "Y",              # Plot with lineweights? Yes
        "N",              # Shade plot / scale lineweights default
        f'"{dest}"',      # Output file path (quoted for spaces)
        "N",              # Save changes to page setup? No
        "Y",              # Proceed with plot? Yes
        "QUIT",
        "Y",
    ]
    return "\r\n".join(lines) + "\r\n"


class CadConverter(Converter):
    category = "cad"
    supported_extensions = CAD_EXTS

    def actions_for(self, sources: list[Path]) -> list[ConversionAction]:
        exts = {s.suffix.lower() for s in sources}
        if not exts or not exts.issubset(self.supported_extensions):
            return []

        if exts == {".dxf"}:
            return [
                ConversionAction("to_dwg", "DWG", "cad", ".dwg", priority=5, requires_tool="oda"),
                ConversionAction("cad_to_pdf", "PDF", "cad", ".pdf", priority=10),
                ConversionAction("cad_to_png", "PNG", "cad", ".png", priority=15),
                ConversionAction("cad_to_svg", "SVG", "cad", ".svg", priority=20),
                ConversionAction("to_dwg_2013", "DWG 2013", "cad", ".dwg", priority=25, requires_tool="oda"),
                ConversionAction("to_dwg_2010", "DWG 2010", "cad", ".dwg", priority=30, requires_tool="oda"),
            ]

        if exts == {".dwg"}:
            return [
                ConversionAction("to_dxf", "DXF", "cad", ".dxf", priority=5, requires_tool="oda"),
                ConversionAction("cad_to_pdf", "PDF", "cad", ".pdf", priority=10),
                ConversionAction("cad_to_png", "PNG", "cad", ".png", priority=15),
                ConversionAction("to_dwg_2013", "DWG 2013", "cad", ".dwg", priority=20, requires_tool="oda"),
                ConversionAction("to_dwg_2010", "DWG 2010", "cad", ".dwg", priority=25, requires_tool="oda"),
                ConversionAction("cad_to_svg", "SVG", "cad", ".svg", priority=30),
            ]

        # Mixed .dxf + .dwg
        return [
            ConversionAction("cad_to_pdf", "PDF", "cad", ".pdf", priority=10),
            ConversionAction("cad_to_png", "PNG", "cad", ".png", priority=15),
            ConversionAction("to_dwg_2013", "DWG 2013", "cad", ".dwg", priority=20, requires_tool="oda"),
        ]

    def convert(self, req: ConversionRequest) -> ConversionResult:
        act = req.action_id
        if act in ("to_dwg", "to_dxf", "to_dwg_2013", "to_dwg_2010"):
            return self._convert_via_oda(req)
        if act in ("cad_to_pdf", "cad_to_png", "cad_to_svg"):
            fmt = act.replace("cad_to_", "")
            return self._render_cad(req, fmt)
        return ConversionResult(False, [], f"Bilinmeyen CAD işlemi: {act}")

    def _run_oda_single(self, oda_path: str, src: Path, version: str, target_fmt: str, dest: Path) -> tuple[bool, str]:
        with tempfile.TemporaryDirectory(prefix="caki_oda_") as tmp:
            in_dir = Path(tmp) / "in"
            out_dir = Path(tmp) / "out"
            in_dir.mkdir()
            out_dir.mkdir()
            staged = in_dir / f"input{src.suffix.lower()}"
            shutil.copy2(src, staged)

            cmd = [
                oda_path,
                str(in_dir),
                str(out_dir),
                version,
                target_fmt,
                "0",  # Recurse: No
                "1",  # Audit: Yes
                f"*{src.suffix.lower()}",
            ]
            proc = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                creationflags=_creation_flags(),
                timeout=120,
            )
            expected_ext = ".dwg" if target_fmt == "DWG" else ".dxf"
            produced = out_dir / f"input{expected_ext}"
            if proc.returncode != 0 or not produced.exists():
                return False, f"ODA File Converter hatası ({src.name}): {proc.stderr.strip() or 'Çıktı üretilemedi'}"
            shutil.move(str(produced), str(dest))
            return True, ""

    def _convert_via_oda(self, req: ConversionRequest) -> ConversionResult:
        oda = req.tools.get("oda")
        if not oda or not oda.available or not oda.path:
            return ConversionResult(
                False,
                [],
                "DXF ↔ DWG ve sürüm düşürme için ücretsiz ODA File Converter kurulu olmalıdır. "
                "Ayarlar > Harici Araçlar bölümünden indirip yolunu seçebilirsiniz.",
            )

        act = req.action_id
        if act == "to_dwg":
            version, target_fmt, ext, suffix = req.config.dwg_version, "DWG", ".dwg", ""
        elif act == "to_dxf":
            version, target_fmt, ext, suffix = req.config.dwg_version, "DXF", ".dxf", ""
        elif act == "to_dwg_2013":
            version, target_fmt, ext, suffix = "ACAD2013", "DWG", ".dwg", "_2013"
        else:
            version, target_fmt, ext, suffix = "ACAD2010", "DWG", ".dwg", "_2010"

        outputs: list[Path] = []
        for src in req.sources:
            dest = unique_output_path(src, ext, suffix=suffix)
            ok, err = self._run_oda_single(oda.path, src, version, target_fmt, dest)
            if not ok:
                return ConversionResult(False, outputs, err)
            outputs.append(dest)

        return ConversionResult(True, outputs, f"{len(outputs)} CAD dosyası dönüştürüldü.")

    def _plot_via_autocad(self, accore: str, src: Path, dest: Path, fmt: str) -> bool:
        with tempfile.TemporaryDirectory(prefix="caki_acad_") as tmp:
            tmp_out = Path(tmp) / f"plot_out.{fmt}"
            scr = Path(tmp) / "plot.scr"
            scr.write_text(build_autocad_plot_script(tmp_out, fmt=fmt), encoding="utf-8-sig")
            proc = subprocess.run(
                [accore, "/i", str(src), "/s", str(scr)],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                creationflags=_creation_flags(),
                timeout=120,
            )
            if proc.returncode == 0 and tmp_out.exists() and tmp_out.stat().st_size > 0:
                shutil.move(str(tmp_out), str(dest))
                return True
            return False

    def _render_dxf_with_ezdxf(self, dxf_path: Path, dest: Path, fmt: str) -> None:
        from matplotlib.backends.backend_agg import FigureCanvasAgg
        from matplotlib.figure import Figure

        doc = ezdxf.readfile(str(dxf_path))
        msp = doc.modelspace()
        fig = Figure(figsize=(11.69, 8.27), dpi=200)
        FigureCanvasAgg(fig)
        ax = fig.add_axes([0, 0, 1, 1])
        ax.set_axis_off()
        ctx = RenderContext(doc)
        backend = MatplotlibBackend(ax)
        Frontend(ctx, backend).draw_layout(msp, finalize=True)
        fig.savefig(str(dest), format=fmt, dpi=200, bbox_inches="tight", pad_inches=0.1)

    def _render_cad(self, req: ConversionRequest, fmt: str) -> ConversionResult:
        accore = req.tools.get("autocad")
        oda = req.tools.get("oda")
        outputs: list[Path] = []

        for src in req.sources:
            dest = unique_output_path(src, f".{fmt}")

            # 1. Prefer AutoCAD accoreconsole.exe for PDF/PNG (preserves CTB, XREFs, Paper Space)
            if fmt in ("pdf", "png") and accore and accore.available and accore.path:
                try:
                    if self._plot_via_autocad(accore.path, src, dest, fmt):
                        outputs.append(dest)
                        continue
                except Exception:
                    pass

            # 2. Fallback: ezdxf (direct for .dxf, or via temporary ODA conversion for .dwg)
            if src.suffix.lower() == ".dxf":
                self._render_dxf_with_ezdxf(src, dest, fmt)
                outputs.append(dest)
            else:
                if not oda or not oda.available or not oda.path:
                    return ConversionResult(
                        False,
                        outputs,
                        "DWG → PDF/PNG/SVG için AutoCAD veya ODA File Converter kurulu olmalıdır. "
                        "Ayarlar > Harici Araçlar bölümünü kontrol edin.",
                    )
                with tempfile.TemporaryDirectory(prefix="caki_dwg2dxf_") as tmp:
                    tmp_dxf = Path(tmp) / f"{src.stem}.dxf"
                    ok, err = self._run_oda_single(oda.path, src, "ACAD2018", "DXF", tmp_dxf)
                    if not ok:
                        return ConversionResult(False, outputs, err)
                    self._render_dxf_with_ezdxf(tmp_dxf, dest, fmt)
                outputs.append(dest)

        return ConversionResult(True, outputs, f"{len(outputs)} CAD çıktısı ({fmt.upper()}) oluşturuldu.")
