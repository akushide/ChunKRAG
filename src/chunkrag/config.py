"""Corpus registry: file name -> (short id used in chunk ids / gold keys, display title)."""
DOCS = {
    "TVU_FM.md": ("FM", "آیین‌نامه استخدامی اعضای هیئت علمی"),
    "TVU_No_FM.md": ("NoFM", "آیین‌نامه استخدامی اعضای غیر هیئت علمی"),
    "TVU_MaliEdari.md": ("Mali", "آیین‌نامه مالی و معاملاتی"),
}

# Chunking configurations compared in the paper (sizes are in WORDS).
FIXED_CONFIGS = [(100, 20), (200, 40), (400, 80)]       # (window, overlap)
HEADING_MAX_WORDS = 350
PARENT_MAX_WORDS = 600
CHILD_WORDS = 90
CHILD_OVERLAP = 20
