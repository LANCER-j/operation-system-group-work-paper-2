#!/usr/bin/env python3
"""
SSCI/SCI Academic Statistical Figure Style Library
===================================================
Single Source of Truth (SSOT) for all color palettes, figure sizes,
journal presets, and helper functions used by the ssci-plots Skill.

Usage:
    from ssci_style import apply_style, get_palette, save_figure

    apply_style()                            # APA defaults
    apply_style(journal='lancet')            # Lancet preset + lancet palette
    apply_style(journal='nature', mode='slides')  # Nature size, screen scaled
    colors = get_palette(4)                  # 4-color CVD-safe categorical palette
    fig, axd = compose_grid("ABC")           # mosaic with auto panel labels
    save_figure(fig, 'fig_1')                # Save as PDF + PNG (600 DPI)

Color science references:
    - Tol, P. (2021). Colour Schemes. SRON Technical Note SRON/EPS/TN/09-002.
    - Wong, B. (2011). Points of View: Color Blindness. Nature Methods, 8, 441.
    - Okabe, M. & Ito, K. (2008). Color Universal Design (CUD).
    - ggsci R package (Nan Xiao, GPL-3) for journal-anchored palettes.
    - MetBrewer R package (Mills 2022, CC0) for art-inspired palettes.
    - The Economist Visual Style Guide (2017) and BBC bbplot for editorial palettes.
"""

from __future__ import annotations

import logging
import os
import re
import warnings
from pathlib import Path
from typing import Optional, Sequence

import matplotlib
import matplotlib.pyplot as plt
import matplotlib.colors as mcolors
import numpy as np


# =====================================================================
# 1. COLOR SYSTEM  (SSOT -- all hex values defined here only)
# =====================================================================

# --- 1.1 Categorical: Tol Bright (default, 2-8 groups) ---------------
# Source: Tol (2021) Section 2, "Bright" qualitative scheme.
# Verified against https://sronpersonalpages.nl/~pault/ (2026-01).
TOL_BRIGHT = {
    "blue":   "#4477AA",
    "red":    "#EE6677",
    "green":  "#228833",
    "yellow": "#CCBB44",
    "cyan":   "#66CCEE",
    "purple": "#AA3377",
    "grey":   "#BBBBBB",
}
# Canonical ordering used for axes.prop_cycle.
_TOL_BRIGHT_ORDER = list(TOL_BRIGHT.values())

# --- 1.2 Categorical: Okabe-Ito / Wong 2011 (Nature recommended) -----
# Source: Wong (2011) Nature Methods 8, 441; Okabe & Ito (2008) CUD.
# Yellow adjusted from #F0E442 to #F5C710 for white-background contrast.
OKABE_ITO = {
    "orange":   "#E69F00",
    "sky_blue": "#56B4E9",
    "green":    "#009E73",
    "yellow":   "#F5C710",
    "blue":     "#0072B2",
    "vermillion": "#D55E00",
    "purple":   "#CC79A7",
    "black":    "#000000",
}

# --- 1.3 Categorical: Tol High Contrast (2-3 groups, grayscale-best) --
# Source: Tol (2021) Section 2, "High Contrast" qualitative scheme.
HIGH_CONTRAST = {
    "blue":   "#004488",
    "yellow": "#DDAA33",
    "red":    "#BB5566",
}

# --- 1.4 Categorical: IBM Design CVD-safe (5 groups) -----------------
# Source: IBM Design Language Color Library.
IBM_CVD_SAFE = {
    "ultramarine": "#648FFF",
    "indigo":      "#785EF0",
    "magenta":     "#DC267F",
    "orange":      "#FE6100",
    "gold":        "#FFB000",
}

# --- 1.5 Categorical: Tol Vibrant (alternative, 7 groups) ------------
TOL_VIBRANT = {
    "orange":  "#EE7733",
    "blue":    "#0077BB",
    "cyan":    "#33BBEE",
    "magenta": "#EE3377",
    "red":     "#CC3311",
    "teal":    "#009988",
    "grey":    "#BBBBBB",
}

# --- 1.6 Diverging color scales (for heatmaps, etc.) -----------------
# BuRd: Tol (2021) + ColorBrewer RdBu reversed. 9 stops, white center.
DIVERGING_BURD = [
    "#2166AC", "#4393C3", "#92C5DE", "#D1E5F0",
    "#F7F7F7",
    "#FDDBC7", "#F4A582", "#D6604D", "#B2182B",
]

# PRGn: Tol (2021). CVD-safer alternative. 9 stops.
DIVERGING_PRGN = [
    "#762A83", "#9970AB", "#C2A5CF", "#E7D4E8",
    "#F7F7F7",
    "#D9F0D3", "#ACD39E", "#5AAE61", "#1B7837",
]

# Tol Sunset: 11-stop diverging.
DIVERGING_SUNSET = [
    "#364B9A", "#4A7BB7", "#6EA6CD", "#98CAE1", "#C2E4EF",
    "#EAECCC",
    "#FEDA8B", "#FDB366", "#F67E4B", "#DD3D2D", "#A50026",
]

DIVERGING = {
    "BuRd":   DIVERGING_BURD,
    "PRGn":   DIVERGING_PRGN,
    "sunset": DIVERGING_SUNSET,
}

# --- 1.7 Sequential color scales ------------------------------------
# ColorBrewer Blues 9-stop.
SEQUENTIAL_BLUES = [
    "#F7FBFF", "#DEEBF7", "#C6DBEF", "#9ECAE1",
    "#6BAED6", "#4292C6", "#2171B5", "#08519C", "#08306B",
]

# ColorBrewer Oranges 9-stop.
SEQUENTIAL_ORANGES = [
    "#FFF5EB", "#FEE6CE", "#FDD0A2", "#FDAE6B",
    "#FD8D3C", "#F16913", "#D94801", "#A63603", "#7F2704",
]

SEQUENTIAL = {
    "Blues":   SEQUENTIAL_BLUES,
    "Oranges": SEQUENTIAL_ORANGES,
}
# Note: matplotlib built-ins (viridis / cividis / plasma / inferno / magma)
# are accessible via get_sequential_cmap('viridis') etc. — they are NOT
# re-registered here to avoid collision with matplotlib's defaults.

# --- 1.8 Grayscale fallback (2-5 groups) -----------------------------
GRAYSCALE = {
    2: ["#252525", "#BDBDBD"],
    3: ["#252525", "#969696", "#D9D9D9"],
    4: ["#252525", "#737373", "#BDBDBD", "#D9D9D9"],
    5: ["#252525", "#636363", "#969696", "#BDBDBD", "#D9D9D9"],
}

# --- 1.9 Neutral / functional colors --------------------------------
NEUTRAL = {
    "text":       "#202020",
    "axis":       "#333333",
    "error_bar":  "#000000",
    "reference":  "#999999",
    "grid":       "#E0E0E0",
    "background": "#FFFFFF",
    "ci_band":    "#CCCCCC",
    "ns_path":    "#AAAAAA",  # non-significant path in SEM diagrams
}

# --- 1.10 Redundant coding cycles ------------------------------------
# Always pair color with a secondary channel for grayscale / CVD safety.
LINE_STYLES = ["-", "--", "-.", ":"]
MARKERS     = ["o", "s", "^", "D", "v", "P", "X", "*"]
HATCHES     = ["///", "...", "xxx", "\\\\\\", "---", "+++", "ooo", "***"]


# --- 1.11 Categorical: Nature NPG (10 colors) -----------------------
# Source: ggsci R package (nanxstats/ggsci, GPL-3); HEX values
# adopted as factual data from Nature Publishing Group figures.
# Used pervasively across Nature, Nature Communications,
# Nature Human Behaviour, Scientific Reports.
NATURE_NPG = {
    "cinnabar":         "#E64B35",
    "shakespeare_blue": "#4DBBD5",
    "persian_green":    "#00A087",
    "chambray":         "#3C5488",
    "apricot":          "#F39B7F",
    "wild_blue_yonder": "#8491B4",
    "monte_carlo":      "#91D1C2",
    "monza":            "#DC0000",
    "roman_coffee":     "#7E6148",
    "sandrift":         "#B09C85",
}

# --- 1.12 Categorical: Science AAAS (10 colors) ---------------------
# Source: ggsci R package; HEX from Science / Science Advances figures.
SCIENCE_AAAS = {
    "chambray":       "#3B4992",
    "pure_red":       "#EE0000",
    "fun_green":      "#008B45",
    "honey_flower":   "#631879",
    "teal":           "#008280",
    "monza":          "#BB0021",
    "butterfly_bush": "#5F559B",
    "fresh_eggplant": "#A20056",
    "stack_gray":     "#808180",
    "cod_gray":       "#1B1919",
}

# --- 1.13 Categorical: NEJM (8 colors) -------------------------------
# Source: ggsci R package + jinseob2kim/jskm. HEX from NEJM clinical
# trial figures, especially Kaplan-Meier curves.
NEJM = {
    "tall_poppy":       "#BC3C29",
    "deep_cerulean":    "#0072B5",
    "zest":             "#E18727",
    "eucalyptus":       "#20854E",
    "wild_blue_yonder": "#7876B1",
    "gothic":           "#6F99AD",
    "salomie":          "#FFDC91",
    "french_rose":      "#EE4C97",
}

# --- 1.14 Categorical: Lancet (9 colors) -----------------------------
# Source: ggsci R package (pal_lancet "lanonc").
LANCET = {
    "congress_blue": "#00468B",
    "lancet_red":    "#ED0000",
    "apple_green":   "#42B540",
    "bondi_blue":    "#0099B4",
    "trendy_pink":   "#925E9F",
    "mona_lisa":     "#FDAF91",
    "carmine":       "#AD002A",
    "edward":        "#ADB6B6",
    "cod_gray":      "#1B1919",
}

# --- 1.15 Categorical: JAMA (7 colors) -------------------------------
# Source: ggsci R package. Distinctively muted compared to NEJM/Lancet.
JAMA = {
    "limed_spruce":   "#374E55",
    "anzac":          "#DF8F44",
    "cerulean":       "#00A1D5",
    "apple_blossom":  "#B24745",
    "acapulco":       "#79AF97",
    "kimberly":       "#6A6599",
    "makara":         "#80796B",
}

# --- 1.16 Categorical: BMJ (9 colors) --------------------------------
# Source: ggsci R package + BMJ Living Style Guide.
BMJ = {
    "blue":   "#2A6EBB",
    "yellow": "#F0AB00",
    "pink":   "#C50084",
    "purple": "#7D5CC6",
    "orange": "#E37222",
    "green":  "#69BE28",
    "aqua":   "#00B2A9",
    "red":    "#CD202C",
    "grey":   "#747678",
}

# --- 1.17 Categorical: Economics Stata navy/maroon (5 colors) -------
# Source: Stata s2color named scheme; visually calibrated HEX.
# Pervasive in AER/QJE/JPE/Econometrica/REStud/AEJ family figures
# (Chetty et al. replication packages confirm navy + maroon as the
# canonical 2-color emphasis pair).
ECONOMICS = {
    "navy":         "#1F3A5F",
    "maroon":       "#7A1F2D",
    "forest_green": "#3C6E4E",
    "dkorange":     "#C16C18",
    "lavender":     "#9A8FBF",
}

# --- 1.18 Categorical/Sequential: Tailwind Slate (6 colors) ---------
# Source: Tailwind CSS v4 oklch color space (MIT license).
# Monochromatic 6-tone; strongest CVD performer (93% pass across all
# 3 deficiency types; J-span 81.3 — the highest of any palette in
# this Skill including the existing 5).
TAILWIND_SLATE = {
    "slate_900": "#0F172A",
    "slate_700": "#334155",
    "slate_500": "#64748B",
    "slate_400": "#94A3B8",
    "slate_300": "#CBD5E1",
    "slate_200": "#E2E8F0",
}

# --- 1.19 Categorical: Tol Muted (9 colors) -------------------------
# Source: Tol P. (2021) SRON Technical Note SRON/EPS/TN/09-002 issue 3.2.
# Same author as the existing Tol Bright/Vibrant/High Contrast baselines.
# Tol's own explicitly documented alternative to Bright: "equally
# colour-blind safe with more colours, but lacking a clear red or
# medium blue."
TOL_MUTED = {
    "indigo": "#332288",
    "cyan":   "#88CCEE",
    "teal":   "#44AA99",
    "green":  "#117733",
    "olive":  "#999933",
    "sand":   "#DDCC77",
    "rose":   "#CC6677",
    "wine":   "#882255",
    "purple": "#AA4499",
}

# --- 1.20 Categorical (fill-oriented): Tol Light (8 colors) ---------
# Source: Tol P. (2021) SRON/EPS/TN/09-002. Designed for fills /
# choropleth maps / table cells with dark text/annotation overlay.
# NOT for line plots (insufficient inter-color contrast).
TOL_LIGHT = {
    "light_blue":   "#77AADD",
    "light_cyan":   "#99DDFF",
    "mint":         "#44BB99",
    "pear":         "#BBCC33",
    "olive":        "#AAAA00",
    "light_yellow": "#EEDD88",
    "orange":       "#EE8866",
    "pink":         "#FFAABB",
}

# --- 1.21 Categorical (paired): Tol Medium Contrast (6 colors) ------
# Source: Tol P. (2021) SRON/EPS/TN/09-002. 3 pairs of light-dark
# variants — designed for treatment/control or before/after semantics.
TOL_MEDIUM_CONTRAST = {
    "light_blue":   "#6699CC",
    "dark_blue":    "#004488",
    "light_yellow": "#EECC66",
    "dark_yellow":  "#997700",
    "light_red":    "#EE99AA",
    "dark_red":     "#994455",
}

# --- 1.22 Categorical (warm-cool diverging): Hiroshige (10 colors) --
# Source: MetBrewer R package (Mills B.R., 2022, CRAN, CC0 license).
# Met Museum Utagawa Hiroshige ukiyo-e prints. Verified colorblind-
# friendly in MetBrewer source (PaletteCode.R). Used in 50+ Methods
# in Ecology and Evolution replication packages 2023-2025.
METBREWER_HIROSHIGE = {
    "deep_indigo":  "#1E466E",
    "deep_blue":    "#376795",
    "medium_blue":  "#528FAD",
    "light_blue":   "#72BCD5",
    "pale_aqua":    "#AADCE0",
    "cream":        "#FFE6B7",
    "warm_yellow":  "#FFD06F",
    "light_orange": "#F7AA58",
    "orange":       "#EF8A47",
    "sunset_red":   "#E76254",
}

# --- 1.23 Categorical (purple-green dual): Cassatt2 (10 colors) -----
# Source: MetBrewer R package (Mills B.R., 2022, CC0); Met Museum
# Mary Cassatt American Impressionism. Double-diverging palette
# (purple + green around neutral cream center); avoids red-green
# CVD problem entirely.
METBREWER_CASSATT2 = {
    "deep_forest":   "#0E2810",
    "dark_green":    "#2C4B27",
    "moss":          "#466C4B",
    "sage":          "#7FA074",
    "pale_sage":     "#C1D1AA",
    "pale_lilac":    "#DEC5DA",
    "lilac":         "#B695BC",
    "medium_purple": "#90719F",
    "dark_purple":   "#574571",
    "deep_purple":   "#2D223C",
}

# --- 1.24 Categorical: UK Government Analysis Function (6 colors) ---
# Source: UK Government Analysis Function (ONS / Civil Service)
# data visualisation guidance. LEGALLY MANDATED for all UK government
# data publications under UK Equality Act 2010 + Accessibility
# Regulations 2018. Used by ONS, Department of Health, Department
# for Education in all official statistical publications.
# afcolours R package and afcolours Python package distribute these.
UK_GOV_AF = {
    "dark_blue":    "#12436D",
    "turquoise":    "#28A197",
    "dark_pink":    "#801650",
    "orange":       "#F46A25",
    "dark_gray":    "#3D3D3D",
    "light_purple": "#A285D1",
}

