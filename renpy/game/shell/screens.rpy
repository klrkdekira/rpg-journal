# RPG Journal — Core UI Screens
# Hand-written shell; the renderer never modifies this file.

################################################################################
# Navigation Screen — sidebar navigation used in game menu & preferences
################################################################################

screen navigation():
    vbox:
        style_prefix "navigation"
        xalign 0.5
        ypos 100
        spacing 12

        if main_menu:
            textbutton _("Start") action Start()
        else:
            textbutton _("History") action ShowMenu("history")
            textbutton _("Save") action ShowMenu("save")

        textbutton _("Load") action ShowMenu("load")
        textbutton _("Preferences") action ShowMenu("preferences")
        textbutton _("Chapters") action Show("rpgj_chapter_select")

        if main_menu:
            textbutton _("Quit") action Quit(confirm=True)
        else:
            textbutton _("Main Menu") action MainMenu()


style navigation_button is default:
    xsize 280
    ysize 48
    padding (20, 10, 20, 10)
    background Solid("#141824a0")
    hover_background Solid("#222c42c0")
    selected_background Solid("#2d3b5ae0")

style navigation_button_text is default:
    font gui.interface_text_font
    size 22
    idle_color "#909ab0"
    hover_color "#ffffff"
    selected_color gui.accent_color
    xalign 0.0
    yalign 0.5


################################################################################
# Say Screen — the textbox for dialogue and narration
################################################################################

screen say(who, what):
    style_prefix "say"

    window:
        id "window"

        if who is not None:
            window:
                id "namebox"
                style "namebox"
                text who id "who"

        text what id "what"


style say_window is default:
    xfill True
    yalign 1.0
    ysize gui.textbox_height
    background Solid("#0c0f18ed")
    padding (40, 24, 40, 24)

style namebox is default:
    xpos gui.name_xpos
    ypos gui.name_ypos
    padding (16, 6, 16, 6)
    background Solid("#1c2436d0")

style say_label is default:
    font gui.name_text_font
    size gui.name_text_size
    color gui.accent_color
    bold True

style say_dialogue is default:
    font gui.text_font
    size gui.text_size
    xpos gui.dialogue_xpos
    xsize gui.dialogue_width
    ypos gui.dialogue_ypos
    color gui.text_color
    line_leading gui.text_line_leading
    outlines [(1, "#00000080", 1, 1)]

style say_who is say_label

style say_thought is say_dialogue:
    font "fonts/Spectral-Italic.ttf"


################################################################################
# NVL Screen — for long narration passages
################################################################################

screen nvl(dialogue, items=None):
    window:
        style "nvl_window"

        has vbox:
            spacing gui.nvl_spacing

        vpgrid:
            cols 1
            yinitial 1.0

            for d in dialogue:
                window:
                    id d.window_id
                    style "nvl_entry"

                    if d.who is not None:
                        text d.who id d.who_id style "nvl_name"

                    text d.what id d.what_id style "nvl_dialogue"

style nvl_window is default:
    xfill True
    yfill True
    background Solid("#0a0d16f4")
    padding (40, 40, 40, 40)

style nvl_entry is default:
    xfill True
    ysize gui.nvl_height

style nvl_name is say_label:
    xpos gui.nvl_name_xpos
    ypos gui.nvl_name_ypos
    xanchor gui.nvl_name_xalign
    xsize gui.nvl_name_width
    text_align gui.nvl_name_xalign

style nvl_dialogue is say_dialogue:
    xpos gui.nvl_text_xpos
    ypos gui.nvl_text_ypos
    xsize gui.nvl_text_width


################################################################################
# Main Menu
################################################################################

