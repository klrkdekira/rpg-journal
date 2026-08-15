# RPG Journal Shell Initialization & Runtime Code

default persistent.show_mechanics = None
default current_chapter_id = None
default current_scene_id = None

# NVL narrator for long narration runs
define narrator_nvl = Character(None, kind=nvl)

init python:
    def rpgj_init():
        if persistent.show_mechanics is None:
            persistent.show_mechanics = rpgj_show_mechanics_default

    def toggle_mechanics():
        persistent.show_mechanics = not persistent.show_mechanics
        renpy.restart_interaction()

    def rpgj_scene_heading(title):
        """Display a scene heading as a centered, styled title overlay."""
        renpy.show_screen("rpgj_scene_heading_display", title=title)
        renpy.pause(1.5)
        renpy.hide_screen("rpgj_scene_heading_display")

# Sprite staging transforms for 700x1200 portraits on 1920x1080 canvas
transform left:
    xalign 0.18
    yalign 0.92
    zoom 0.75

transform right:
    xalign 0.82
    yalign 0.92
    zoom 0.75

transform center:
    xalign 0.50
    yalign 0.92
    zoom 0.75

transform left_center:
    xalign 0.38
    yalign 0.92
    zoom 0.75

transform right_center:
    xalign 0.62
    yalign 0.92
    zoom 0.75

label rpgj_empty:
    scene black
    "This journal contains no chapters or scenes yet."
    return