# --- 1.25 Categorical: The Economist Chart Palette (9 colors) -------
# Source: The Economist Visual Style Guide (2017-05-05), public
# release. Used in Graphic Detail charts (50+ charts/year, 1.4M+
# weekly readers). Economic / political SSCI papers visually inherit
# from this tradition (Datawrapper cites Economist as gold-standard
# "brand-ist" constrained data viz).
ECONOMIST_CHART = {
    "blue1":  "#006BA2",
    "cyan":   "#3EBCD2",
    "green":  "#379A8B",
    "yellow": "#EBB434",
    "olive":  "#B4BA39",
    "purple": "#9A607F",
    "gold":   "#D1B07C",
    "gray":   "#758D99",
    "red1":   "#DB444B",
}

# --- 1.26 Categorical: BBC bbplot (6 colors) -------------------------
# Source: BBC News Visual Data Journalism team via bbplot R package
# (github.com/bbc/bbplot). Recommended in: R for the Rest of Us
# (Heiss 2024 textbook), Andrew Heiss datavizf24/datavizf25 course.
BBC_BBPLOT = {
    "bbc_blue":         "#1380A1",
    "bbc_orange":       "#FAAB18",
    "bbc_teal":         "#007F7F",
    "bbc_dark_gray":    "#333333",
    "bbc_deep_red":     "#990000",
    "bbc_forest_green": "#007A54",
}


# --- 1.27 Deferred aesthetic palettes (NOT auto-registered) ---------
# These palettes have aesthetic value but NO strong top-SSCI publication
# evidence (per A0-9 §3.5: zero usage in 15+ real replication packages).
# They are accessible only via register_aesthetic_palette(name), which
# prints a UserWarning that they are for presentation/slides use, not
# paper-grade submissions.
# HEX values sourced from phase_0_recon/A0-7 Task 4 candidate palettes.
AESTHETIC_PALETTES: dict[str, list[str]] = {
    "nordic_aurora": [
        "#1F3540", "#3F7079", "#8FB0AA", "#E8D6B4", "#D17B45", "#8A3621",
    ],
    "kyoto_dusk": [
        "#1F2937", "#4E6157", "#9DA4AC", "#D4C2A8", "#C97B7B", "#5C2A4D",
    ],
    "wired_editorial": [
        "#0A1A2E", "#1F6FBF", "#E53935", "#F5C544", "#4E8C3C", "#8E8E8F",
    ],
    "grand_budapest_refined": [
        "#0F0E2A", "#7A1E48", "#E5798F", "#4E84A6", "#E9C58D", "#A66D4A",
    ],
    "moonrise_kingdom": [
        "#2A2F1F", "#7A572A", "#C8A554", "#E4D9B8", "#7B9152", "#A0392C",
    ],
    "carbon_modern": [
        "#0F62FE", "#161616", "#6F6F6F", "#8A3FFC", "#FA4D56", "#24A148",
    ],
    "new_yorker_print": [
        "#031024", "#9C2A14", "#D8A263", "#3F6B40", "#A89A85", "#3D3936",
    ],
    "pantone_peach_premium": [
        "#1A2F3F", "#3A544B", "#FFBE98", "#FF8067", "#A39EB4", "#FBD992",
    ],
    "forest_canopy": [
        "#1B2E22", "#48734E", "#9BB68A", "#E0CC8E", "#A8602A", "#3D6379",
    ],
    "savanna_warm": [
        "#3A1F0D", "#A26737", "#D8A451", "#F0DAA2", "#677C3E", "#1F384C",
    ],
    "moonlight_cinema": [
        "#0D2730", "#3A6F75", "#85B5AA", "#F0C285", "#C25E2D", "#3F1A18",
    ],
    "studio_ghibli": [
        "#293F2E", "#7BAA68", "#F5DA9C", "#7BA2C7", "#D88A4E", "#4B2E2A",
    ],
    "bauhaus_modern": [
        "#1E3878", "#C8302A", "#E8C018", "#1A1A18", "#8A8680", "#F0EAD6",
    ],
    "monochrome_indigo": [
        "#0A1430", "#1F3070", "#3958B0", "#647FCC", "#A8B8E0", "#E0E6F5",
    ],
    "monochrome_terracotta": [
        "#2A1108", "#6E2E1A", "#A85234", "#D58460", "#E8B493", "#F5DEC9",
    ],
    "neon_academic": [
        "#0066FF", "#FF3366", "#FFB800", "#00BB7E", "#A640D8", "#1A1A28",
    ],
    "material_3_expressive": [
        "#6750A4", "#3F5F0F", "#7D5260", "#B3261E", "#E9C46A",
    ],
}


# =====================================================================
# 2. FIGURE SIZES  (input: cm, stored: inches)
# =====================================================================

def fig_size(width_cm: float, height_cm: float) -> tuple[float, float]:
    """Convert centimetres to inches for matplotlib figsize.

    Parameters
    ----------
    width_cm : float
        Width in centimetres.
    height_cm : float
        Height in centimetres.

    Returns
    -------
    tuple[float, float]
        (width_inches, height_inches)
    """
    return (width_cm / 2.54, height_cm / 2.54)


# 2.1 Generic layout sizes
FIGURE_SIZES = {
    "single_column":    fig_size(8.5, 6.5),   # 85 mm -- most statistical charts
    "one_half_column":  fig_size(14.0, 10.0),  # 140 mm -- wide heatmaps
    "full_width":       fig_size(18.0, 12.0),  # 180 mm -- complex multi-panel
}

# 2.2 Chart-type recommendations (existing)
FIGURE_SIZES.update({
    "bar_chart":   fig_size(8.5, 6.5),
    "line_chart":  fig_size(8.5, 6.5),
    "scatter":     fig_size(8.5, 8.5),
    "heatmap":     fig_size(14.0, 12.0),
    "forest_plot": fig_size(14.0, 8.0),
    "path_model":  fig_size(18.0, 10.0),
    "violin":      fig_size(8.5, 6.5),
    "box_plot":    fig_size(8.5, 6.5),
    "interaction": fig_size(8.5, 6.5),
    "mediation":   fig_size(14.0, 8.0),
})

# 2.3 New chart-type sizes (Phase 4 Wave 1, per A3-1 D1 inventory)
FIGURE_SIZES.update({
    # Causal / econometric
    "event_study":        fig_size(14.0, 8.0),
    "did_trends":         fig_size(12.0, 8.0),
    "rd_plot":            fig_size(14.0, 10.0),
    "binscatter":         fig_size(8.5, 8.5),   # reuse scatter dimensions
    "coefplot":           fig_size(14.0, 8.0),  # reuse forest_plot dimensions
    "marginal_effects":   fig_size(8.5, 6.5),   # reuse interaction
    # Distribution / cross-section
    "ridgeline":          fig_size(12.0, 14.0),
    "choropleth":         fig_size(16.0, 12.0),
    # Methodology
    "roc_calibration":    fig_size(14.0, 7.0),
    "spec_curve":         fig_size(16.0, 12.0),
    "dag":                fig_size(14.0, 10.0),
    "funnel":             fig_size(12.0, 10.0),
    # Models / multivariate
    "scree":              fig_size(10.0, 7.0),
    "profile":            fig_size(14.0, 8.0),
    "growth":             fig_size(14.0, 10.0),
    # Survival / methods
    "km_plot":            fig_size(14.0, 11.0),
    "bland_altman":       fig_size(11.0, 8.0),
})


# =====================================================================
# 3. JOURNAL PRESETS
# =====================================================================

JOURNAL_PRESETS = {
    # --- APA journals (JPSP, JAP, JCCP, Dev Psych, Health Psych, JEP) ---
    "apa": {
        "dpi": 600,
        "font_family": "sans-serif",
        "font_list": ["Arial", "Helvetica", "DejaVu Sans"],
        "font_size": 8,
        "single_col_mm": 85,
        "full_width_mm": 175,
        "file_formats": ("pdf", "tiff"),
        "color_mode": "RGB",
        "default_palette": "tol_bright",
        "notes": "All APA journals share identical specs. Captions not in image.",
    },
    # --- Elsevier ---
    "elsevier": {
        "dpi": 600,
        "font_family": "sans-serif",
        "font_list": ["Arial", "Helvetica", "DejaVu Sans"],
        "font_size": 8,
        "single_col_mm": 90,
        "full_width_mm": 190,
        "file_formats": ("pdf", "tiff"),
        "color_mode": "RGB",
        "default_palette": "tol_bright",
        "notes": "Line art ideally 1000 DPI. Min text 7 pt at final size.",
    },
    # --- Wiley (Child Development, etc.) ---
    "wiley": {
        "dpi": 600,
        "font_family": "sans-serif",
        "font_list": ["Arial", "Helvetica", "DejaVu Sans"],
        "font_size": 8,
        "single_col_mm": 80,
        "full_width_mm": 180,
        "file_formats": ("pdf", "tiff", "png"),
        "color_mode": "RGB",
        "default_palette": "tol_bright",
        "notes": "Individual file < 10 MB. Name as Figure_N.ext.",
    },
    # --- SAGE / APS (Psychological Science, ASR) ---
    "sage": {
        "dpi": 800,
        "font_family": "sans-serif",
        "font_list": ["Arial", "Helvetica", "DejaVu Sans"],
        "font_size": 8,
        "single_col_mm": 101,
        "full_width_mm": 190,
        "file_formats": ("tiff", "pdf"),
        "color_mode": "RGB",
        "default_palette": "tol_bright",
        "notes": "Print often B&W; ensure grayscale readability.",
    },
    # --- APS: Psychological Science (special font; D10 bug 4 fix) ---
    "psych_science": {
        "dpi": 800,
        "font_family": "sans-serif",
        # D10 bug 4 fix: 'Helvetica Neue Condensed' removed because it
        # does not resolve as a face name on macOS/Linux/Windows defaults.
        # Condensed style is applied via plt.rcParams['font.stretch'] in
        # _apply_journal_preset (resolves the Condensed face from the .ttc
        # collection on macOS).
        "font_list": ["Helvetica Neue", "Helvetica", "Arial", "DejaVu Sans"],
        "font_size": 8,
        "single_col_mm": 101,
        "full_width_mm": 190,
        "file_formats": ("tiff", "pdf"),
        "color_mode": "RGB",
        "panel_label_size": 18,
        "panel_label_case": "lower",
        "default_palette": "tol_bright",
        "notes": (
            "Prefers Helvetica Neue with font.stretch='condensed' applied "
            "via _apply_journal_preset (resolves the Condensed face from the "
            ".ttc collection on macOS). Linux/Windows users may install "
            "'Helvetica Neue LT Std Condensed' or accept fallback to Arial "
            "Narrow / DIN Condensed. Panel labels 18pt lowercase."
        ),
    },
    # --- OUP / ASA (Social Forces, ASR column widths) ---
    "asa": {
        "dpi": 600,
        "font_family": "sans-serif",
        "font_list": ["Arial", "Helvetica", "DejaVu Sans"],
        "font_size": 8,
        "single_col_mm": 65,
        "full_width_mm": 135,
        "file_formats": ("pdf", "tiff"),
        "color_mode": "RGB",
        "default_palette": "tol_bright",
        "notes": "Narrow columns. Line art ideally 1200 DPI.",
    },
    # ================================================================
    # NEW Wave 1 — Phase 4 D9 (6 journal presets, 1:1 with new palettes)
    # ================================================================
    # --- Nature family (a/b/c lowercase panel labels) ---
    "nature": {
        "dpi": 600,
        "font_family": "sans-serif",
        "font_list": ["Helvetica", "Arial", "DejaVu Sans"],
        "font_size": 7,
        "single_col_mm": 89,
        "full_width_mm": 183,
        "file_formats": ("pdf", "tiff", "eps"),
        "color_mode": "RGB",
        "panel_label_size": 9,
        "panel_label_case": "lower",
        "default_palette": "nature_npg",
        "notes": (
            "Nature family (Nature, Nature Communications, Nature "
            "Human Behaviour, Scientific Reports). Lowercase a/b/c "
            "panel labels. Vector formats (PDF/EPS) preferred. "
            "Mathtext rendered in Helvetica italic per Nature "
            "Author Guidelines."
        ),
    },
    # --- Science / AAAS (uppercase A/B/C, very narrow single column) ---
    "science": {
        "dpi": 600,
        "font_family": "sans-serif",
        "font_list": ["Arial", "Helvetica", "DejaVu Sans"],
        "font_size": 7,
        "single_col_mm": 55,
        "full_width_mm": 183,
        "file_formats": ("tiff", "pdf", "eps"),
        "color_mode": "RGB",
        "panel_label_size": 9,
        "panel_label_case": "upper",
        "default_palette": "science_aaas",
        "notes": (
            "Science / Science Advances / Science Signaling / "
            "Science Translational Medicine. Very narrow single "
            "column (55mm). TIFF preferred per AAAS author "
            "guidelines."
        ),
    },
    # --- NEJM (high DPI for line art, at-risk-table convention) ---
    "nejm": {
        "dpi": 1200,
        "font_family": "sans-serif",
        "font_list": ["Arial", "Helvetica", "DejaVu Sans"],
        "font_size": 8,
        "single_col_mm": 86,
        "full_width_mm": 178,
        "file_formats": ("eps", "tiff", "pdf"),
        "color_mode": "RGB",
        "panel_label_size": 10,
        "panel_label_case": "upper",
        "default_palette": "nejm",
        "notes": (
            "New England Journal of Medicine. 1200 DPI for line "
            "art (per NEJM author guide). Kaplan-Meier curves "
            "expected with at-risk table below x-axis."
        ),
    },
    # --- Lancet family (strong colorblind-safety emphasis) ---
    "lancet": {
        "dpi": 600,
        "font_family": "sans-serif",
        "font_list": ["Arial", "Helvetica", "DejaVu Sans"],
        "font_size": 8,
        "single_col_mm": 85,
        "full_width_mm": 180,
        "file_formats": ("eps", "tiff", "pdf"),
        "color_mode": "RGB",
        "panel_label_size": 10,
        "panel_label_case": "upper",
        "default_palette": "lancet",
        "notes": (
            "The Lancet family (Lancet, Oncology, Public Health, "
            "Planetary Health, Global Health). Strong colorblind-"
            "safety emphasis in author guidelines; recommend "
            "pairing palette with markers/line styles."
        ),
    },
    # --- BMJ family (open-access; alt text required) ---
    "bmj": {
        "dpi": 600,
        "font_family": "sans-serif",
        "font_list": ["Arial", "Helvetica", "DejaVu Sans"],
        "font_size": 8,
        "single_col_mm": 80,
        "full_width_mm": 170,
        "file_formats": ("tiff", "eps", "pdf"),
        "color_mode": "RGB",
        "panel_label_size": 10,
        "panel_label_case": "upper",
        "default_palette": "bmj",
        "notes": (
            "British Medical Journal (BMJ, BMJ Open, BMJ Global "
            "Health, BMJ Quality & Safety). Open-access; alt text "
            "required for accessibility. TIFF preferred."
        ),
    },
    # --- JAMA family (muted slate aesthetic; D14 user-confirmed) ---
    "jama": {
        "dpi": 600,
        "font_family": "sans-serif",
        "font_list": ["Arial", "Helvetica", "DejaVu Sans"],
        "font_size": 8,
        "single_col_mm": 86,
        "full_width_mm": 178,
        "file_formats": ("pdf", "tiff", "eps"),
        "color_mode": "RGB",
        "panel_label_size": 10,
        "panel_label_case": "upper",
        "default_palette": "jama",
        "notes": (
            "Journal of the American Medical Association family "
            "(JAMA, JAMA Internal Medicine, JAMA Pediatrics, JAMA "
            "Network Open, JAMA Cardiology). Muted aesthetic "
            "(slate + orange + cyan) for restrained medical tone."
        ),
    },
}


# =====================================================================
# 4. CORE FUNCTIONS
# =====================================================================

# Module-level mutable state: which journal preset is currently active.
# Populated by _apply_journal_preset; consumed by helper functions to
# pick journal-appropriate defaults (font size, panel label style,
# inline-stats font size, reference-line label size).
# Empty dict = pure APA defaults (no journal preset applied).
# Cleared whenever apply_style is called without a journal argument.
_ACTIVE_PRESET: dict = {}