screen main_menu():
    tag menu

    add "#0a0c12"

    if rpgj_menu_background:
        add rpgj_menu_background:
            size (1920, 1080)
            alpha 0.3

    # Title block
    vbox:
        xalign 0.08
        yalign 0.32
        spacing 10

        text rpgj_story_title:
            font "fonts/Spectral-Bold.ttf"
            size 72
            color "#d0d8e8"
            kerning 1.5
            outlines [(2, "#000000", 0, 0)]

        text _("A Solo RPG Journal"):
            font "fonts/FiraSans-Medium.ttf"
            size 24
            color "#707c92"
            kerning 2.0

    # Navigation buttons
    vbox:
        xalign 0.08
        yalign 0.72
        spacing 10

        style_prefix "main_menu"

        textbutton _("▸ Start Reading") action Start()
        if renpy.can_load("quick"):
            textbutton _("▸ Continue") action QuickLoad()
        textbutton _("▸ Select Chapter") action Show("rpgj_chapter_select")
        textbutton _("▸ Preferences") action ShowMenu("preferences")
        textbutton _("▸ Quit") action Quit(confirm=True)

    # Version / Credit
    text _("rpg-journal v1.0"):
        font "fonts/FiraSans-Medium.ttf"
        size 16
        color "#4a5264"
        xalign 0.98
        yalign 0.98


style main_menu_button is default:
    padding (16, 8, 24, 8)
    background Solid("#14192660")
    hover_background Solid("#222c42c0")

style main_menu_button_text is default:
    font "fonts/FiraSans-Medium.ttf"
    size 28
    idle_color "#a0aab8"
    hover_color "#ffffff"
    selected_color gui.accent_color
    kerning 1.2
    outlines [(1, "#00000080", 1, 1)]


################################################################################
# Game Menu — base frame for sub-menus (save, load, prefs, history)
################################################################################

screen game_menu(title, scroll=None, yinitial=0.0):
    style_prefix "game_menu"

    if main_menu:
        add "#0a0c12"
    else:
        add "#0a0c12e8"

    frame:
        style "game_menu_outer_frame"

        hbox:
            # Navigation sidebar
            frame:
                style "game_menu_navigation_frame"
                use navigation

            # Content area
            frame:
                style "game_menu_content_frame"

                if scroll == "viewport":
                    viewport:
                        yinitial yinitial
                        scrollbars "vertical"
                        mousewheel True
                        draggable True
                        pagekeys True

                        side_yfill True

                        transclude
                elif scroll == "vpgrid":
                    vpgrid:
                        cols 1
                        yinitial yinitial
                        scrollbars "vertical"
                        mousewheel True
                        draggable True
                        pagekeys True

                        side_yfill True

                        transclude
                else:
                    transclude

    # Section Title
    text title:
        font "fonts/FiraSans-Bold.ttf"
        size 36
        color gui.accent_color
        xpos 380
        ypos 36

    if main_menu:
        key "game_menu" action ShowMenu("main_menu")


style game_menu_outer_frame is empty:
    xfill True
    yfill True

style game_menu_navigation_frame is empty:
    xsize 340
    yfill True
    background Solid("#0c0f18f0")

style game_menu_content_frame is empty:
    left_margin 40
    right_margin 40
    top_margin 100
    bottom_margin 60


################################################################################
# Preferences Screen
################################################################################

screen preferences():
    tag menu
    use game_menu(_("Preferences"), scroll="viewport"):

        vbox:
            xfill True
            spacing 32

            hbox:
                box_wrap True
                spacing 50

                vbox:
                    style_prefix "pref"
                    label _("Text Speed")
                    bar value Preference("text speed")

                vbox:
                    style_prefix "pref"
                    label _("Auto-Forward Speed")
                    bar value Preference("auto-forward time")

            hbox:
                box_wrap True
                spacing 50

                if config.has_music:
                    vbox:
                        style_prefix "pref"
                        label _("Music Volume")
                        bar value Preference("music volume")

                if config.has_sound:
                    vbox:
                        style_prefix "pref"
                        label _("Sound Volume")
                        bar value Preference("sound volume")

            vbox:
                style_prefix "pref"
                label _("Display Mode")
                hbox:
                    spacing 16
                    textbutton _("Fullscreen") action Preference("display", "fullscreen")
                    textbutton _("Windowed") action Preference("display", "any window")

            vbox:
                style_prefix "pref"
                label _("Mechanics & Oracle Asides")
                hbox:
                    spacing 20
                    if persistent.show_mechanics:
                        textbutton _("⚙ Mechanics Display: ON"):
                            action Function(toggle_mechanics)
                            style "pref_toggle_active"
                    else:
                        textbutton _("⚙ Mechanics Display: OFF"):
                            action Function(toggle_mechanics)
                            style "pref_toggle_inactive"
                text _("Shortcut: Press 'M' key anytime during replay to toggle.") style "pref_hint"


