#!/usr/bin/env python3
"""발표자료 수정3용 지도 2장 (슬라이드 6, 7).

피드백: 슬라이드 6·7 지도의 범례·글씨가 발표 화면에서 안 보임.
  - 슬라이드 6: 핵심 사각 34구간이 몰린 곳(기장 장안읍 14 · 기장읍 5 · 원도심 14 = 33구간)만 잘라 크게
  - 슬라이드 7: 영문 지명 없는 배경지도 + 한글 구·군 이름 직접 표기, 슬라이드에 넣을 크기(인치)로 그려 글씨 크기 = 화면 pt

원본 폴더(통합완료 데이터 관련/, 해안사각지대_기상위험도_통합지도/, 기존CCTV_조정_2단계안/, 보고서용_신규후보지50_지도/)는
읽기만 한다. 출력은 이 폴더의 PNG.

배경지도
  - 슬라이드 6 확대 패널: Esri World Imagery(위성)를 흑백으로 바꾸고 밝게. 지명 없음
    (Esri 회색 지도는 부산에서 zoom 14 이상 미제공, OSM 타일은 자동 요청 차단)
  - 슬라이드 7 전체 지도: Esri World Light Gray Canvas의 바탕(Base)만, 지명(Reference) 레이어는 쓰지 않음

실행 (geopandas·contextily·matplotlib 필요):  python make_slide_maps.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import contextily as cx
import geopandas as gpd
import matplotlib

matplotlib.use("Agg")
import matplotlib.patheffects as pe
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib import font_manager
from matplotlib.lines import Line2D

HERE = Path(__file__).resolve().parent
SRC = HERE.parents[2] / "소스코드및데이터 관련"
sys.path.insert(0, str(SRC / "해안사각지대_기상위험도_통합지도" / "tools"))
from plot_blind_map_weather import COLORS, DIRECTION_STYLES, ISLAND_COLOR, VS_DIR, load  # noqa: E402

CORE34_CSV = SRC / "기존CCTV_조정_2단계안" / "core34_segments_status.csv"
DIRECTION_CSV = SRC / "해안사각지대_기상위험도_통합지도" / "outputs" / "top50_sites_direction_classified.csv"
ESRI_IMG = "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}"
ESRI_BASE = "https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Light_Gray_Base/MapServer/tile/{z}/{y}/{x}"
WEB = 3857
DPI = 300

FONT_DIR = Path.home() / "Library" / "Fonts"
for name in ("Pretendard-Regular.otf", "Pretendard-SemiBold.otf", "Pretendard-Bold.otf"):
    font_manager.fontManager.addfont(str(FONT_DIR / name))
plt.rcParams.update({"font.family": "Pretendard", "axes.unicode_minus": False})

INK, MUTED = "#111827", "#4B5563"
RED, PURPLE, STAR, CCTV = "#C62828", "#6A1B9A", "#FFC107", "#1E3A8A"
SEA = "#D0CFD4"  # Esri Light Gray Base 바다 색
HALO = [pe.withStroke(linewidth=2.6, foreground="white")]


def web_bounds(b5186):
    x0, y0, x1, y1 = b5186
    return gpd.GeoSeries(gpd.points_from_xy([x0, x1], [y0, y1]), crs=5186).to_crs(WEB).total_bounds


def ll(lon, lat):
    p = gpd.GeoSeries(gpd.points_from_xy([lon], [lat]), crs=4326).to_crs(WEB).iloc[0]
    return p.x, p.y


def frame(ax):
    ax.set_xticks([])
    ax.set_yticks([])
    ax.set_xlabel("")
    ax.set_ylabel("")
    for s in ax.spines.values():
        s.set_edgecolor("#9CA3AF")
        s.set_linewidth(0.8)


def imagery_gray(ax, b, zoom):
    """위성 타일 → 흑백 → 밝게. 지명 레이어가 없어 영문 혼용이 없다."""
    img, ext = cx.bounds2img(b[0], b[1], b[2], b[3], zoom=zoom, source=ESRI_IMG)
    g = img[..., :3].astype(float) @ np.array([0.299, 0.587, 0.114])
    g = 255 - (255 - g) * 0.38
    ax.imshow(g, extent=ext, cmap="gray", vmin=0, vmax=255, interpolation="lanczos", zorder=0)
    ax.set_xlim(b[0], b[2])
    ax.set_ylim(b[1], b[3])


def scale_bar(ax, b, meters, label):
    x0, y0, x1, y1 = b
    # EPSG:3857 축척 보정 (위도 35.1~35.3)
    k = 1 / np.cos(np.radians(35.2))
    L = meters * k
    px, py = x1 - (x1 - x0) * 0.05 - L, y0 + (y1 - y0) * 0.06
    ax.plot([px, px + L], [py, py], color=INK, lw=2.2, solid_capstyle="butt", zorder=12)
    ax.text(px + L / 2, py + (y1 - y0) * 0.025, label, ha="center", va="bottom", fontsize=8, color=INK,
            path_effects=HALO, zorder=12)


def read_sites():
    sites = gpd.read_file(VS_DIR / "viewshed_results.gpkg", layer="new_sites_ranked_trackB_weights")
    sites = sites[(sites["baseline"] == "original_360") & (sites["rank"] <= 50)]
    types = pd.read_csv(DIRECTION_CSV, encoding="utf-8-sig")[["candidate_id", "camera_direction_type"]]
    sites = sites.merge(types, on="candidate_id", how="left", validate="1:1")
    assert len(sites) == 50 and sites["camera_direction_type"].notna().all()
    return sites.to_crs(WEB)


# ───────────────────────── 슬라이드 6: 핵심 사각 34구간 확대
PANELS6 = {
    # key: (제목, EPSG:5186 범위, zoom, 축척막대 m)
    "A": ("기장군 장안읍", (407_560, 304_520, 410_090, 306_280), 16, 500),
    "B": ("기장군 기장읍", (402_540, 293_150, 404_480, 294_050), 16, 300),
    "C": ("원도심 (중·동·서·영도·남구)", (382_350, 274_150, 393_950, 283_150), 14, 2000),
}
LABELS6 = {  # 원도심 패널 구 이름 (경도, 위도)
    "중구": (129.030, 35.0985), "동구": (129.050, 35.1225), "서구": (129.002, 35.0700),
    "영도구": (129.062, 35.0730), "남구": (129.096, 35.1185),
}


def slide6(seg, obs, sites, core):
    W, H = 6.50, 3.42
    fig = plt.figure(figsize=(W, H), dpi=DPI)
    fig.patch.set_facecolor("white")
    leg_h = 0.40
    gap = 0.06
    lw_col = 2.62
    top = H
    boxes = {
        "A": [0, leg_h + gap + 1.17 + gap, lw_col, top - (leg_h + gap + 1.17 + gap)],
        "B": [0, leg_h + gap, lw_col, 1.17],
        "C": [lw_col + gap, leg_h + gap, W - lw_col - gap, top - leg_h - gap],
    }
    seg_w = seg.to_crs(WEB)
    core_w = seg_w[seg_w["segment_id"].isin(core["segment_id"])].merge(
        core[["segment_id", "cctv_count_500m"]], on="segment_id")
    obs_w = obs.to_crs(WEB)
    for key, (title, b5186, zoom, sb) in PANELS6.items():
        x, y, w, h = boxes[key]
        ax = fig.add_axes([x / W, y / H, w / W, h / H])
        b = web_bounds(b5186)
        imagery_gray(ax, b, zoom)
        seg_w.plot(ax=ax, color="#6B7280", linewidth=1.0, zorder=2)
        inb = lambda g: g.cx[b[0]:b[2], b[1]:b[3]]  # noqa: E731
        o = inb(obs_w)
        ax.scatter(o.geometry.x, o.geometry.y, s=9, c=CCTV, edgecolors="white", linewidths=0.4, zorder=3)
        c = inb(core_w)
        c.plot(ax=ax, color=RED, linewidth=4.0, zorder=4, capstyle="round")
        cen = c.geometry.centroid
        two_d = (c["cctv_count_500m"] > 0).values
        r = 70 if key == "C" else 120
        if key == "C":  # 원도심은 구간이 짧아 빨간 원으로 위치를 표시
            ax.scatter(cen.x[~two_d], cen.y[~two_d], s=r, facecolors="none", edgecolors=RED, linewidths=1.6,
                       zorder=5)
        ax.scatter(cen.x[two_d], cen.y[two_d], s=r, facecolors="none", edgecolors=PURPLE, linewidths=2.0, zorder=5)
        s = inb(sites)
        ax.scatter(s.geometry.x, s.geometry.y, s=150 if key != "C" else 110, marker="*", c=STAR,
                   edgecolors="#3F3F46", linewidths=0.7, zorder=6)
        if key == "C":
            for name, (lon, lat) in LABELS6.items():
                px, py = ll(lon, lat)
                ax.text(px, py, name, fontsize=10, fontweight="bold", color=INK, ha="center", va="center",
                        path_effects=HALO, zorder=7)
        scale_bar(ax, b, sb, f"{sb / 1000:g} km" if sb >= 1000 else f"{sb} m")
        frame(ax)
        n = len(c)
        ax.text(0.015, 0.975, f" {key}  {title} · {n}구간 ", transform=ax.transAxes, fontsize=10,
                fontweight="bold", color="white", va="top", ha="left", zorder=12,
                bbox=dict(boxstyle="square,pad=0.22", fc=INK, ec="none"))
    # 범례 (한 줄)
    lax = fig.add_axes([0, 0, 1, leg_h / H])
    lax.axis("off")
    items = [
        (Line2D([0], [0], color=RED, lw=4), "핵심 사각 구간"),
        (Line2D([0], [0], marker="o", ls="", mfc="none", mec=PURPLE, mew=2, ms=9), "그중 500m 안 CCTV 있음(2D상 '안전')"),
        (Line2D([0], [0], marker="*", ls="", mfc=STAR, mec="#3F3F46", ms=13), "신규 50곳"),
        (Line2D([0], [0], marker="o", ls="", mfc=CCTV, mec="white", ms=5), "기존 CCTV"),
    ]
    lax.legend([i[0] for i in items], [i[1] for i in items], loc="center left", ncol=4, frameon=False,
               fontsize=9.5, handlelength=1.6, columnspacing=1.1, handletextpad=0.45, borderaxespad=0.1)
    out = HERE / "slide6_핵심사각34_확대지도.png"
    fig.savefig(out, dpi=DPI, facecolor="white")
    plt.close(fig)
    print("saved", out)


# ───────────────────────── 슬라이드 7: 신규 50곳 전체 지도
ZOOM7 = int(__import__("os").environ.get("ZOOM7", 11))  # 12에서는 바탕에 영문 강 이름(Nakdong River)이 보임
MAIN7 = (364_000, 268_300, 412_700, 308_200)
LABELS7 = {  # 구·군 이름 (경도, 위도, 정렬)
    "강서구": (128.905, 35.135, "center"), "사하구": (128.955, 35.103, "center"),
    "서구": (129.008, 35.108, "center"), "중·동구": (129.050, 35.141, "center"),
    "영도구": (129.072, 35.055, "center"), "남구": (129.105, 35.125, "left"),
    "수영구": (129.112, 35.163, "right"), "해운대구": (129.165, 35.200, "center"),
    "기장군": (129.215, 35.290, "center"),
}


def slide7(seg, obs, sites):
    W, H = 4.80, 5.12
    fig = plt.figure(figsize=(W, H), dpi=DPI)
    fig.patch.set_facecolor("white")
    leg_h = 1.26
    ax = fig.add_axes([0, leg_h / H, 1, (H - leg_h) / H])
    b = web_bounds(MAIN7)
    ax.set_xlim(b[0], b[2])
    ax.set_ylim(b[1], b[3])
    ax.set_aspect("equal", adjustable="datalim")  # 축 상자를 꽉 채우도록 범위를 넓힌다 (위아래 빈 띠 제거)
    ax.apply_aspect()
    b = (*ax.get_xlim(), *ax.get_ylim())
    b = (b[0], b[2], b[1], b[3])
    cx.add_basemap(ax, source=ESRI_BASE, zoom=ZOOM7, crs=f"EPSG:{WEB}", attribution=False)
    ax.set_xlim(b[0], b[2])
    ax.set_ylim(b[1], b[3])
    # 바탕 타일에 박혀 있는 영문 바다 이름(East China Sea)을 바다 색으로 덮는다
    ax.add_patch(plt.Rectangle((0.89, 0.20), 0.11, 0.14, transform=ax.transAxes, fc=SEA, ec="none", zorder=1))
    seg_w = seg.to_crs(WEB)
    # 커버율 4단계로 단순화: 0% / 0~50% / 50~100% / 섬·설치 제외
    cls = seg_w["class"].fillna(0).astype(int)
    color = np.where(cls == 0, COLORS[0], np.where(cls <= 2, COLORS[1], COLORS[4]))
    color = np.where(seg_w["island"], ISLAND_COLOR, color)
    obs_w = obs.to_crs(WEB)
    ax.scatter(obs_w.geometry.x, obs_w.geometry.y, s=1.2, c=CCTV, alpha=0.55, lw=0, zorder=3)
    seg_w.plot(ax=ax, color=color, linewidth=1.3, zorder=4)
    for name, (lon, lat, ha) in LABELS7.items():
        px, py = ll(lon, lat)
        ax.text(px, py, name, fontsize=10.5, fontweight="bold", color="#374151", ha=ha, va="center",
                path_effects=HALO, zorder=6)
    order = list(DIRECTION_STYLES)[::-1]  # ③ → ① 순서로 그려 직시형이 위에 오게
    for t in order:
        s = sites[sites["camera_direction_type"] == t]
        bg = DIRECTION_STYLES[t][0]
        ax.scatter(s.geometry.x, s.geometry.y, s=34, c=bg, edgecolors="white", linewidths=0.8, zorder=7)
    k = 1 / np.cos(np.radians(35.2))
    L = 5000 * k
    px, py = b[2] - (b[2] - b[0]) * 0.04 - L, b[1] + (b[3] - b[1]) * 0.07
    ax.plot([px, px + L], [py, py], color=INK, lw=2.2, solid_capstyle="butt", zorder=8)
    ax.text(px + L / 2, py + (b[3] - b[1]) * 0.015, "5 km", ha="center", va="bottom", fontsize=8, color=INK,
            path_effects=HALO, zorder=8)
    frame(ax)

    lax = fig.add_axes([0, 0, 1, leg_h / H])
    lax.axis("off")
    land = seg_w[~seg_w["island"]]
    n0 = int((land["class"].fillna(0) == 0).sum())
    cov = [
        (Line2D([0], [0], color=COLORS[0], lw=2.6), f"0% · 완전 사각 ({n0:,}구간)"),
        (Line2D([0], [0], color=COLORS[1], lw=2.6), "0~50%"),
        (Line2D([0], [0], color=COLORS[4], lw=2.6), "50~100%"),
        (Line2D([0], [0], color=ISLAND_COLOR, lw=2.6), "섬·설치 제외"),
    ]
    names = {"①": "해안 필수 직시형", "②": "해안·내륙 복합형", "③": "내륙·진입로 감시형"}
    new = []
    for t in DIRECTION_STYLES:
        n = int((sites["camera_direction_type"] == t).sum())
        new.append((Line2D([0], [0], marker="o", ls="", mfc=DIRECTION_STYLES[t][0], mec="white", mew=0.8, ms=8),
                    f"{t[0]} {names[t[0]]} ({n}곳)"))
    new.append((Line2D([0], [0], marker="o", ls="", mfc=CCTV, mec="none", ms=3.5, alpha=0.7), "기존 CCTV"))
    l1 = lax.legend([i[0] for i in cov], [i[1] for i in cov], loc="upper left", bbox_to_anchor=(0.0, 0.98),
                    frameon=False, fontsize=10, title="기존 CCTV 해안 가시율", title_fontsize=10.5,
                    alignment="left", handlelength=1.6, handletextpad=0.5, labelspacing=0.32, borderaxespad=0.1)
    l1.get_title().set_fontweight("bold")
    lax.add_artist(l1)
    l2 = lax.legend([i[0] for i in new], [i[1] for i in new], loc="upper left", bbox_to_anchor=(0.50, 0.98),
                    frameon=False, fontsize=10, title="신규 50곳 촬영 방향", title_fontsize=10.5, alignment="left",
                    handlelength=1.2, handletextpad=0.5, labelspacing=0.32, borderaxespad=0.1)
    l2.get_title().set_fontweight("bold")
    ax.text(0.99, 0.012, "배경지도: Esri World Light Gray Base", transform=ax.transAxes, fontsize=6, color=MUTED,
            ha="right", va="bottom", zorder=9)
    out = HERE / "slide7_신규50곳_전체지도.png"
    fig.savefig(out, dpi=DPI, facecolor="white")
    plt.close(fig)
    print("saved", out)


def main():
    seg, _, obs = load("original_360", 50)
    seg["class"] = seg["class"]
    core = pd.read_csv(CORE34_CSV, encoding="utf-8-sig")
    assert len(core) == 34
    sites = read_sites()
    which = sys.argv[1:] or ["6", "7"]
    if "6" in which:
        slide6(seg, obs, sites, core)
    if "7" in which:
        slide7(seg, obs, sites)


if __name__ == "__main__":
    main()