# Slides mode overrides — applied AFTER the base dict and BEFORE
# the journal preset. Scaled for projector / monitor / PowerPoint embed.
_SLIDES_OVERRIDES: dict = {
    # Fonts (1.5× paper)
    "font.size":             12,
    "axes.labelsize":        13,
    "axes.titlesize":        14,
    "xtick.labelsize":       11,
    "ytick.labelsize":       11,
    "legend.fontsize":       11,
    "legend.title_fontsize": 12,
    # Figure (full_width default for screens)
    "figure.figsize":        list(FIGURE_SIZES["full_width"]),
    "figure.dpi":            150,
    # Save (PNG default, 300 DPI for slides projection)
    "savefig.dpi":           300,
    "savefig.format":        "png",
    # Line / marker scaling (+50% for visibility on screens)
    "lines.linewidth":       2.25,
    "lines.markersize":      7,
    "axes.linewidth":        1.2,
    "xtick.major.width":     1.2,
    "ytick.major.width":     1.2,
    # Errorbar capsize
    "errorbar.capsize":      4,
    # Patch
    "patch.linewidth":       1.0,
}


def apply_style(
    journal: Optional[str] = None,
    *,
    mode: str = "paper",
) -> None:
    """Apply the complete SSCI global style to matplotlib.

    Sets 70+ rcParams (font, spines, ticks, DPI, font embedding,
    mathtext custom fontset, etc.), installs the Tol Bright color
    cycle, registers custom colormaps, and optionally applies a
    journal preset (which also auto-applies its associated palette).

    Parameters
    ----------
    journal : str, optional
        A key from JOURNAL_PRESETS. After Phase 4 Wave 1, 12 keys are
        valid:
            'apa', 'elsevier', 'wiley', 'sage', 'psych_science', 'asa',
            'nature', 'science', 'nejm', 'lancet', 'bmj', 'jama'.
        When provided, the base style is applied first, then journal-
        specific overrides (including mathtext font, panel-label
        conventions, and default palette via axes.prop_cycle).
    mode : str, optional (keyword-only)
        Output target. Affects font size, figure size, savefig DPI,
        and default file format:

        'paper' (default) — submission to journal:
            font.size=8, axes.labelsize=9, figsize=single_column,
            savefig.dpi=600, savefig.format='pdf'
        'slides' — presentation / classroom:
            font.size=12, axes.labelsize=13, figsize=full_width,
            savefig.dpi=300, savefig.format='png', linewidth scaled +50%

        Slides mode is intended for screens (lower DPI, larger fonts,
        wider figure) and assumes downstream sharing as PNG embedded
        in PowerPoint/Keynote.

    Returns
    -------
    None

    Raises
    ------
    ValueError
        If *journal* is not in JOURNAL_PRESETS.
        If *mode* is not 'paper' or 'slides'.

    Examples
    --------
    >>> apply_style()                                 # APA defaults
    >>> apply_style(journal='nature')                 # Nature submission
    >>> apply_style(journal='nature', mode='slides')  # NHB conference talk
    """
    # Validate mode
    if mode not in ("paper", "slides"):
        raise ValueError(
            f"Unknown mode '{mode}'. Valid: 'paper' (default), 'slides'."
        )

    # Silence fontTools noise (A0-8 §G.2 / A1-7 P1-6 fix)
    logging.getLogger("fontTools").setLevel(logging.ERROR)
    logging.getLogger("fontTools.subset").setLevel(logging.ERROR)
    logging.getLogger("fontTools.ttLib").setLevel(logging.ERROR)

    # ----- Base rcParams (70+ validated settings) -----
    base = {
        # Font
        "font.family":     "sans-serif",
        "font.sans-serif": ["Arial", "Helvetica", "DejaVu Sans"],
        "font.size":       8,
        "font.weight":     "normal",

        # Math text — default to italic so bare ``$r$`` / ``$p$`` / ``$N$``
        # render in italic (APA 7 §6.42 requires italic Latin statistical
        # symbols). Custom fontset matches body font (Arial) so italic
        # statistics render in Arial-Italic, not DejaVuSans-Oblique
        # (D10 bug 1 fix).
        "mathtext.fontset": "custom",
        "mathtext.rm":      "Arial",
        "mathtext.it":      "Arial:italic",
        "mathtext.bf":      "Arial:bold",
        "mathtext.sf":      "Arial",
        "mathtext.tt":      "DejaVu Sans Mono",
        "mathtext.default": "it",

        # Axes
        "axes.linewidth":   0.8,
        "axes.labelsize":   9,
        "axes.titlesize":   9,
        "axes.labelpad":    4.0,
        "axes.titlepad":    6.0,
        "axes.labelweight": "normal",
        "axes.spines.top":   False,
        "axes.spines.right": False,
        "axes.grid":         False,
        "axes.axisbelow":    True,
        "axes.formatter.use_mathtext": True,
        "axes.formatter.limits":       [-3, 4],
        "axes.unicode_minus": True,

        # X-axis ticks
        "xtick.direction":    "out",
        "xtick.major.size":   4.0,
        "xtick.major.width":  0.8,
        "xtick.major.pad":    4.0,
        "xtick.minor.size":   2.0,
        "xtick.minor.width":  0.6,
        "xtick.minor.visible": False,
        "xtick.labelsize":    8,
        "xtick.top":          False,
        "xtick.bottom":       True,

        # Y-axis ticks
        "ytick.direction":    "out",
        "ytick.major.size":   4.0,
        "ytick.major.width":  0.8,
        "ytick.major.pad":    4.0,
        "ytick.minor.size":   2.0,
        "ytick.minor.width":  0.6,
        "ytick.minor.visible": False,
        "ytick.labelsize":    8,
        "ytick.left":         True,
        "ytick.right":        False,

        # Legend
        "legend.fontsize":       7,
        "legend.title_fontsize": 8,
        "legend.frameon":        False,
        "legend.framealpha":     0.8,
        "legend.fancybox":       False,
        "legend.edgecolor":      "0.5",
        "legend.loc":            "best",
        "legend.handlelength":   1.5,
        "legend.handleheight":   0.7,
        "legend.handletextpad":  0.5,
        "legend.columnspacing":  1.0,
        "legend.labelspacing":   0.3,
        "legend.borderpad":      0.4,

        # Lines
        "lines.linewidth":      1.5,
        "lines.markersize":     5,
        "lines.markeredgewidth": 0.8,
        "lines.markeredgecolor": "auto",

        # Grid (off by default, but styled for when enabled)
        "grid.color":     "#E0E0E0",
        "grid.linewidth": 0.5,
        "grid.linestyle": "--",
        "grid.alpha":     0.5,

        # Figure
        "figure.figsize":  list(FIGURE_SIZES["single_column"]),
        "figure.dpi":      150,
        "figure.facecolor": "white",
        "figure.edgecolor": "white",
        "figure.autolayout": False,
        "figure.constrained_layout.use":   True,
        "figure.constrained_layout.h_pad": 0.04167,
        "figure.constrained_layout.w_pad": 0.04167,
        "figure.constrained_layout.hspace": 0.02,
        "figure.constrained_layout.wspace": 0.02,

        # Save
        "savefig.dpi":         600,
        "savefig.format":      "pdf",
        "savefig.bbox":        "tight",
        "savefig.pad_inches":  0.05,
        "savefig.facecolor":   "white",
        "savefig.edgecolor":   "white",
        "savefig.transparent": False,

        # Font embedding (critical -- journals reject Type 3)
        "pdf.fonttype": 42,
        "ps.fonttype":  42,
        "svg.fonttype": "none",

        # Error bars
        "errorbar.capsize": 3,

        # Patches (bars, etc.)
        "patch.linewidth": 0.8,
        "patch.edgecolor": "black",

        # Hatch
        "hatch.linewidth": 0.5,
        "hatch.color":     "black",
    }

    plt.rcParams.update(base)

    # Color cycle: Tol Bright (default; journal preset may override)
    plt.rcParams["axes.prop_cycle"] = plt.cycler("color", _TOL_BRIGHT_ORDER)

    # ----- Mode override (paper is identity; slides applies _SLIDES_OVERRIDES) -----
    if mode == "slides":
        plt.rcParams.update(_SLIDES_OVERRIDES)

    # ----- Journal overrides -----
    if journal is not None:
        _apply_journal_preset(journal)
    else:
        # Clear preset so add_panel_labels etc. fall back to defaults
        _ACTIVE_PRESET.clear()

    # ----- Register custom colormaps -----
    _register_colormaps()

    return None


def _apply_journal_preset(journal: str) -> None:
    """Override rcParams with journal-specific values + populate _ACTIVE_PRESET.

    This is the central function that ties JOURNAL_PRESETS to runtime
    matplotlib state and to preset-aware helpers (add_panel_labels,
    add_significance_bracket, format_apa_figure_text).

    Parameters
    ----------
    journal : str
        Key from JOURNAL_PRESETS. Case-insensitive; spaces and dashes
        normalized to underscores.

    Raises
    ------
    ValueError
        If *journal* is not in JOURNAL_PRESETS. Available keys are
        listed in the error message.
    """
    key = journal.lower().replace(" ", "_").replace("-", "_")
    if key not in JOURNAL_PRESETS:
        available = ", ".join(sorted(JOURNAL_PRESETS))
        raise ValueError(
            f"Unknown journal preset '{journal}'. Available: {available}"
        )
    preset = JOURNAL_PRESETS[key]

    overrides: dict = {}

    # ----- Font family & size -----
    if "font_family" in preset:
        overrides["font.family"] = preset["font_family"]
    if "font_list" in preset:
        overrides["font.sans-serif"] = preset["font_list"]
    if "font_size" in preset:
        overrides["font.size"]       = preset["font_size"]
        overrides["axes.labelsize"]  = preset["font_size"] + 1
        overrides["axes.titlesize"]  = preset["font_size"] + 1
        overrides["xtick.labelsize"] = preset["font_size"]
        overrides["ytick.labelsize"] = preset["font_size"]
        overrides["legend.fontsize"] = max(preset["font_size"] - 1, 6)

    # ----- DPI & figure size -----
    if "dpi" in preset:
        overrides["savefig.dpi"] = preset["dpi"]
    if "single_col_mm" in preset:
        w_inch = preset["single_col_mm"] / 25.4
        overrides["figure.figsize"] = [w_inch, w_inch * 0.75]

    # ----- D10 bug 1: mathtext custom fontset matching body font -----
    body_font = (
        preset["font_list"][0]
        if "font_list" in preset
        else "Arial"
    )
    overrides.update({
        "mathtext.fontset": "custom",
        "mathtext.rm":      body_font,
        "mathtext.it":      f"{body_font}:italic",
        "mathtext.bf":      f"{body_font}:bold",
        "mathtext.sf":      body_font,
        # mathtext.tt stays as 'DejaVu Sans Mono' (mono fallback OK)
        # mathtext.default stays as 'it' (APA 7 §6.42)
    })

    # ----- D10 bug 4: psych_science font.stretch -----
    if key == "psych_science":
        overrides["font.stretch"] = "condensed"

    plt.rcParams.update(overrides)

    # ----- D9: auto-apply default_palette (D5 + D9 协同) -----
    if "default_palette" in preset:
        palette_name = preset["default_palette"]
        if palette_name in _PALETTE_REGISTRY:
            palette_colors = _PALETTE_REGISTRY[palette_name]
            plt.rcParams["axes.prop_cycle"] = plt.cycler(
                "color", palette_colors
            )

    # ----- D7 + D10 bug 2: populate _ACTIVE_PRESET state -----
    _ACTIVE_PRESET.clear()
    _ACTIVE_PRESET.update(preset)
    _ACTIVE_PRESET["__name__"] = key


def _register_colormaps() -> None:
    """Register custom diverging + sequential colormaps with matplotlib.

    After calling this, colormaps are available by name:
        plt.imshow(data, cmap='ssci_BuRd')      # diverging
        plt.imshow(data, cmap='ssci_PRGn')
        plt.imshow(data, cmap='ssci_sunset')
        plt.imshow(data, cmap='ssci_Blues')     # sequential
        plt.imshow(data, cmap='ssci_Oranges')
        plt.imshow(data, cmap='ssci_tailwind_slate')  # NEW monochromatic

    Matplotlib built-in sequentials (viridis / cividis / plasma / inferno
    / magma) are NOT re-registered (they exist by default and would
    collide). Use plt.get_cmap('viridis') or get_sequential_cmap('viridis').
    """
    for name, stops in DIVERGING.items():
        cmap_name = f"ssci_{name}"
        if cmap_name not in plt.colormaps:
            cmap = mcolors.LinearSegmentedColormap.from_list(
                cmap_name, stops, N=256
            )
            plt.colormaps.register(cmap=cmap, name=cmap_name)

    # Sequential (ColorBrewer custom)
    for name, stops in SEQUENTIAL.items():
        cmap_name = f"ssci_{name}"
        if cmap_name not in plt.colormaps:
            cmap = mcolors.LinearSegmentedColormap.from_list(
                cmap_name, stops, N=256
            )
            plt.colormaps.register(cmap=cmap, name=cmap_name)

    # NEW: tailwind_slate as monochromatic sequential
    tw_stops = list(TAILWIND_SLATE.values())  # slate_900 → slate_200
    if "ssci_tailwind_slate" not in plt.colormaps:
        cmap = mcolors.LinearSegmentedColormap.from_list(
            "ssci_tailwind_slate", tw_stops, N=256
        )
        plt.colormaps.register(cmap=cmap, name="ssci_tailwind_slate")


# =====================================================================
# 5. PALETTE ACCESS FUNCTIONS
# =====================================================================

# Registry of named schemes for get_palette() — 21 categorical palettes total.
_PALETTE_REGISTRY: dict[str, list[str]] = {
    # ---- Existing 5 (UNCHANGED, R-A2) ----
    "tol_bright":          list(TOL_BRIGHT.values()),
    "okabe_ito":           list(OKABE_ITO.values()),
    "high_contrast":       list(HIGH_CONTRAST.values()),
    "ibm":                 list(IBM_CVD_SAFE.values()),
    "tol_vibrant":         list(TOL_VIBRANT.values()),

    # ---- New: Journal-anchored 6 (D5 组 A) ----
    "nature_npg":          list(NATURE_NPG.values()),
    "science_aaas":        list(SCIENCE_AAAS.values()),
    "nejm":                list(NEJM.values()),
    "lancet":              list(LANCET.values()),
    "jama":                list(JAMA.values()),
    "bmj":                 list(BMJ.values()),

    # ---- New: Discipline-anchored + Modern supplement 2 (D5 组 B) ----
    "economics":           list(ECONOMICS.values()),
    "tailwind_slate":      list(TAILWIND_SLATE.values()),

    # ---- New: Aesthetic publication-grade 8 (D5 组 C) ----
    "tol_muted":           list(TOL_MUTED.values()),
    "tol_light":           list(TOL_LIGHT.values()),
    "tol_medium_contrast": list(TOL_MEDIUM_CONTRAST.values()),
    "metbrewer_hiroshige": list(METBREWER_HIROSHIGE.values()),
    "metbrewer_cassatt2":  list(METBREWER_CASSATT2.values()),
    "uk_gov_af":           list(UK_GOV_AF.values()),
    "economist_chart":     list(ECONOMIST_CHART.values()),
    "bbc_bbplot":          list(BBC_BBPLOT.values()),
}