style pref_label is default:
    top_margin 10
    bottom_margin 8

style pref_label_text is default:
    font gui.interface_text_font
    size 24
    color gui.accent_color

style pref_vbox is vbox:
    xsize 480

style pref_button is default:
    padding (16, 8, 16, 8)
    background Solid("#1a2234")
    hover_background Solid("#26324d")
    selected_background Solid("#2e3e60")

style pref_button_text is default:
    font gui.interface_text_font
    size 20
    idle_color "#909ab0"
    hover_color "#ffffff"
    selected_color gui.accent_color

style pref_toggle_active is default:
    padding (20, 10, 20, 10)
    background Solid("#233654")
    hover_background Solid("#2e476e")

style pref_toggle_active_text is default:
    font gui.interface_text_font
    size 20
    idle_color gui.accent_color
    hover_color "#ffffff"

style pref_toggle_inactive is default:
    padding (20, 10, 20, 10)
    background Solid("#1c2230")
    hover_background Solid("#283246")

style pref_toggle_inactive_text is default:
    font gui.interface_text_font
    size 20
    idle_color "#707c90"
    hover_color "#ffffff"

style pref_slider is slider:
    xsize 480
    base_bar Solid("#1c2230")
    hover_base_bar Solid("#263044")
    thumb Solid(gui.accent_color, xsize=16, ysize=28)
    hover_thumb Solid(gui.hover_color, xsize=16, ysize=28)
    thumb_offset 8
    bar_vertical False
    bar_invert False

style pref_hint is default:
    font gui.interface_text_font
    size 18
    color "#606c80"


################################################################################
# History Screen
################################################################################

screen history():
    tag menu
    use game_menu(_("History"), scroll="vpgrid", yinitial=1.0):

        for h in _history_list:
            window:
                style "history_window"

                has hbox:
                    spacing 20

                if h.who:
                    text h.who:
                        style "history_name"
                        substitute False
                        min_width gui.history_name_width
                        text_align gui.history_name_xalign

                text h.what:
                    style "history_text"
                    substitute False

        if not _history_list:
            text _("No dialogue history recorded yet."):
                font gui.interface_text_font
                size 22
                color "#606c80"
                xalign 0.5
                yalign 0.4


style history_window is default:
    xfill True
    ysize gui.history_height
    padding (16, 12, 16, 12)
    background Solid("#12172460")

style history_name is default:
    font gui.name_text_font
    size gui.name_text_size
    color gui.accent_color
    xpos gui.history_name_xpos
    ypos gui.history_name_ypos
    xanchor gui.history_name_xalign
    xsize gui.history_name_width

style history_text is default:
    font gui.text_font
    size gui.text_size
    color gui.text_color
    xpos gui.history_text_xpos
    ypos gui.history_text_ypos
    xsize gui.history_text_width
    xanchor gui.history_text_xalign
    line_leading 4


################################################################################
# Save / Load Screens
################################################################################

screen save():
    tag menu
    use file_slots(_("Save Game"))

screen load():
    tag menu
    use file_slots(_("Load Game"))

