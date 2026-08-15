# Custom RPG Journal UI Screens & Overlay

################################################################################
# Quick Menu — bottom toolbar overlay during play
################################################################################

screen quick_menu():
    zorder 100
    default show_quick = True

    if show_quick:
        frame:
            style "quick_menu_frame"
            xalign 0.5
            yalign 0.985

            hbox:
                style_prefix "quick"
                spacing 8

                textbutton _("◂ Back") action Rollback()
                textbutton _("History") action ShowMenu('history')
                textbutton _("Skip ▸▸") action Skip() alternate Skip(fast=True, confirm=True)
                textbutton _("Auto") action Preference("auto-forward", "toggle")
                textbutton _("Save") action ShowMenu('save')
                textbutton _("Chapters") action Show("rpgj_chapter_select")

                # Mechanics toggle with visual state
                if persistent.show_mechanics:
                    textbutton _("⚙ Mechanics: ON"):
                        action Function(toggle_mechanics)
                        style "quick_button_active"
                else:
                    textbutton _("⚙ Mechanics: OFF"):
                        action Function(toggle_mechanics)

                textbutton _("Prefs") action ShowMenu('preferences')

    # Keyboard shortcut for mechanics toggle
    key "m" action Function(toggle_mechanics)


init python:
    config.overlay_screens.append("quick_menu")


################################################################################
# Chapter Select — full-screen overlay for jumping to chapters/scenes
################################################################################

screen rpgj_chapter_select():
    modal True
    tag menu
    zorder 150

    add "#0a0d16f2"

    vbox:
        xalign 0.5
        yalign 0.06
        spacing 6

        text _("Chapter Select"):
            font "fonts/FiraSans-Bold.ttf"
            size 42
            color gui.accent_color
            xalign 0.5
            kerning 2.0

        text rpgj_story_title:
            font "fonts/Spectral-Italic.ttf"
            size 22
            color "#707c90"
            xalign 0.5

    viewport:
        xalign 0.5
        yalign 0.48
        xmaximum 960
        ymaximum 620
        scrollbars "vertical"
        mousewheel True
        draggable True

        vbox:
            spacing 12

            if not rpgj_chapters:
                text _("No chapters are available yet."):
                    font gui.interface_text_font
                    size 24
                    color "#808ca0"
                    xalign 0.5

            for ch in rpgj_chapters:
                frame:
                    xfill True
                    padding (24, 18, 24, 18)
                    if current_chapter_id == ch.get("id", ""):
                        background Solid("#1c263ea0")
                    else:
                        background Solid("#121724a0")

                    vbox:
                        spacing 10

                        hbox:
                            spacing 14
                            text "Ch. [ch[order]]":
                                font "fonts/FiraSans-Bold.ttf"
                                size 18
                                color gui.accent_color
                                yalign 0.5

                            textbutton ch.get("title", ch.get("id", "?")):
                                text_font "fonts/Spectral-Bold.ttf"
                                text_size 28
                                text_idle_color "#c4c8d4"
                                text_hover_color "#ffffff"
                                action [Hide("rpgj_chapter_select"), Jump(ch.get("label", ch.get("id")))]

                        # Scene sub-list (if scenes are available)
                        if ch.get("scenes"):
                            hbox:
                                xpos 36
                                spacing 8
                                box_wrap True

                                for sc in ch["scenes"]:
                                    textbutton sc.get("title", sc.get("id", "?")):
                                        style "chapter_scene_button"
                                        action [Hide("rpgj_chapter_select"), Jump(sc.get("label", sc.get("id")))]

    textbutton _("✕ Close"):
        xalign 0.5
        yalign 0.94
        style "close_button"
        action Hide("rpgj_chapter_select")

    key "game_menu" action Hide("rpgj_chapter_select")


################################################################################
# Styles
################################################################################

style quick_menu_frame is default:
    padding (16, 6, 16, 6)
    background Solid("#0c101af0")

style quick_button is default:
    padding (10, 6, 10, 6)
    background Solid("#18203000")
    hover_background Solid("#222c42c0")
    selected_background Solid("#2d3b5ae0")

style quick_button_text is default:
    font "fonts/FiraSans-Medium.ttf"
    size 18
    idle_color "#909ab0"
    hover_color "#ffffff"
    selected_color gui.accent_color
    outlines [(1, "#00000080", 1, 1)]

style quick_button_active is quick_button:
    background Solid("#1e2a42a0")
    hover_background Solid("#283858c0")

style quick_button_active_text is quick_button_text:
    idle_color gui.accent_color
    hover_color "#ffffff"

style chapter_scene_button is default:
    padding (12, 6, 12, 6)
    background Solid("#182030")
    hover_background Solid("#26344e")

style chapter_scene_button_text is default:
    font "fonts/FiraSans-Medium.ttf"
    size 16
    idle_color "#808cb0"
    hover_color "#ffffff"

style close_button is default:
    padding (20, 8, 20, 8)
    background Solid("#182030a0")
    hover_background Solid("#26344ec0")

style close_button_text is default:
    font "fonts/FiraSans-Medium.ttf"
    size 22
    idle_color "#808cb0"
    hover_color "#ffffff"