# Per-palette metadata for list_palettes() introspection.
# Keys MUST be byte-identical subset of _PALETTE_REGISTRY keys.
_PALETTE_METADATA: dict[str, dict] = {
    # General CVD-safe baselines
    "tol_bright":          {"category": "general", "publication_grade": "top_journal",
                            "cvd_grade": "strict_pass", "max_colors": 7,
                            "source": "Tol 2021 SRON Technical Note"},
    "okabe_ito":           {"category": "general", "publication_grade": "top_journal",
                            "cvd_grade": "strict_pass", "max_colors": 8,
                            "source": "Wong 2011 Nature Methods; Okabe & Ito 2008 CUD"},
    "high_contrast":       {"category": "general", "publication_grade": "top_journal",
                            "cvd_grade": "strict_pass", "max_colors": 3,
                            "source": "Tol 2021 SRON"},
    "ibm":                 {"category": "general", "publication_grade": "discipline_anchor",
                            "cvd_grade": "baseline_equivalent", "max_colors": 5,
                            "source": "IBM Design Language"},
    "tol_vibrant":         {"category": "general", "publication_grade": "top_journal",
                            "cvd_grade": "strict_pass", "max_colors": 7,
                            "source": "Tol 2021 SRON"},

    # Journal-anchored (ggsci R package, GPL-3 HEX)
    "nature_npg":          {"category": "journal", "publication_grade": "top_journal",
                            "cvd_grade": "baseline_risky", "max_colors": 10,
                            "source": "ggsci (Nan Xiao, GPL-3); Nature Publishing Group"},
    "science_aaas":        {"category": "journal", "publication_grade": "top_journal",
                            "cvd_grade": "baseline_risky", "max_colors": 10,
                            "source": "ggsci; AAAS Science family"},
    "nejm":                {"category": "journal", "publication_grade": "top_journal",
                            "cvd_grade": "baseline_risky", "max_colors": 8,
                            "source": "ggsci; New England Journal of Medicine"},
    "lancet":              {"category": "journal", "publication_grade": "top_journal",
                            "cvd_grade": "baseline_risky", "max_colors": 9,
                            "source": "ggsci (pal_lancet 'lanonc'); The Lancet"},
    "jama":                {"category": "journal", "publication_grade": "top_journal",
                            "cvd_grade": "baseline_risky", "max_colors": 7,
                            "source": "ggsci; JAMA Network"},
    "bmj":                 {"category": "journal", "publication_grade": "top_journal",
                            "cvd_grade": "baseline_risky", "max_colors": 9,
                            "source": "ggsci; BMJ Living Style Guide"},

    # Discipline-anchored + modern supplement
    "economics":           {"category": "discipline", "publication_grade": "top_journal",
                            "cvd_grade": "baseline_risky", "max_colors": 5,
                            "source": "Stata s2color named scheme"},
    "tailwind_slate":      {"category": "aesthetic_supplement",
                            "publication_grade": "aesthetic_supplement",
                            "cvd_grade": "strict_pass", "max_colors": 6,
                            "source": "Tailwind CSS v4 (MIT)"},

    # Aesthetic publication-grade (A0-10 调研)
    "tol_muted":           {"category": "aesthetic_publication_grade",
                            "publication_grade": "top_journal",
                            "cvd_grade": "strict_pass", "max_colors": 9,
                            "source": "Tol 2021 SRON"},
    "tol_light":           {"category": "aesthetic_publication_grade",
                            "publication_grade": "top_journal",
                            "cvd_grade": "strict_pass", "max_colors": 8,
                            "source": "Tol 2021 SRON (fill-oriented)"},
    "tol_medium_contrast": {"category": "aesthetic_publication_grade",
                            "publication_grade": "top_journal",
                            "cvd_grade": "strict_pass", "max_colors": 6,
                            "source": "Tol 2021 SRON (paired)"},
    "metbrewer_hiroshige": {"category": "aesthetic_publication_grade",
                            "publication_grade": "discipline_anchor",
                            "cvd_grade": "baseline_equivalent", "max_colors": 10,
                            "source": "MetBrewer (Mills 2022, CC0); Met Museum Hiroshige"},
    "metbrewer_cassatt2":  {"category": "aesthetic_publication_grade",
                            "publication_grade": "discipline_anchor",
                            "cvd_grade": "strict_pass", "max_colors": 10,
                            "source": "MetBrewer (Mills 2022, CC0); Met Museum Cassatt"},
    "uk_gov_af":           {"category": "aesthetic_publication_grade",
                            "publication_grade": "discipline_anchor",
                            "cvd_grade": "baseline_risky", "max_colors": 6,
                            "source": "UK Gov Analysis Function (afcolours)"},
    "economist_chart":     {"category": "aesthetic_publication_grade",
                            "publication_grade": "discipline_anchor",
                            "cvd_grade": "baseline_risky", "max_colors": 9,
                            "source": "The Economist Visual Style Guide 2017"},
    "bbc_bbplot":          {"category": "aesthetic_publication_grade",
                            "publication_grade": "discipline_anchor",
                            "cvd_grade": "baseline_equivalent", "max_colors": 6,
                            "source": "BBC News VDJ (bbplot R package)"},
}

# Category enumeration (used by list_palettes & get_palette category filter)
_PALETTE_CATEGORIES: tuple[str, ...] = (
    "general",
    "journal",
    "discipline",
    "aesthetic_publication_grade",
    "aesthetic_supplement",
)

_PUBLICATION_GRADES: tuple[str, ...] = (
    "top_journal",
    "discipline_anchor",
    "aesthetic_supplement",
)


# ----- Private helper constants for value formatters & focal lookups -----

_COMMON_FOCALS = {
    "blue":   TOL_BRIGHT["blue"],
    "red":    TOL_BRIGHT["red"],
    "green":  TOL_BRIGHT["green"],
    "orange": OKABE_ITO["orange"],
    "purple": TOL_BRIGHT["purple"],
    "navy":   ECONOMICS["navy"],
    "maroon": ECONOMICS["maroon"],
}

_LATIN_STATS = frozenset({
    "r", "p", "n", "N", "t", "F", "M", "SD", "d", "b", "B",
    "z", "OR", "HR", "SE", "AUC", "R", "Mdn", "g", "U",
    "MS", "SS", "k", "f", "df", "RR",
})

_GREEK_STATS = frozenset({
    "alpha", "beta", "chi", "eta", "omega", "mu", "sigma",
    "tau", "phi", "lambda", "pi", "rho",
})

_POSITION_PRESETS = {
    "top_left":      ((0.05, 0.95), "left",  "top"),
    "top_right":     ((0.95, 0.95), "right", "top"),
    "bottom_left":   ((0.05, 0.05), "left",  "bottom"),
    "bottom_right":  ((0.95, 0.05), "right", "bottom"),
    # Aliases per A3-3 §7 ("upper_left" etc.)
    "upper_left":    ((0.05, 0.95), "left",  "top"),
    "upper_right":   ((0.95, 0.95), "right", "top"),
    "lower_left":    ((0.05, 0.05), "left",  "bottom"),
    "lower_right":   ((0.95, 0.05), "right", "bottom"),
}

_SEQUENTIAL_BUILTINS = {"viridis", "cividis", "plasma", "inferno", "magma"}
_SEQUENTIAL_CUSTOM   = {"Blues", "Oranges"}


def _is_valid_hex(s) -> bool:
    """Return True if *s* is a 7-character #RRGGBB hex string."""
    if not isinstance(s, str) or len(s) != 7 or not s.startswith("#"):
        return False
    try:
        int(s[1:], 16)
        return True
    except ValueError:
        return False


def _format_stat_value(key: str, value) -> str:
    """Format a single stat value according to APA conventions."""
    if isinstance(value, str):
        return value
    k = key.lower()
    if k == "r":
        # 2 decimal, no leading zero (for |value| < 1)
        s = f"{value:.2f}"
        if -1.0 < value < 1.0:
            if s.startswith("-0."):
                return "-" + s[2:]
            if s.startswith("0."):
                return s[1:]
        return s
    if k == "p":
        if value < 0.001:
            return "< .001"
        s = f"{value:.3f}".lstrip("0")
        return f"= {s}"
    if k in ("n", "n_total"):
        return f"{int(value):,}"
    if k == "n":
        return f"{int(value):,}"
    if k in ("d", "g", "b", "B"):
        return f"{value:.2f}"
    if k in ("auc", "hr", "or", "rr"):
        return f"{value:.2f}"
    if isinstance(value, int):
        return f"{value:,}"
    return f"{value:.2f}"


def get_palette(
    n: int,
    name: str = "tol_bright",
    *,
    category: Optional[str] = None,
    return_emphasis: bool = False,
) -> list[str]:
    """Return *n* hex colors from a named palette.

    Parameters
    ----------
    n : int
        Number of colors needed (1 to max length of the palette).
    name : str
        Palette name. Available (21 total after Phase 4 Wave 1):

        General CVD-safe baselines (5):
            'tol_bright' (default, up to 7), 'okabe_ito' (up to 8),
            'high_contrast' (up to 3), 'ibm' (up to 5),
            'tol_vibrant' (up to 7)

        Journal-anchored (6):
            'nature_npg' (up to 10), 'science_aaas' (up to 10),
            'nejm' (up to 8), 'lancet' (up to 9),
            'jama' (up to 7), 'bmj' (up to 9)

        Discipline-anchored (1):
            'economics' (up to 5)

        Aesthetic supplement (1):
            'tailwind_slate' (up to 6)

        Aesthetic publication-grade (8):
            'tol_muted' (up to 9), 'tol_light' (up to 8),
            'tol_medium_contrast' (up to 6),
            'metbrewer_hiroshige' (up to 10),
            'metbrewer_cassatt2' (up to 10),
            'uk_gov_af' (up to 6),
            'economist_chart' (up to 9),
            'bbc_bbplot' (up to 6)

        Deferred aesthetic palettes (slides-only): only available after
        register_aesthetic_palette(name) has been called.
    category : str, optional (keyword-only)
        If provided, validates that *name* belongs to the specified
        category. Available categories: 'general', 'journal',
        'discipline', 'aesthetic_publication_grade',
        'aesthetic_supplement'. Use list_palettes(category=...) to
        discover candidate names.
    return_emphasis : bool, optional (keyword-only)
        If True, returns only the first 2 colors as a focal+reference
        pair where the second is replaced by NEUTRAL['reference']
        (#999999). When True, *n* must be exactly 2.

    Returns
    -------
    list[str]
        List of *n* hex color strings.

    Raises
    ------
    ValueError
        If *n* exceeds the palette's maximum or is < 1.
        If the palette name is unknown.
        If *category* is provided and *name* does not belong to it.
        If *return_emphasis* is True and *n* != 2.

    Examples
    --------
    >>> get_palette(3)                              # default tol_bright
    ['#4477AA', '#EE6677', '#228833']
    >>> get_palette(4, name='lancet')
    ['#00468B', '#ED0000', '#42B540', '#0099B4']
    >>> get_palette(2, name='economics')            # canonical navy+maroon
    ['#1F3A5F', '#7A1F2D']
    >>> get_palette(2, return_emphasis=True)        # focal blue + gray ref
    ['#4477AA', '#999999']
    """
    key = name.lower().replace("-", "_")
    if key not in _PALETTE_REGISTRY:
        available = ", ".join(sorted(_PALETTE_REGISTRY))
        raise ValueError(
            f"Unknown palette '{name}'. Available: {available}"
        )

    # Category guard
    if category is not None:
        meta = _PALETTE_METADATA.get(key)
        if meta is None or meta["category"] != category:
            raise ValueError(
                f"Palette '{name}' is not in category '{category}'. "
                f"Use list_palettes(category='{category}') to discover."
            )

    # Emphasis-pair shortcut
    if return_emphasis:
        if n != 2:
            raise ValueError(
                f"return_emphasis=True requires n=2; got n={n}"
            )
        palette = _PALETTE_REGISTRY[key]
        return [palette[0], NEUTRAL["reference"]]

    palette = _PALETTE_REGISTRY[key]
    if n < 1 or n > len(palette):
        raise ValueError(
            f"Palette '{name}' supports 1-{len(palette)} colors, got {n}."
        )

    # Advisory warnings (do not raise; user explicitly requested this palette)
    # Fill-only palettes: low luminance contrast → not recommended for line / marker plots
    if key == "tol_light" and n >= 4:
        warnings.warn(
            "Palette 'tol_light' is fill-only with low luminance contrast; "
            "not recommended for line/marker plots. Prefer 'tol_bright' or "
            "'tol_muted' for line / scatter figures; reserve 'tol_light' for "
            "stacked bars, choropleth fills, or table backgrounds.",
            UserWarning,
            stacklevel=2,
        )
    # baseline_risky palettes: pair with redundant coding for CVD safety at 5+ colors
    meta = _PALETTE_METADATA.get(key, {})
    if meta.get("cvd_grade") == "baseline_risky" and n >= 5:
        warnings.warn(
            f"Palette '{name}' is baseline_risky for CVD safety at {n}+ colors; "
            "recommend pairing with markers or hatching (MARKERS / HATCHES / "
            "LINE_STYLES in ssci_style.py) so the figure remains interpretable "
            "under all three CVD types and in grayscale.",
            UserWarning,
            stacklevel=2,
        )

    return palette[:n]


def list_palettes(
    category: Optional[str] = None,
    publication_grade: Optional[str] = None,
) -> list[dict]:
    """List registered palettes with metadata for discovery.

    This is the introspection counterpart of get_palette — call this
    to discover candidate names before passing them to get_palette.

    Parameters
    ----------
    category : str, optional
        Filter by category. Valid: 'general', 'journal', 'discipline',
        'aesthetic_publication_grade', 'aesthetic_supplement'.
    publication_grade : str, optional
        Filter by publication_grade. Valid: 'top_journal',
        'discipline_anchor', 'aesthetic_supplement'.

    Returns
    -------
    list[dict]
        Each dict has keys: 'name', 'category', 'publication_grade',
        'cvd_grade', 'max_colors', 'source'. Ordered by category then
        alphabetical within category.

    Raises
    ------
    ValueError
        If *category* or *publication_grade* is not a recognized value.

    Examples
    --------
    >>> for p in list_palettes(category='journal'):
    ...     print(f"{p['name']:15s} max={p['max_colors']}")
    """
    if category is not None and category not in _PALETTE_CATEGORIES:
        raise ValueError(
            f"Unknown category '{category}'. "
            f"Valid: {', '.join(_PALETTE_CATEGORIES)}"
        )
    if publication_grade is not None and publication_grade not in _PUBLICATION_GRADES:
        raise ValueError(
            f"Unknown publication_grade '{publication_grade}'. "
            f"Valid: {', '.join(_PUBLICATION_GRADES)}"
        )

    results: list[dict] = []
    for name in _PALETTE_REGISTRY:
        meta = _PALETTE_METADATA.get(name)
        if meta is None:
            continue
        if category is not None and meta["category"] != category:
            continue
        if publication_grade is not None and meta["publication_grade"] != publication_grade:
            continue
        results.append({"name": name, **meta})

    cat_order = {c: i for i, c in enumerate(_PALETTE_CATEGORIES)}
    results.sort(key=lambda d: (cat_order.get(d["category"], 99), d["name"]))
    return results


def get_emphasis_pair(
    focal: Optional[str] = None,
    *,
    reference: str = "#999999",
) -> tuple[str, str]:
    """Return a (focal, reference) color pair for two-tone emphasis.

    Two-tone emphasis (saturated focal + muted reference) is the
    dominant publication-feel signal in top SSCI journals — Chetty
    navy+maroon, event-study saturated+gray, Kaplan-Meier treatment
    +control all follow this pattern.

    Parameters
    ----------
    focal : str, optional
        Specifies the focal color. Accepted inputs:

        - None (default): uses TOL_BRIGHT['blue'] = '#4477AA'.
        - A 7-character hex string (e.g. '#1F3A5F').
        - A palette name from _PALETTE_REGISTRY (e.g. 'lancet'):
          uses the first color of that palette.
        - One of the named "common focal colors":
            'blue' / 'red' / 'green' / 'orange' / 'purple' / 'navy'
            / 'maroon'.
    reference : str, optional (keyword-only)
        Muted reference color. Default: NEUTRAL['reference'] = '#999999'.

    Returns
    -------
    tuple[str, str]
        (focal_hex, reference_hex).

    Raises
    ------
    ValueError
        If *focal* / *reference* is not a recognized form.

    Examples
    --------
    >>> get_emphasis_pair()
    ('#4477AA', '#999999')
    >>> get_emphasis_pair('navy')
    ('#1F3A5F', '#999999')
    >>> get_emphasis_pair('lancet')
    ('#00468B', '#999999')
    """
    if not _is_valid_hex(reference):
        raise ValueError(
            f"Reference must be a 7-char hex like '#999999'; got '{reference}'."
        )

    if focal is None:
        focal_hex = TOL_BRIGHT["blue"]
    elif _is_valid_hex(focal):
        focal_hex = focal
    elif focal in _COMMON_FOCALS:
        focal_hex = _COMMON_FOCALS[focal]
    elif isinstance(focal, str) and focal.lower().replace("-", "_") in _PALETTE_REGISTRY:
        focal_hex = _PALETTE_REGISTRY[focal.lower().replace("-", "_")][0]
    else:
        raise ValueError(
            f"Unknown focal '{focal}'. Accepted: named focal "
            f"({', '.join(_COMMON_FOCALS)}), palette name "
            f"(see list_palettes()), or 7-char hex string."
        )

    return (focal_hex, reference)