screen file_slots(title):
    use game_menu(title, scroll="vpgrid"):

        grid 3 3:
            xfill True
            spacing 20
            style_prefix "slot"

            for i in range(1, 10):
                $ slot = "save_" + str(i)

                button:
                    action FileAction(slot)

                    has vbox:
                        xalign 0.5
                        spacing 6

                    add FileScreenshot(slot) xalign 0.5

                    text FileTime(slot, format=_("{#file_time}%B %d, %H:%M"), empty=_("— Empty Slot —")):
                        style "slot_time_text"

                    text FileSaveName(slot):
                        style "slot_name_text"

                    key "save_delete" action FileDelete(slot)


style slot_button is default:
    xsize 380
    ysize 240
    padding (12, 12, 12, 12)
    background Solid("#141926c0")
    hover_background Solid("#222d44e0")
    selected_background Solid("#2c3b5ae0")

style slot_time_text is default:
    font gui.interface_text_font
    size 18
    color "#808ca0"
    xalign 0.5

style slot_name_text is default:
    font gui.interface_text_font
    size 20
    color gui.text_color
    xalign 0.5


################################################################################
# Confirm Screen
################################################################################

screen confirm(message, yes_action, no_action):
    modal True
    zorder 200

    add "#0a0c12e0"

    frame:
        xalign 0.5
        yalign 0.5
        xsize 640
        ysize 240
        padding (40, 30, 40, 30)
        background Solid("#141a28f8")

        vbox:
            xalign 0.5
            yalign 0.5
            spacing 36

            text message:
                font gui.interface_text_font
                size 24
                color gui.text_color
                xalign 0.5
                text_align 0.5

            hbox:
                xalign 0.5
                spacing 60

                textbutton _("  Yes  "):
                    style "confirm_button"
                    action yes_action

                textbutton _("  No  "):
                    style "confirm_button"
                    action no_action

    key "game_menu" action no_action


style confirm_button is default:
    padding (24, 10, 24, 10)
    background Solid("#222d42")
    hover_background Solid("#2f3e5c")

style confirm_button_text is default:
    font gui.interface_text_font
    size 24
    idle_color "#a0aab8"
    hover_color "#ffffff"


################################################################################
# Skip Indicator
################################################################################

transform delayed_blink(delay, cycle):
    alpha .5
    pause delay
    block:
        linear .2 alpha 1.0
        pause .2
        linear .2 alpha .5
        pause (cycle - .6)
        repeat

screen skip_indicator():
    zorder 100
    style_prefix "skip"

    frame:
        hbox:
            spacing 9
            text _("Skipping")
            text "▸" at delayed_blink(0.0, 1.0) style "skip_triangle"
            text "▸" at delayed_blink(0.2, 1.0) style "skip_triangle"
            text "▸" at delayed_blink(0.4, 1.0) style "skip_triangle"

style skip_frame is default:
    ypos gui.skip_ypos
    xpadding 20
    ypadding 8
    background Solid("#141824c0")

style skip_text is default:
    font gui.interface_text_font
    size 20
    color "#8a94a6"

style skip_triangle is skip_text


################################################################################
# Notify Screen
################################################################################

screen notify(message):
    zorder 100
    style_prefix "notify"

    frame at notify_appear:
        text "[message!tq]"

    timer 3.25 action Hide('notify')

transform notify_appear:
    on show:
        alpha 0
        linear .25 alpha 1.0
    on hide:
        linear .5 alpha 0.0

style notify_frame is default:
    ypos gui.notify_ypos
    xpadding 24
    ypadding 8
    background Solid("#141824d0")

style notify_text is default:
    font gui.interface_text_font
    size gui.notify_text_size
    color gui.text_color


################################################################################
# Scene Heading Display
################################################################################

screen rpgj_scene_heading_display(title):
    timer 1.5 action Hide("rpgj_scene_heading_display")

    frame:
        xfill True
        ysize 120
        yalign 0.35
        background Solid("#000000a0")

        text title:
            font "fonts/FiraSans-Bold.ttf"
            size 42
            color "#d0d8e8"
            xalign 0.5
            yalign 0.5
            text_align 0.5
            kerning 3.0
            outlines [(2, "#000000", 0, 0)]
