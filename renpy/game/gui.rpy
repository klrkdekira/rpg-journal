# Ren'Py GUI Design Tokens & Parameters

init python:
    gui.init(1920, 1080)

# ── Color tokens ──
define gui.accent_color = '#7ca4d4'
define gui.idle_color = '#8a94a6'
define gui.idle_small_color = '#6a7486'
define gui.hover_color = '#e8eaf0'
define gui.selected_color = '#7ca4d4'
define gui.insensitive_color = '#3a4050'
define gui.muted_color = '#555d6e'
define gui.text_color = '#e8eaf0'
define gui.interface_text_color = '#c4c8d4'
define gui.choice_idle_color = '#a0aab8'
define gui.choice_hover_color = '#ffffff'

# ── Font family hierarchy ──
define gui.text_font = "fonts/Spectral-Regular.ttf"
define gui.name_text_font = "fonts/FiraSans-Bold.ttf"
define gui.interface_text_font = "fonts/FiraSans-Medium.ttf"

# ── Typographic sizes & spacing ──
define gui.text_size = 30
define gui.name_text_size = 28
define gui.interface_text_size = 24
define gui.label_text_size = 36
define gui.notify_text_size = 22
define gui.title_text_size = 64

define gui.text_line_leading = 8

# ── Textbox & Positions ──
define gui.textbox_height = 260
define gui.textbox_yalign = 1.0

define gui.name_xpos = 300
define gui.name_ypos = 0
define gui.namebox_width = None
define gui.namebox_height = None

define gui.dialogue_xpos = 300
define gui.dialogue_ypos = 56
define gui.dialogue_width = 1320

# ── NVL mode ──
define gui.nvl_borders = Borders(0, 20, 0, 30)
define gui.nvl_height = 160
define gui.nvl_spacing = 15
define gui.nvl_name_xpos = 430
define gui.nvl_name_ypos = 0
define gui.nvl_name_width = 150
define gui.nvl_name_xalign = 1.0
define gui.nvl_text_xpos = 450
define gui.nvl_text_ypos = 12
define gui.nvl_text_width = 1010
define gui.nvl_thought_xpos = 300
define gui.nvl_thought_width = 1320

# ── Quick Menu ──
define gui.quick_button_text_size = 18

# ── Navigation / Menu ──
define gui.navigation_xpos = 80
define gui.skip_ypos = 20
define gui.notify_ypos = 56

# ── Scrollbar ──
define gui.scrollbar_size = 8
define gui.unscrollable = "hide"

# ── History ──
define gui.history_height = 190
define gui.history_name_xpos = 200
define gui.history_name_ypos = 0
define gui.history_name_width = 200
define gui.history_name_xalign = 1.0
define gui.history_text_xpos = 230
define gui.history_text_ypos = 4
define gui.history_text_width = 1100
define gui.history_text_xalign = 0.0