def get_sequential_cmap(name: str = "viridis", N: int = 256):
    """Return a matplotlib Colormap for sequential data.

    Provides a unified entry point for sequential colormaps that
    matches the symmetric get_diverging_cmap() API.

    Parameters
    ----------
    name : str
        Colormap name. Available:

        Matplotlib built-in perceptually uniform (recommended):
            'viridis' (default), 'cividis', 'plasma', 'inferno', 'magma'

        Skill custom (ColorBrewer 9-stop):
            'Blues', 'Oranges'

        Categorical-derived monochromatic:
            'tailwind_slate'
    N : int
        Number of colormap levels. Default 256.

    Returns
    -------
    matplotlib.colors.Colormap

    Raises
    ------
    ValueError
        If *name* is not in the recognized set.

    Examples
    --------
    >>> cmap = get_sequential_cmap('viridis')
    >>> cmap = get_sequential_cmap('Blues')
    """
    if name in _SEQUENTIAL_BUILTINS:
        return plt.get_cmap(name, N)
    if name in _SEQUENTIAL_CUSTOM:
        custom_name = f"ssci_{name}"
        if custom_name not in plt.colormaps:
            stops = SEQUENTIAL[name]
            cmap = mcolors.LinearSegmentedColormap.from_list(
                custom_name, stops, N=256
            )
            plt.colormaps.register(cmap=cmap, name=custom_name)
        return plt.get_cmap(custom_name, N)
    if name == "tailwind_slate":
        stops = list(TAILWIND_SLATE.values())
        return mcolors.LinearSegmentedColormap.from_list(
            "ssci_tailwind_slate", stops, N=N
        )
    available = (
        sorted(_SEQUENTIAL_BUILTINS)
        + sorted(_SEQUENTIAL_CUSTOM)
        + ["tailwind_slate"]
    )
    raise ValueError(
        f"Unknown sequential cmap '{name}'. "
        f"Available: {', '.join(available)}"
    )


def register_aesthetic_palette(
    name: str,
    hex_list: Optional[list[str]] = None,
    *,
    acknowledge_non_publication_grade: bool = True,
) -> None:
    """Register a deferred aesthetic palette into the main registry.

    Aesthetic palettes (Wes Anderson / Studio Ghibli / Nordic Aurora /
    etc.) are NOT publication-grade for top SSCI journals — they have
    zero usage in 15+ real top-journal replication packages (per A0-9
    §3.5). They are suitable for slides, blog posts, course
    illustrations, and personal portfolios.

    Parameters
    ----------
    name : str
        Either a key from AESTHETIC_PALETTES (17 deferred candidates)
        or a custom name (when hex_list is provided).
    hex_list : list of str, optional
        Custom hex list of 2-12 colors. Each must be a 7-char hex.
        If None, *name* must be in AESTHETIC_PALETTES.
    acknowledge_non_publication_grade : bool, optional (keyword-only)
        Must be True (default). Forces caller to read parameter name
        and acknowledge slides-only use.

    Returns
    -------
    None

    Raises
    ------
    ValueError
        If *name* unknown or *hex_list* invalid.

    Warns
    -----
    UserWarning
        On every successful registration.

    Examples
    --------
    >>> register_aesthetic_palette('nordic_aurora')
    >>> register_aesthetic_palette('my_brand', hex_list=['#1B365D', '#C9242E'])
    """
    if not acknowledge_non_publication_grade:
        raise ValueError(
            "acknowledge_non_publication_grade must be True. This "
            "explicit parameter forces callers to confirm they "
            "understand that aesthetic palettes are slides-only."
        )

    key = name.lower().replace("-", "_")

    # Anti-shadow guard
    if key in _PALETTE_REGISTRY and key not in AESTHETIC_PALETTES:
        raise ValueError(
            f"Cannot register '{name}' — already in main registry as "
            f"a publication-grade palette. Aesthetic registration is "
            f"only for deferred candidates or new custom names."
        )

    if hex_list is None:
        if name not in AESTHETIC_PALETTES:
            available = ", ".join(sorted(AESTHETIC_PALETTES))
            raise ValueError(
                f"'{name}' not in AESTHETIC_PALETTES and no hex_list "
                f"provided. Available built-in aesthetic palettes: "
                f"{available}"
            )
        resolved_hex = AESTHETIC_PALETTES[name]
        if not resolved_hex:
            raise ValueError(
                f"AESTHETIC_PALETTES['{name}'] has no HEX values."
            )
    else:
        resolved_hex = list(hex_list)

    if not 2 <= len(resolved_hex) <= 12:
        raise ValueError(
            f"hex_list must have 2-12 colors; got {len(resolved_hex)}."
        )
    for h in resolved_hex:
        if not _is_valid_hex(h):
            raise ValueError(
                f"Invalid hex '{h}' in hex_list (must be 7-char like "
                f"'#RRGGBB', no alpha channel)."
            )

    _PALETTE_REGISTRY[key] = resolved_hex
    _PALETTE_METADATA[key] = {
        "category": "aesthetic_supplement",
        "publication_grade": "aesthetic_supplement",
        "cvd_grade": "unknown",
        "max_colors": len(resolved_hex),
        "source": "user-registered aesthetic palette",
    }
    warnings.warn(
        f"Palette '{name}' is for presentation/slides only and has "
        f"no top SSCI publication-grade evidence. For paper "
        f"submissions use a journal-anchored palette (nature_npg, "
        f"nejm, lancet, jama, bmj) or a CVD-safe baseline "
        f"(tol_bright, okabe_ito).",
        UserWarning,
        stacklevel=2,
    )


def get_grayscale(n: int) -> list[str]:
    """Return *n* grayscale hex values (2-5).

    Parameters
    ----------
    n : int
        Number of gray levels (2 to 5).

    Returns
    -------
    list[str]
        List of *n* hex gray strings from dark to light.
    """
    if n not in GRAYSCALE:
        raise ValueError(f"Grayscale supports 2-5 groups, got {n}.")
    return GRAYSCALE[n]


def get_diverging_cmap(name: str = "BuRd", N: int = 256):
    """Return a matplotlib LinearSegmentedColormap for diverging data.

    Parameters
    ----------
    name : str
        One of 'BuRd', 'PRGn', 'sunset'.
    N : int
        Number of colormap levels.

    Returns
    -------
    matplotlib.colors.LinearSegmentedColormap
    """
    if name not in DIVERGING:
        raise ValueError(
            f"Unknown diverging map '{name}'. "
            f"Available: {', '.join(DIVERGING)}"
        )
    return mcolors.LinearSegmentedColormap.from_list(
        f"ssci_{name}", DIVERGING[name], N=N
    )


# =====================================================================
# 6. HELPER FUNCTIONS
# =====================================================================

# --- 6.1 Save figure -------------------------------------------------

def save_figure(
    fig,
    base_name: str,
    output_dir: str = ".",
    dpi: int = 600,
    formats: Sequence[str] = ("pdf", "png"),
) -> list[str]:
    """Save a figure in one or more formats.

    Parameters
    ----------
    fig : matplotlib.figure.Figure
        The figure to save.
    base_name : str
        File stem without extension (e.g. 'fig_1').
    output_dir : str
        Directory for output files. Created if it does not exist.
    dpi : int
        Resolution for raster formats (PNG, TIFF). Default 600.
    formats : sequence of str
        Output formats. Supported: 'pdf', 'png', 'tiff', 'eps', 'svg'.
        Default ('pdf', 'png').

    Returns
    -------
    list[str]
        Paths of saved files.

    Notes
    -----
    Internal fixes (A1-7):
    - TIFF outputs are converted from RGBA to RGB on white background
      (journals reject transparent TIFF).
    - fig.canvas.draw() is invoked between format outputs so multi-
      format renders share consistent canvas state.
    """
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)

    saved: list[str] = []
    # A6-2 fix: suppress non-actionable matplotlib UserWarnings emitted
    # from internal constrained_layout/tight_layout interactions during
    # draw/savefig. These warnings (e.g. "no gridspecs with layoutgrids")
    # do not affect output quality and reflect matplotlib's internal
    # gridspec accounting on certain figures that mix add_inset /
    # add_marginal_hist / mosaic layouts.
    with warnings.catch_warnings():
        warnings.filterwarnings(
            "ignore",
            message=r".*no gridspecs with layoutgrids.*",
            category=UserWarning,
        )
        warnings.filterwarnings(
            "ignore",
            message=r".*layout engine that is incompatible with.*",
            category=UserWarning,
        )
        for fmt in formats:
            fmt_lower = fmt.lower()

            # P1-4 fix: flush mutable state between savefig calls (R-E5)
            fig.canvas.draw()

            if fmt_lower == "tiff":
                png_tmp = out / f"{base_name}__tmp.png"
                fig.savefig(
                    str(png_tmp), format="png", dpi=dpi,
                    bbox_inches="tight", facecolor="white", edgecolor="none",
                )
                tiff_path = out / f"{base_name}.tiff"
                try:
                    from PIL import Image
                    img = Image.open(str(png_tmp))
                    # P1-3 fix: TIFF RGB conversion with white bg (R-E6)
                    if img.mode == "RGBA":
                        bg = Image.new("RGB", img.size, (255, 255, 255))
                        bg.paste(img, mask=img.split()[3])
                        img = bg
                    else:
                        img = img.convert("RGB")
                    img.save(str(tiff_path), compression="tiff_lzw")
                    del img
                    png_tmp.unlink()
                    saved.append(str(tiff_path))
                    print(f"Saved: {tiff_path}")
                except ImportError:
                    final_png = out / f"{base_name}.png"
                    png_tmp.rename(final_png)
                    saved.append(str(final_png))
                    print(f"Pillow not installed; saved PNG instead: "
                          f"{final_png}")
            else:
                path = out / f"{base_name}.{fmt_lower}"
                fig.savefig(
                    str(path), format=fmt_lower, dpi=dpi,
                    bbox_inches="tight", facecolor="white", edgecolor="none",
                )
                saved.append(str(path))
                print(f"Saved: {path}")

    return saved


# --- 6.2 Spine removal -----------------------------------------------

def remove_spines(
    ax,
    keep: tuple[str, ...] = ("bottom", "left"),
) -> None:
    """Remove axis spines except those listed in *keep*.

    Parameters
    ----------
    ax : matplotlib.axes.Axes
        Target axes.
    keep : tuple of str
        Spine names to keep. Default ('bottom', 'left') gives APA L-shape.
    """
    for spine in ("top", "bottom", "left", "right"):
        ax.spines[spine].set_visible(spine in keep)


# --- 6.3 Significance bracket ----------------------------------------

def add_significance_bracket(
    ax,
    x1: float,
    x2: float,
    y: float,
    p_value: float,
    height: float = 0.02,
    text_offset: float = 0.01,
    lw: float = 1.0,
    color: str = "#000000",
) -> None:
    """Draw a bracket between two x-positions with a significance annotation.

    Parameters
    ----------
    ax : matplotlib.axes.Axes
    x1, x2 : float
        Left and right x-coordinates of the bracket.
    y : float
        Y-coordinate of the bracket baseline (data coords).
    p_value : float
        The p-value; automatically converted to stars.
    height : float
        Vertical extent of the bracket tips, in axes fraction.
    text_offset : float
        Gap between bracket top and the text, in axes fraction.
    lw : float
        Line width of the bracket.
    color : str
        Bracket color.

    Notes
    -----
    The non-significant text is 'n.s.' (APA Style Guide convention),
    produced directly by p_to_stars() since the D10 bug 3 fix.
    """
    stars = p_to_stars(p_value)
    # D10 bug 3 fix: p_to_stars now returns 'n.s.' directly — no
    # re-mapping needed here (the legacy `if stars == "ns": stars = "n.s."`
    # block was removed for consistency).

    y_range = ax.get_ylim()[1] - ax.get_ylim()[0]
    h = height * y_range
    t_off = text_offset * y_range

    ax.plot(
        [x1, x1, x2, x2],
        [y, y + h, y + h, y],
        lw=lw, color=color, clip_on=False,
    )
    ax.text(
        (x1 + x2) / 2, y + h + t_off, stars,
        ha="center", va="bottom", fontsize=8, color=color,
    )


# --- 6.4 p-value formatting ------------------------------------------

def format_p_value(p: float, style: str = "apa") -> str:
    """Format a p-value per APA 7th Edition conventions.

    Parameters
    ----------
    p : float
        The p-value (must be in [0, 1]).
    style : str
        - 'apa' (default): APA 7th Edition italic *p* notation.
        - 'stars': significance stars ('***', '**', '*', 'n.s.').
        - 'exact': plain numeric string with 3 decimal places.

    Returns
    -------
    str
        Formatted p-value string.

    Raises
    ------
    ValueError
        If *p* is negative or *style* is not recognized.
    """
    if p < 0:
        raise ValueError(f"p-value must be non-negative, got {p}")
    if p > 1:
        raise ValueError(f"p-value must be at most 1.0, got {p}")

    if style == "stars":
        return p_to_stars(p)

    if style == "exact":
        if p < 0.001:
            return "< .001"
        if p >= 1.0:
            return "1.000"
        return f"{p:.3f}".lstrip("0")

    if style != "apa":
        raise ValueError(
            f"Unknown style '{style}'. Supported: 'apa', 'stars', 'exact'."
        )

    if p < 0.001:
        return "*p* < .001"
    if p >= 1.0:
        return "*p* > .999"
    formatted = f"{p:.3f}".lstrip("0")
    return f"*p* = {formatted}"


def p_to_stars(p: float) -> str:
    """Convert a p-value to APA significance stars.

    Parameters
    ----------
    p : float
        The p-value (must be non-negative).

    Returns
    -------
    str
        '***' if p < .001, '**' if p < .01, '*' if p < .05,
        'n.s.' (with periods, per APA Style Guide convention) otherwise.

    Raises
    ------
    ValueError
        If *p* is negative.

    Notes
    -----
    D10 bug 3 fix: previous versions returned 'ns' (no periods); now
    consistent with add_significance_bracket output of 'n.s.'.
    """
    if p < 0:
        raise ValueError(f"p-value must be non-negative, got {p}")
    if p > 1:
        raise ValueError(f"p-value must be at most 1.0, got {p}")
    if p < 0.001:
        return "***"
    if p < 0.01:
        return "**"
    if p < 0.05:
        return "*"
    return "n.s."


# --- 6.5 APA figure text (Markdown, NOT drawn on figure) -------------

def format_apa_figure_text(
    figure_number: int,
    title: str,
    note_text: Optional[str] = None,
    specific_notes: Optional[list[str]] = None,
    p_levels: Optional[list[tuple[str, str]]] = None,
    *,
    error_bar_type: Optional[str] = None,
    model_fit: Optional[dict] = None,
    zwsp: bool = True,
) -> str:
    """Generate APA 7th Edition figure description as Markdown text.

    This text is meant to be placed in the manuscript body, NOT
    embedded in the figure image file.

    Parameters
    ----------
    figure_number : int
        Sequential figure number (1, 2, ...).
    title : str
        Figure title in Title Case. Will be wrapped in italics.
    note_text : str, optional
        General note content (without the leading 'Note.' prefix).
    specific_notes : list of str, optional
        Specific notes (each prefixed by the caller).
    p_levels : list of (stars, threshold), optional
        Probability levels, e.g. [('*', '.05'), ('**', '.01')].
    error_bar_type : str, optional (keyword-only)
        Auto-appends an error-bar interpretation sentence:
        'se' / 'sd' / '95ci' / 'within_subject_ci'.
        Skipped if note_text already mentions 'error bar'.
    model_fit : dict, optional (keyword-only)
        Model-fit indices (chi2, df, p, cfi, tli, rmsea, rmsea_ci, srmr).
    zwsp : bool, optional (keyword-only)
        If True (default), inserts U+200B zero-width space between
        stars and `*p*` to prevent Markdown emphasis collisions.

    Returns
    -------
    str
        Multi-line Markdown string following APA 7th Edition format.

    Examples
    --------
    >>> txt = format_apa_figure_text(
    ...     1, 'Mean Anxiety by Condition',
    ...     note_text='Solid line: treatment.',
    ...     error_bar_type='95ci',
    ... )
    """
    lines: list[str] = []

    lines.append(f"**Figure {figure_number}**")
    lines.append("")
    lines.append(f"*{title}*")
    lines.append("")

    eff_note = note_text or ""
    if error_bar_type is not None:
        eb_map = {
            "se":   "Error bars represent standard errors.",
            "sd":   "Error bars represent standard deviations.",
            "95ci": "Error bars represent 95% confidence intervals.",
            "within_subject_ci": (
                "Error bars represent within-subject 95% confidence "
                "intervals (Morey, 2008)."
            ),
        }
        if error_bar_type not in eb_map:
            raise ValueError(
                f"Unknown error_bar_type '{error_bar_type}'. "
                f"Valid: {', '.join(eb_map)}"
            )
        if "error bar" not in eff_note.lower():
            eff_note = (eff_note + " " + eb_map[error_bar_type]).strip()

    if eff_note:
        lines.append(f"*Note.* {eff_note}")
        lines.append("")

    if specific_notes:
        lines.append(" ".join(specific_notes))
        lines.append("")

    if model_fit:
        parts = []
        if "chi2" in model_fit and "df" in model_fit:
            parts.append(f"χ²({model_fit['df']}) = {model_fit['chi2']:.2f}")
        if "p" in model_fit:
            p_val = model_fit["p"]
            if p_val < 0.001:
                parts.append("*p* < .001")
            else:
                parts.append(f"*p* = {p_val:.3f}".replace("= 0.", "= ."))
        if "cfi" in model_fit:
            parts.append(f"CFI = {model_fit['cfi']:.2f}".replace("= 0.", "= ."))
        if "tli" in model_fit:
            parts.append(f"TLI = {model_fit['tli']:.2f}".replace("= 0.", "= ."))
        if "rmsea" in model_fit:
            r = f"RMSEA = {model_fit['rmsea']:.3f}".replace("= 0.", "= .")
            parts.append(r)
        if "rmsea_ci" in model_fit:
            lo, hi = model_fit["rmsea_ci"]
            ci_str = (
                f"90% CI [{lo:.3f}".replace("[0.", "[.") +
                f", {hi:.3f}]".replace(" 0.", " .")
            )
            parts.append(ci_str)
        if "srmr" in model_fit:
            parts.append(
                f"SRMR = {model_fit['srmr']:.3f}".replace("= 0.", "= .")
            )
        lines.append("Model fit: " + ", ".join(parts) + ".")
        lines.append("")

    if p_levels:
        zwsp_char = "​" if zwsp else ""
        parts = [
            f"{stars}{zwsp_char}*p* < {thresh}"
            for stars, thresh in p_levels
        ]
        lines.append(". ".join(parts) + ".")

    return "\n".join(lines).rstrip()


# --- 6.6 Panel labels ------------------------------------------------

def add_panel_labels(
    axes,
    labels: Optional[Sequence[str]] = None,
    style: Optional[str] = None,
    fontsize: Optional[int] = None,
    fontweight: str = "bold",
    x: float = -0.05,
    y: float = 1.08,
    *,
    journal: Optional[str] = None,
    prefix: str = "",
    suffix: str = "",
    overlay_bg: Optional[str] = None,
) -> None:
    """Add panel labels (A, B, C, ...) to a sequence of axes.

    When *style* and *fontsize* are left at their defaults (None),
    the active journal preset is consulted (caller-override-wins
    precedence). For example, after apply_style(journal='psych_science'),
    add_panel_labels(axes) produces lowercase 18pt bold ('a', 'b', 'c')
    per Psychological Science author guidelines (D10 bug 2 fix).

    Parameters
    ----------
    axes : array-like of Axes
        Accepts a flat list, 1-D or 2-D ndarray, or dict.
    labels : sequence of str, optional
        Custom labels. If None, auto-generated based on *style*.
    style : str, optional
        'upper' → A, B, C; 'lower' → a, b, c.
        If None, reads _ACTIVE_PRESET.get('panel_label_case', 'upper').
    fontsize : int, optional
        Label font size. If None, reads
        _ACTIVE_PRESET.get('panel_label_size', 12).
        Default 12 pt aligns with majority APA-journal convention
        (see CHANGELOG v2.0.1; was 14 pt prior to Phase 7 polish).
    fontweight : str, optional
        Font weight. Default 'bold'.
    x, y : float, optional
        Position in axes fraction. Default (-0.05, 1.08).
    journal : str, optional (keyword-only)
        Explicitly use a journal preset's panel_label_* fields.
    prefix : str, optional (keyword-only)
        Text prepended to each label.
    suffix : str, optional (keyword-only)
        Text appended.
    overlay_bg : str, optional (keyword-only)
        Background color for each label (rounded rectangle patch).

    Returns
    -------
    None

    Raises
    ------
    ValueError
        If *journal* is provided but unknown.
        If *labels* length mismatches *axes*.

    Examples
    --------
    >>> apply_style()
    >>> add_panel_labels(axes)                  # 'A', 'B', 'C' 12pt
    >>> apply_style(journal='psych_science')
    >>> add_panel_labels(axes)                  # 'a', 'b', 'c' 18pt
    >>> add_panel_labels(axes, prefix='(', suffix=')')  # '(A)' '(B)' '(C)'
    >>> add_panel_labels(axes, journal='nature')  # 'a', 'b', 'c' 9pt
    """
    if journal is not None:
        key = journal.lower().replace(" ", "_").replace("-", "_")
        if key not in JOURNAL_PRESETS:
            available = ", ".join(sorted(JOURNAL_PRESETS))
            raise ValueError(
                f"Unknown journal '{journal}'. Available: {available}"
            )
        preset_ctx = JOURNAL_PRESETS[key]
    else:
        preset_ctx = _ACTIVE_PRESET

    eff_style = (
        style
        if style is not None
        else preset_ctx.get("panel_label_case", "upper")
    )
    eff_fontsize = (
        fontsize
        if fontsize is not None
        else preset_ctx.get("panel_label_size", 12)
    )

    if overlay_bg == "auto":
        overlay_bg = preset_ctx.get("panel_label_overlay_bg", None)

    if hasattr(axes, "values") and not hasattr(axes, "ravel"):
        flat = list(axes.values())
    else:
        flat = list(np.asarray(axes).ravel())

    if labels is None:
        base = [chr(i) for i in range(65, 65 + len(flat))]
        labels = [c.lower() for c in base] if eff_style == "lower" else base
    elif len(labels) != len(flat):
        raise ValueError(
            f"Got {len(labels)} labels but {len(flat)} axes."
        )

    labels = [f"{prefix}{lbl}{suffix}" for lbl in labels]

    for ax, label in zip(flat, labels):
        bbox = None
        if overlay_bg is not None:
            bbox = dict(
                boxstyle="round,pad=0.2",
                facecolor=overlay_bg,
                edgecolor="none",
                alpha=0.85,
            )
        ax.text(
            x, y, label,
            transform=ax.transAxes,
            fontsize=eff_fontsize, fontweight=fontweight,
            va="top", ha="right",
            bbox=bbox,
        )


# --- 6.7 Legend setup -------------------------------------------------

def setup_legend(
    ax,
    loc: str = "best",
    ncol: int = 1,
    frameon: bool = False,
    title: Optional[str] = None,
    fontsize: Optional[int] = None,
    **kwargs,
):
    """Create a clean legend following APA conventions.

    Parameters
    ----------
    ax : matplotlib.axes.Axes
    loc : str
        Legend location (default 'best').
    ncol : int
        Number of columns.
    frameon : bool
        Whether to draw a frame. Default False (APA style).
    title : str, optional
        Legend title.
    fontsize : int, optional
        Override label font size.
    **kwargs
        Passed to ax.legend().

    Returns
    -------
    matplotlib.legend.Legend
    """
    kw: dict = {
        "loc": loc,
        "ncol": ncol,
        "frameon": frameon,
        "handlelength": 1.5,
        "handletextpad": 0.5,
        "labelspacing": 0.3,
    }
    if title:
        kw["title"] = title
    if fontsize:
        kw["fontsize"] = fontsize
    kw.update(kwargs)
    return ax.legend(**kw)


# --- 6.8 Effect size annotation ---------------------------------------

def annotate_effect_size(
    ax,
    d: float,
    ci: Optional[tuple[float, float]] = None,
    x: float = 0.95,
    y: float = 0.95,
    fontsize: int = 8,
    label: str = "d",
) -> None:
    """Annotate an effect size (with optional CI) on the axes.

    Parameters
    ----------
    ax : matplotlib.axes.Axes
    d : float
        Effect size value (e.g. Cohen's d).
    ci : tuple of (float, float), optional
        95% confidence interval bounds.
    x, y : float
        Position in axes fraction.
    fontsize : int
        Font size for the annotation.
    label : str
        Label for the effect size metric (e.g. 'd', 'g', 'r').
    """
    txt = f"$\\mathit{{{label}}}$ = {d:.2f}"
    if ci is not None:
        txt += f", 95% CI [{ci[0]:.2f}, {ci[1]:.2f}]"
    ax.text(
        x, y, txt,
        transform=ax.transAxes,
        fontsize=fontsize, ha="right", va="top",
    )


# --- 6.9 Inline statistics cluster (NEW Wave 1) -----------------------

_GREEK_LATEX = {
    "alpha": r"\alpha", "beta": r"\beta",
    "chi": r"\chi", "eta": r"\eta",
    "omega": r"\omega", "mu": r"\mu",
    "sigma": r"\sigma", "tau": r"\tau",
    "phi": r"\phi", "lambda": r"\lambda",
    "pi": r"\pi", "rho": r"\rho",
    "delta": r"\delta", "epsilon": r"\epsilon",
    "gamma": r"\gamma", "kappa": r"\kappa",
    "theta": r"\theta", "xi": r"\xi",
    "zeta": r"\zeta", "nu": r"\nu",
    "psi": r"\psi", "iota": r"\iota",
    "upsilon": r"\upsilon", "Delta": r"\Delta",
}

# Greek base names (lowercase, deduped) sorted by length desc so the
# longest prefix matches first -- avoids ``eta2`` being mis-parsed as
# base=``et`` + sub=``a`` + super=``2``.
_GREEK_NAMES_BY_LENGTH = sorted(
    {name.lower() for name in _GREEK_LATEX}, key=len, reverse=True
)


def _match_greek_prefix(token: str):
    """Return ``(base_name, remainder)`` if ``token`` starts with a known
    Greek base name (case-insensitive); else ``None``.

    Matches the longest possible Greek base so that ``eta2`` -> (``eta``,
    ``2``) and ``upsilon2`` -> (``upsilon``, ``2``) rather than being
    truncated to a shorter prefix. The returned ``base_name`` is the
    ``_GREEK_LATEX`` key whose case matches the token's leading letter
    (so ``Delta2`` -> ``Delta`` -> ``\\Delta``; ``delta2`` -> ``delta`` ->
    ``\\delta``).
    """
    lowered = token.lower()
    for name in _GREEK_NAMES_BY_LENGTH:
        name_lc = name.lower()
        if lowered.startswith(name_lc):
            # Choose case-matching key: prefer the variant whose first letter
            # matches the token's first letter case.
            leading = token[:1]
            if leading.isupper():
                cap_name = name_lc[:1].upper() + name_lc[1:]
                if cap_name in _GREEK_LATEX:
                    return cap_name, token[len(name):]
            return name_lc, token[len(name):]
    return None


def _italicize_key(key: str) -> str:
    """Wrap Latin statistical keys in mathtext italic; leave Greek upright.

    Recognized patterns (in order):
      1. Single-char Latin in ``_LATIN_STATS`` -> italic via ``\\mathit{...}``
      2. Single Greek name in ``_GREEK_STATS`` -> upright Greek glyph
      3. Compound keys (multi-char Latin + superscript, Greek + sub/super,
         Delta-prefixed forms, ``BF_10`` family, ``R_adj`` family) -- see
         ``_try_render_compound_key``.

    Keys already wrapped in ``$...$`` (raw mathtext) are returned unchanged
    so callers can pass pre-formatted strings without double-wrapping.
    Unrecognized keys fall through verbatim.
    """
    if key in _LATIN_STATS:
        return f"$\\mathit{{{key}}}$"
    if key in _GREEK_STATS:
        greek_map = {
            "alpha": r"$\alpha$", "beta": r"$\beta$",
            "chi": r"$\chi$", "eta": r"$\eta$",
            "omega": r"$\omega$", "mu": r"$\mu$",
            "sigma": r"$\sigma$", "tau": r"$\tau$",
            "phi": r"$\phi$", "lambda": r"$\lambda$",
            "pi": r"$\pi$", "rho": r"$\rho$",
        }
        return greek_map.get(key, key)
    # Raw mathtext already supplied by caller -- pass through verbatim.
    if isinstance(key, str) and key.startswith("$") and key.endswith("$"):
        return key
    # Multi-char compound keys (R2, eta2, etap2, DeltaR2, BF10, R_adj, ...)
    rendered = _try_render_compound_key(key)
    if rendered is not None:
        return rendered
    # SE-1: heuristic warning before fall-through.
    # If the key looks like it could be a statistical symbol (contains a
    # digit, caret, underscore, or any non-ASCII character) but did not
    # match any known single-char or compound pattern, warn the caller
    # before rendering it verbatim. Plain English words ("Slope",
    # "Intercept", "N obs") contain none of these markers and pass silently.
    if isinstance(key, str) and re.search(r"[\d^_]|[^\x00-\x7F]", key):
        warnings.warn(
            f"add_inline_stats key '{key}' looks like a statistical symbol "
            f"but didn't match any known pattern; rendered as plain text. "
            f"Pass raw mathtext (e.g. r'$\\eta^2$') to bypass auto-italic, "
            f"or report missing pattern.",
            UserWarning,
            stacklevel=3,
        )
    return key


def _try_render_compound_key(key: str):
    """Render multi-character statistical keys per APA 7 §6.42 / §11.4.

    Returns a mathtext string when a known pattern matches, else ``None``.
    Patterns covered:

    ===========================  ===================================
    Input form                   Output
    ===========================  ===================================
    ``R2`` / ``R^2``             ``$\\mathit{R}^{2}$``
    ``f2`` / ``d2`` / ``I2``     ``$\\mathit{X}^{2}$``
    ``eta2`` / ``chi2``          ``$\\eta^{2}$`` (Greek upright)
    ``etap2`` / ``eta_p2``       ``$\\eta_{p}^{2}$``
    ``DeltaR2`` / ``deltaR2``    ``$\\Delta\\mathit{R}^{2}$``
    ``Deltaeta2``                ``$\\Delta\\eta^{2}$``
    ``BF10`` / ``BF_10``         ``$\\mathrm{BF}_{10}$``
    ``R_adj``                    ``$\\mathit{R}_{\\mathrm{adj}}$``
    ===========================  ===================================

    The function is conservative: anything that does not match an
    explicit pattern returns ``None`` so the caller falls through.
    """
    if not isinstance(key, str) or not key:
        return None

    # --- Bayes factor family: BF10, BF_10, BF01, BF_01 -----------------
    m = re.fullmatch(r"BF_?(\d+)", key)
    if m:
        return rf"$\mathrm{{BF}}_{{{m.group(1)}}}$"

    # --- Delta prefix: DeltaR2, deltaR2, DeltaR^2, Deltaeta2 -----------
    m = re.fullmatch(r"[Dd]elta(.+)", key)
    if m:
        inner = _try_render_compound_key(m.group(1))
        if inner is None:
            # Try the inner part as a single-char Latin or known Greek too.
            inner = _italicize_key(m.group(1))
        # Strip the surrounding $...$ to splice inside one math env.
        if inner.startswith("$") and inner.endswith("$"):
            inner_body = inner[1:-1]
        else:
            inner_body = inner
        return rf"$\Delta{inner_body}$"

    # --- Greek base + optional subscript letter + superscript digits ---
    # Examples: eta2, chi2, omega2, sigma2, tau2, etap2, eta_p2.
    # Match the longest Greek base prefix first so ``eta2`` is not mis-split
    # as base=``et`` + sub=``a`` + super=``2``.
    greek_match = _match_greek_prefix(key)
    if greek_match is not None:
        base_name, remainder = greek_match
        greek_latex = _GREEK_LATEX[base_name]
        # remainder must be: optional ([a-zA-Z]) or _([a-zA-Z]) then \d+
        sub_super = re.fullmatch(r"_?([a-zA-Z])?(\d+)", remainder)
        if sub_super:
            sub_letter, super_digits = sub_super.group(1), sub_super.group(2)
            if sub_letter:
                return rf"${greek_latex}_{{{sub_letter}}}^{{{super_digits}}}$"
            return rf"${greek_latex}^{{{super_digits}}}$"

    # --- Latin single-char + superscript digits: R2, f2, d2 ------------
    m = re.fullmatch(r"([A-Za-z])(\d+)", key)
    if m:
        base, super_digits = m.group(1), m.group(2)
        if base in _LATIN_STATS:
            return rf"$\mathit{{{base}}}^{{{super_digits}}}$"

    # --- Latin + caret superscript: R^2, f^2 ---------------------------
    m = re.fullmatch(r"([A-Za-z])\^(\d+)", key)
    if m:
        base, super_digits = m.group(1), m.group(2)
        if base in _LATIN_STATS:
            return rf"$\mathit{{{base}}}^{{{super_digits}}}$"
        if base.lower() in _GREEK_LATEX:
            return rf"${_GREEK_LATEX[base.lower()]}^{{{super_digits}}}$"

    # --- Latin + underscore subscript word: R_adj, M_total -------------
    m = re.fullmatch(r"([A-Za-z])_([A-Za-z][A-Za-z0-9]*)", key)
    if m:
        base, sub = m.group(1), m.group(2)
        if base in _LATIN_STATS:
            return rf"$\mathit{{{base}}}_{{\mathrm{{{sub}}}}}$"

    return None


def add_inline_stats(
    ax,
    items,
    position="top_left",
    *,
    fontsize: Optional[int] = None,
    sep: str = "\n",
    bbox: bool = False,
    bbox_facecolor: str = "white",
    bbox_alpha: float = 0.85,
    italic_latin: bool = True,
):
    """Render inline statistical annotations on an Axes (Chetty-style).

    Inline statistics are the single strongest publication-feel signal
    in top SSCI journals. Latin stat keys auto-wrap in $\\mathit{...}$
    for APA 7 §6.42 italic rendering; Greek keys stay upright.

    Parameters
    ----------
    ax : matplotlib.axes.Axes
        Target axes.
    items : dict or sequence of tuple
        Accepts:
        - dict[str, Union[float, int, str]]
        - list of (key, value) or (key, value, ci) tuples
    position : str or tuple[float, float]
        Either an anchor preset ('top_left'/'upper_left', ...) or an
        explicit (x, y) tuple in axes fraction.
    fontsize : int, optional (keyword-only)
        If None, reads _ACTIVE_PRESET.get('inline_stats_size', 8).
    sep : str, optional (keyword-only)
        Separator between items. Default '\\n'.
    bbox : bool, optional (keyword-only)
        If True, draws a semitransparent background box.
    bbox_facecolor : str, optional (keyword-only)
        Background color when bbox=True. Default 'white'.
    bbox_alpha : float, optional (keyword-only)
        Background alpha when bbox=True. Default 0.85.
    italic_latin : bool, optional (keyword-only)
        If True (default), Latin keys auto-italicize.

    Returns
    -------
    matplotlib.text.Text

    Examples
    --------
    >>> add_inline_stats(ax, {'slope': 0.35, 'r': 0.71, 'p': 0.0002, 'n': 1248})
    >>> add_inline_stats(ax, [('r', 0.42, (0.35, 0.48)), ('n', 480)],
    ...                  position='upper_left')
    """
    if isinstance(position, str):
        if position not in _POSITION_PRESETS:
            raise ValueError(
                f"Unknown position '{position}'. "
                f"Valid: {', '.join(sorted(set(_POSITION_PRESETS)))}, or (x, y) tuple."
            )
        (x, y), ha, va = _POSITION_PRESETS[position]
    else:
        x, y = position
        ha, va = "left", "top"

    if fontsize is None:
        fontsize = _ACTIVE_PRESET.get("inline_stats_size", 8)

    parsed: list[tuple] = []
    if isinstance(items, dict):
        for k, v in items.items():
            parsed.append((k, v, None))
    else:
        for entry in items:
            if not isinstance(entry, (tuple, list)):
                raise ValueError(
                    f"Each item must be (key, value) or (key, value, ci); got {entry!r}"
                )
            if len(entry) == 2:
                parsed.append((entry[0], entry[1], None))
            elif len(entry) == 3:
                parsed.append((entry[0], entry[1], entry[2]))
            else:
                raise ValueError(
                    f"Each item must be 2- or 3-tuple; got length {len(entry)}"
                )

    lines: list[str] = []
    for k, v, ci in parsed:
        if italic_latin:
            key_text = _italicize_key(k)
        else:
            key_text = k
        formatted_value = _format_stat_value(k, v)

        if k.lower() == "p":
            line = f"{key_text} {formatted_value}"
        else:
            line = f"{key_text} = {formatted_value}"

        if ci is not None:
            try:
                lo, hi = ci
                line += f", 95% CI [{lo:.2f}, {hi:.2f}]"
            except (ValueError, TypeError):
                pass

        lines.append(line)

    text_block = sep.join(lines)

    bbox_kwargs = None
    if bbox:
        bbox_kwargs = dict(
            boxstyle="round,pad=0.3",
            facecolor=bbox_facecolor,
            edgecolor="none",
            alpha=bbox_alpha,
        )

    txt = ax.text(
        x, y, text_block,
        transform=ax.transAxes,
        fontsize=fontsize,
        ha=ha, va=va,
        bbox=bbox_kwargs,
    )
    return txt


# --- 6.10 Reference line (NEW Wave 1) ---------------------------------

def add_reference_line(
    ax,
    value: float,
    orientation: str = "horizontal",
    *,
    color: Optional[str] = None,
    linestyle: str = "--",
    linewidth: float = 0.8,
    alpha: float = 0.7,
    label: Optional[str] = None,
    label_position: str = "right_top",
    label_fontsize: Optional[int] = None,
    zorder: float = 0.5,
):
    """Add a dashed gray reference line with optional inline label.

    Reference lines mark theoretically meaningful values (zero,
    cutoffs, chance levels, null hypotheses). Used in event-study
    plots (zero pre-treatment), ROC plots (diagonal chance), forest
    plots (null effect), and Bland-Altman plots (LOA).

    Parameters
    ----------
    ax : matplotlib.axes.Axes
    value : float
        The reference value on the perpendicular axis.
    orientation : str
        'horizontal' (default) or 'vertical'. Aliases 'h' / 'v' accepted.
    color : str, optional (keyword-only)
        Line color. If None, uses NEUTRAL['reference'] = '#999999'.
    linestyle : str, optional (keyword-only)
        Line style. Default '--'.
    linewidth : float, optional (keyword-only)
        Line width. Default 0.8.
    alpha : float, optional (keyword-only)
        Transparency. Default 0.7.
    label : str, optional (keyword-only)
        Inline label text.
    label_position : str, optional (keyword-only)
        One of: 'right_top', 'right_bottom', 'left_top', 'left_bottom',
        'center'. Default 'right_top'.
    label_fontsize : int, optional (keyword-only)
        Label font size. If None, reads
        _ACTIVE_PRESET.get('reference_line_label_size', 7).
    zorder : float, optional (keyword-only)
        Z-order. Default 0.5 (below default data zorder).

    Returns
    -------
    matplotlib.lines.Line2D

    Raises
    ------
    ValueError
        If *orientation* or *label_position* is not recognized.

    Examples
    --------
    >>> add_reference_line(ax, 0)                       # zero baseline
    >>> add_reference_line(ax, 0.5, label='Chance')     # ROC chance
    >>> add_reference_line(ax, 0, orientation='vertical',
    ...                    label='Treatment onset')     # event-study
    """
    orient_key = orientation.lower()
    if orient_key in ("horizontal", "h"):
        orient_key = "horizontal"
    elif orient_key in ("vertical", "v"):
        orient_key = "vertical"
    else:
        raise ValueError(
            f"orientation must be 'horizontal'/'h' or 'vertical'/'v'; "
            f"got '{orientation}'."
        )

    if color is None:
        color = NEUTRAL["reference"]

    if orient_key == "horizontal":
        line = ax.axhline(
            y=value, color=color, linestyle=linestyle,
            linewidth=linewidth, alpha=alpha, zorder=zorder,
        )
    else:
        line = ax.axvline(
            x=value, color=color, linestyle=linestyle,
            linewidth=linewidth, alpha=alpha, zorder=zorder,
        )

    if label is not None:
        _LABEL_POSITIONS = {
            "right_top":    ((0.98, 1.0), "right", "bottom"),
            "right_bottom": ((0.98, 0.0), "right", "top"),
            "left_top":     ((0.02, 1.0), "left",  "bottom"),
            "left_bottom":  ((0.02, 0.0), "left",  "top"),
            "center":       ((0.50, 0.5), "center", "center"),
        }
        if label_position not in _LABEL_POSITIONS:
            raise ValueError(
                f"Unknown label_position '{label_position}'. "
                f"Valid: {', '.join(_LABEL_POSITIONS)}"
            )
        if label_fontsize is None:
            label_fontsize = _ACTIVE_PRESET.get("reference_line_label_size", 7)

        from matplotlib.transforms import blended_transform_factory

        if orient_key == "horizontal":
            (lx, _ly), ha, va = _LABEL_POSITIONS[label_position]
            trans = blended_transform_factory(ax.transAxes, ax.transData)
            ax.text(
                lx, value, " " + label,
                transform=trans,
                fontsize=label_fontsize,
                color=color, alpha=min(1.0, alpha + 0.2),
                ha=ha, va=va,
            )
        else:
            (_lx, ly), ha, va = _LABEL_POSITIONS[label_position]
            trans = blended_transform_factory(ax.transData, ax.transAxes)
            ax.text(
                value, ly, " " + label,
                transform=trans,
                fontsize=label_fontsize,
                color=color, alpha=min(1.0, alpha + 0.2),
                ha=ha, va=va,
            )

    return line


# =====================================================================
# 6.11 Multi-panel helpers (NEW Wave 1)
# =====================================================================

class SSCIPlotsMosaicError(ValueError):
    """Raised when compose_grid receives a non-rectangular mosaic layout.

    subplot_mosaic does not support L-shaped or non-contiguous panel
    regions. This error gives a friendlier message than matplotlib's
    raw ValueError, naming the offending label and suggesting fixes.
    """
    pass


def _parse_mosaic_layout(layout):
    """Parse mosaic string or list into a 2D label grid."""
    if isinstance(layout, str):
        if ";" in layout and "\n" not in layout:
            rows = [r.strip() for r in layout.split(";") if r.strip()]
        else:
            rows = [r for r in layout.split("\n") if r.strip()]
        grid = [list(r) for r in rows]
    elif isinstance(layout, (list, tuple)):
        grid = [list(r) if not isinstance(r, str) else list(r) for r in layout]
    else:
        raise ValueError(
            f"layout must be a string or list of strings; got {type(layout).__name__}"
        )

    if not grid:
        raise ValueError("layout is empty")
    widths = set(len(r) for r in grid)
    if len(widths) != 1:
        raise ValueError(
            f"All mosaic rows must have equal length; got widths {sorted(widths)}"
        )
    return grid


def _validate_rectangular_mosaic(grid):
    """Verify each non-blank label occupies a rectangular contiguous region."""
    label_cells: dict[str, list[tuple[int, int]]] = {}
    for r, row in enumerate(grid):
        for c, lbl in enumerate(row):
            if lbl == "." or lbl == " ":
                continue
            label_cells.setdefault(lbl, []).append((r, c))

    for lbl, cells in label_cells.items():
        rows = sorted(set(r for r, _ in cells))
        cols = sorted(set(c for _, c in cells))
        expected = {(r, c) for r in rows for c in cols}
        actual = set(cells)
        if actual != expected:
            raise SSCIPlotsMosaicError(
                f"Label '{lbl}' occupies a non-rectangular region "
                f"(positions: {sorted(cells)}). "
                f"Fix: split '{lbl}' into rectangles (e.g. '{lbl}1'+'{lbl}2'), "
                f"or use compose_subfigures() for free-form regions."
            )
        if (max(rows) - min(rows) + 1) != len(rows) or \
           (max(cols) - min(cols) + 1) != len(cols):
            raise SSCIPlotsMosaicError(
                f"Label '{lbl}' occupies a non-contiguous region "
                f"(positions: {sorted(cells)}). "
                f"Fix: ensure '{lbl}' spans a single contiguous "
                f"rectangle, or use compose_subfigures() for free-form regions."
            )


def compose_grid(
    layout,
    figsize="full_width",
    *,
    width_ratios=None,
    height_ratios=None,
    wspace=None,
    hspace=None,
    share=False,
    per_panel=None,
    panel_labels="auto",
    label_fontsize=None,
    suptitle: Optional[str] = None,
    layout_engine: str = "constrained",
):
    """Build a multi-panel mosaic figure with optional auto panel labels.

    Thin wrapper around plt.subplot_mosaic that:
    1. Pre-validates the layout is a rectangular mosaic (subplot_mosaic
       fails opaquely on L-shaped layouts; we raise a SSCIPlotsMosaicError
       with actionable diagnostics).
    2. Optionally invokes add_panel_labels in alphabetical key order so
       the figure inherits the active journal preset's panel-label style.

    Parameters
    ----------
    layout : str or list[list[str]]
        Mosaic string (e.g. "ABC", "AB;CD", "AAB\\nCDB") or 2D list of
        single-character labels.
    figsize : str or tuple[float, float]
        Either a FIGURE_SIZES key or an explicit (w, h) inches tuple.
        Default 'full_width'.
    width_ratios, height_ratios : sequence of float, optional
    wspace, hspace : float, optional
    share : bool or str
        True / 'all' / 'row' / 'col' / False (default).
    per_panel : dict, optional
        Per-label subplot kwargs.
    panel_labels : str or False
        'auto' (default) / False / 'upper' / 'lower' / 'paren'.
    label_fontsize : int, optional
    suptitle : str, optional
    layout_engine : str
        'constrained' (default) or 'tight'.

    Returns
    -------
    tuple
        (fig, axes_dict)

    Raises
    ------
    SSCIPlotsMosaicError
        If layout is non-rectangular.
    ValueError
        If figsize is an unknown FIGURE_SIZES key.

    Examples
    --------
    >>> fig, axd = compose_grid("ABC", figsize='full_width')
    >>> fig, axd = compose_grid("AAB;CDB", figsize=(18, 10))
    """
    if isinstance(figsize, str):
        if figsize not in FIGURE_SIZES:
            raise ValueError(
                f"Unknown FIGURE_SIZES key '{figsize}'. "
                f"Available: {', '.join(sorted(FIGURE_SIZES))}"
            )
        figsize_tuple = FIGURE_SIZES[figsize]
    else:
        figsize_tuple = tuple(figsize)

    grid = _parse_mosaic_layout(layout)
    _validate_rectangular_mosaic(grid)

    sharex_val = False
    sharey_val = False
    if share is True or share == "all":
        sharex_val, sharey_val = True, True
    elif share == "row":
        sharey_val = "row"
    elif share == "col":
        sharex_val = "col"

    fig = plt.figure(figsize=figsize_tuple, layout=layout_engine)
    gridspec_kw = {}
    if width_ratios is not None:
        gridspec_kw["width_ratios"] = list(width_ratios)
    if height_ratios is not None:
        gridspec_kw["height_ratios"] = list(height_ratios)
    if wspace is not None:
        gridspec_kw["wspace"] = wspace
    if hspace is not None:
        gridspec_kw["hspace"] = hspace

    mosaic_arg = [list(r) for r in grid]
    subplot_kw = per_panel if per_panel is not None else {}
    axd = fig.subplot_mosaic(
        mosaic_arg,
        sharex=sharex_val,
        sharey=sharey_val,
        gridspec_kw=gridspec_kw if gridspec_kw else None,
        subplot_kw=subplot_kw,
    )

    if suptitle is not None:
        fig.suptitle(suptitle, fontsize=10, fontweight="bold")

    if panel_labels:
        sorted_keys = sorted(axd.keys())
        sorted_axes = [axd[k] for k in sorted_keys]
        if panel_labels == "auto":
            add_panel_labels(sorted_axes, fontsize=label_fontsize)
        elif panel_labels == "paren":
            add_panel_labels(
                sorted_axes, fontsize=label_fontsize,
                prefix="(", suffix=")",
            )
        elif panel_labels in ("upper", "lower"):
            add_panel_labels(
                sorted_axes, style=panel_labels, fontsize=label_fontsize,
            )
        else:
            raise ValueError(
                f"Unknown panel_labels '{panel_labels}'. "
                f"Valid: 'auto', 'upper', 'lower', 'paren', False."
            )

    return fig, axd


def small_multiples(
    n_rows: int,
    n_cols: int,
    figsize="full_width",
    *,
    share="all",
    sharex=None,
    sharey=None,
    panel_labels="auto",
    label_fontsize=None,
    suptitle: Optional[str] = None,
    layout_engine: str = "constrained",
    **subplot_kw,
):
    """Build an *n_rows × n_cols* grid of equally-sized panels.

    Thin wrapper around plt.subplots designed for "n homogeneous repeats
    of the same chart type". Defaults to share='all'.

    Parameters
    ----------
    n_rows, n_cols : int
        Grid dimensions.
    figsize : str or tuple[float, float]
    share : str
        'all' (default) / 'row' / 'col' / False.
    sharex, sharey : optional
        Explicit overrides for *share*.
    panel_labels : str or False
        'auto' (default) / False / 'upper' / 'lower' / 'paren'.
    label_fontsize : int, optional
    suptitle : str, optional
    layout_engine : str
    **subplot_kw
        Passed to plt.subplots.

    Returns
    -------
    tuple
        (fig, axes_2d_ndarray)

    Examples
    --------
    >>> fig, axes = small_multiples(3, 3, figsize=(11, 9), share='all')
    """
    if isinstance(figsize, str):
        if figsize not in FIGURE_SIZES:
            raise ValueError(
                f"Unknown FIGURE_SIZES key '{figsize}'. "
                f"Available: {', '.join(sorted(FIGURE_SIZES))}"
            )
        figsize_tuple = FIGURE_SIZES[figsize]
    else:
        figsize_tuple = tuple(figsize)

    sx, sy = False, False
    if share is True or share == "all":
        sx, sy = True, True
    elif share == "row":
        sy = "row"
    elif share == "col":
        sx = "col"

    if sharex is not None:
        sx = sharex
    if sharey is not None:
        sy = sharey

    fig, axes = plt.subplots(
        n_rows, n_cols,
        figsize=figsize_tuple,
        sharex=sx, sharey=sy,
        layout=layout_engine,
        squeeze=False,
        **subplot_kw,
    )

    if suptitle is not None:
        fig.suptitle(suptitle, fontsize=10, fontweight="bold")

    if panel_labels:
        flat = axes.ravel()
        if panel_labels == "auto":
            add_panel_labels(flat, fontsize=label_fontsize)
        elif panel_labels == "paren":
            add_panel_labels(flat, fontsize=label_fontsize,
                             prefix="(", suffix=")")
        elif panel_labels in ("upper", "lower"):
            add_panel_labels(flat, style=panel_labels, fontsize=label_fontsize)
        else:
            raise ValueError(
                f"Unknown panel_labels '{panel_labels}'."
            )

    return fig, axes


def add_inset(
    ax,
    bbox=(0.55, 0.55, 0.4, 0.4),
    *,
    xlim=None,
    ylim=None,
    zoom_indicator: bool = False,
    edgecolor: Optional[str] = None,
    linewidth: float = 0.6,
    hide_ticks: bool = False,
):
    """Create an inset axes anchored within *ax*.

    Parameters
    ----------
    ax : matplotlib.axes.Axes
        Parent axes.
    bbox : tuple[float, float, float, float]
        (x0, y0, w, h) in axes-fraction coordinates.
    xlim, ylim : tuple[float, float], optional (keyword-only)
    zoom_indicator : bool, optional (keyword-only)
        If True, draws connector lines.
    edgecolor : str, optional (keyword-only)
    linewidth : float, optional (keyword-only)
    hide_ticks : bool, optional (keyword-only)

    Returns
    -------
    matplotlib.axes.Axes

    Examples
    --------
    >>> axins = add_inset(ax, bbox=(0.55, 0.20, 0.40, 0.35),
    ...                   xlim=(0, 1), ylim=(0.7, 1.0),
    ...                   zoom_indicator=True)
    """
    if edgecolor is None:
        edgecolor = NEUTRAL["axis"]

    x0, y0, w, h = bbox
    axins = ax.inset_axes([x0, y0, w, h])

    if xlim is not None:
        axins.set_xlim(*xlim)
    if ylim is not None:
        axins.set_ylim(*ylim)

    for spine in axins.spines.values():
        spine.set_linewidth(linewidth)
        spine.set_edgecolor(edgecolor)

    if hide_ticks:
        axins.set_xticks([])
        axins.set_yticks([])

    if zoom_indicator and xlim is not None and ylim is not None:
        try:
            ax.indicate_inset_zoom(axins, edgecolor=edgecolor, linewidth=linewidth)
        except (AttributeError, ValueError):
            from matplotlib.patches import Rectangle
            rect = Rectangle(
                (xlim[0], ylim[0]),
                xlim[1] - xlim[0],
                ylim[1] - ylim[0],
                fill=False, edgecolor=edgecolor, linewidth=linewidth,
            )
            ax.add_patch(rect)

    return axins


def add_marginal_hist(
    ax,
    x,
    y,
    *,
    bins: int = 30,
    size="20%",
    pad: float = 0.05,
    color: Optional[str] = None,
    kind: str = "hist",
    hide_inner: bool = True,
):
    """Append marginal x / y distributions to a scatter axes.

    Parameters
    ----------
    ax : matplotlib.axes.Axes
    x, y : array-like
    bins : int, optional (keyword-only)
    size : str, optional (keyword-only)
        Marginal axes size as fraction. Default '20%'.
    pad : float, optional (keyword-only)
    color : str, optional (keyword-only)
    kind : str, optional (keyword-only)
        'hist' (default) or 'kde'.
    hide_inner : bool, optional (keyword-only)

    Returns
    -------
    tuple[matplotlib.axes.Axes, matplotlib.axes.Axes]
        (ax_top, ax_right)

    Examples
    --------
    >>> ax_top, ax_right = add_marginal_hist(ax, x, y, kind='hist')
    """
    if color is None:
        color = NEUTRAL["ci_band"]

    from mpl_toolkits.axes_grid1 import make_axes_locatable
    divider = make_axes_locatable(ax)
    ax_top = divider.append_axes("top", size=size, pad=pad, sharex=ax)
    ax_right = divider.append_axes("right", size=size, pad=pad, sharey=ax)

    if kind == "hist":
        ax_top.hist(x, bins=bins, color=color, edgecolor="white", linewidth=0.4)
        ax_right.hist(
            y, bins=bins, color=color, edgecolor="white", linewidth=0.4,
            orientation="horizontal",
        )
    elif kind == "kde":
        try:
            from scipy.stats import gaussian_kde
        except ImportError as exc:
            raise ImportError(
                "kind='kde' requires scipy. Install scipy or use kind='hist'."
            ) from exc
        x_arr = np.asarray(x)
        y_arr = np.asarray(y)
        xs = np.linspace(x_arr.min(), x_arr.max(), 200)
        ys = np.linspace(y_arr.min(), y_arr.max(), 200)
        ax_top.plot(xs, gaussian_kde(x_arr)(xs), color=color, lw=1.2)
        ax_top.fill_between(xs, gaussian_kde(x_arr)(xs), color=color, alpha=0.3)
        ax_right.plot(gaussian_kde(y_arr)(ys), ys, color=color, lw=1.2)
        ax_right.fill_betweenx(
            ys, 0, gaussian_kde(y_arr)(ys), color=color, alpha=0.3,
        )
    else:
        raise ValueError(f"kind must be 'hist' or 'kde'; got '{kind}'.")

    if hide_inner:
        plt.setp(ax_top.get_xticklabels(), visible=False)
        plt.setp(ax_right.get_yticklabels(), visible=False)

    for spn in ("top", "right"):
        ax_top.spines[spn].set_visible(False)
        ax_right.spines[spn].set_visible(False)
    ax_top.tick_params(labelbottom=False)
    ax_right.tick_params(labelleft=False)

    return ax_top, ax_right


def add_shared_colorbar(
    fig,
    mappable,
    axes=None,
    *,
    label: Optional[str] = None,
    location: str = "right",
    shrink: float = 0.7,
    pad: float = 0.04,
    cax=None,
    aspect: float = 30,
    extend: str = "neither",
):
    """Attach a single shared colorbar to a set of axes.

    Parameters
    ----------
    fig : matplotlib.figure.Figure
    mappable : ScalarMappable
    axes : list[Axes], optional
        Required when *cax* is None.
    label : str, optional (keyword-only)
    location : str, optional (keyword-only)
        'right' (default), 'left', 'top', 'bottom'.
    shrink : float, optional (keyword-only)
    pad : float, optional (keyword-only)
    cax : matplotlib.axes.Axes, optional (keyword-only)
    aspect : float, optional (keyword-only)
    extend : str, optional (keyword-only)

    Returns
    -------
    matplotlib.colorbar.Colorbar
    """
    if cax is not None:
        cbar = fig.colorbar(mappable, cax=cax, extend=extend)
    else:
        if axes is None:
            raise ValueError("Either *axes* or *cax* must be provided.")
        cbar = fig.colorbar(
            mappable, ax=axes,
            location=location, shrink=shrink, pad=pad,
            aspect=aspect, extend=extend,
        )

    if label is not None:
        cbar.set_label(label)
    cbar.ax.tick_params(labelsize=7)
    return cbar


def add_shared_legend(
    fig,
    handles_or_axes,
    labels=None,
    *,
    loc: str = "lower center",
    ncol: Optional[int] = None,
    bbox_to_anchor=None,
    frameon: bool = False,
    region=None,
    deduplicate: bool = True,
):
    """Attach a figure-level legend that draws from an axes or list of handles.

    Parameters
    ----------
    fig : matplotlib.figure.Figure
    handles_or_axes :
        Either an iterable of Artist handles or a single Axes.
    labels : sequence of str, optional
    loc : str
        Default 'lower center'.
    ncol : int, optional
    bbox_to_anchor : tuple, optional
    frameon : bool
    region : tuple[float, float, float, float], optional
        Reserve an axes('off') slot at (x, y, w, h) in figure fraction.
    deduplicate : bool

    Returns
    -------
    matplotlib.legend.Legend
    """
    import matplotlib.axes
    if isinstance(handles_or_axes, matplotlib.axes.Axes):
        handles, auto_labels = handles_or_axes.get_legend_handles_labels()
    else:
        try:
            handles = list(handles_or_axes)
        except TypeError:
            handles = [handles_or_axes]
        auto_labels = None

    if labels is None:
        labels = auto_labels or [
            getattr(h, "get_label", lambda: "")() for h in handles
        ]

    if deduplicate:
        seen = set()
        new_handles, new_labels = [], []
        for h, lbl in zip(handles, labels):
            if lbl not in seen:
                seen.add(lbl)
                new_handles.append(h)
                new_labels.append(lbl)
        handles, labels = new_handles, new_labels

    if ncol is None:
        ncol = min(len(handles), 4) if handles else 1

    if region is not None:
        x0, y0, w, h = region
        leg_ax = fig.add_axes([x0, y0, w, h])
        leg_ax.axis("off")
        legend = leg_ax.legend(
            handles, labels,
            loc=loc, ncol=ncol, frameon=frameon,
        )
    else:
        kw = dict(loc=loc, ncol=ncol, frameon=frameon)
        if bbox_to_anchor is not None:
            kw["bbox_to_anchor"] = bbox_to_anchor
        legend = fig.legend(handles, labels, **kw)

    return legend


def compose_subfigures(
    n_rows: int,
    n_cols: int,
    figsize="full_width",
    *,
    height_ratios=None,
    width_ratios=None,
    per_subfig_suptitle=None,
    hspace: Optional[float] = None,
    wspace: Optional[float] = None,
    layout_engine: str = "constrained",
):
    """Build a figure with *n_rows × n_cols* SubFigure regions.

    Parameters
    ----------
    n_rows, n_cols : int
    figsize : str or tuple
    height_ratios, width_ratios : sequence of float, optional
    per_subfig_suptitle : list of str, optional
    hspace, wspace : float, optional
    layout_engine : str

    Returns
    -------
    tuple
        (fig, sfigs_2d_ndarray)

    Examples
    --------
    >>> fig, sfigs = compose_subfigures(2, 1, figsize=(18, 14),
    ...                                 height_ratios=[1.4, 1])
    """
    if isinstance(figsize, str):
        if figsize not in FIGURE_SIZES:
            raise ValueError(
                f"Unknown FIGURE_SIZES key '{figsize}'."
            )
        figsize_tuple = FIGURE_SIZES[figsize]
    else:
        figsize_tuple = tuple(figsize)

    fig = plt.figure(figsize=figsize_tuple, layout=layout_engine)

    kw = {}
    if height_ratios is not None:
        kw["height_ratios"] = list(height_ratios)
    if width_ratios is not None:
        kw["width_ratios"] = list(width_ratios)
    if hspace is not None:
        kw["hspace"] = hspace
    if wspace is not None:
        kw["wspace"] = wspace
    if n_rows == 1 and n_cols == 1:
        sfig = fig.subfigures(1, 1, **kw)
        sfigs_array = np.array([[sfig]])
    else:
        sfigs = fig.subfigures(n_rows, n_cols, squeeze=False, **kw)
        sfigs_array = np.asarray(sfigs)
        if sfigs_array.ndim == 1:
            sfigs_array = sfigs_array.reshape(n_rows, n_cols)

    if per_subfig_suptitle is not None:
        flat_sfigs = sfigs_array.ravel()
        for sf, title in zip(flat_sfigs, per_subfig_suptitle):
            if title is not None:
                sf.suptitle(title, fontsize=9, fontweight="bold")

    return fig, sfigs_array


# =====================================================================
# 7. MODULE-LEVEL EXECUTION
# =====================================================================

if __name__ == "__main__":
    apply_style()
    print("SSCI style applied successfully.")
    print(
        "Registered colormaps: ssci_BuRd, ssci_PRGn, ssci_sunset, "
        "ssci_Blues, ssci_Oranges, ssci_tailwind_slate"
    )
    print(f"Available palettes ({len(_PALETTE_REGISTRY)}): "
          f"{', '.join(sorted(_PALETTE_REGISTRY))}")
    print(f"Available presets ({len(JOURNAL_PRESETS)}): "
          f"{', '.join(sorted(JOURNAL_PRESETS))}")
    print(f"Figure sizes ({len(FIGURE_SIZES)}): "
          f"{', '.join(sorted(FIGURE_SIZES))}")
    print(
        "Deferred aesthetic palettes (call register_aesthetic_palette to enable): "
        + ", ".join(sorted(AESTHETIC_PALETTES))
    )
