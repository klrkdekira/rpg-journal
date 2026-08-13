# RPG Journal Shell Initialization & Runtime Code

default persistent.show_mechanics = True
default current_chapter_id = None

init python:
    def rpgj_init():
        if persistent.show_mechanics is None:
            persistent.show_mechanics = True

    def toggle_mechanics():
        persistent.show_mechanics = not persistent.show_mechanics
        renpy.restart_interaction()

label rpgj_empty:
    scene black
    "This journal contains no chapters or scenes yet."
    return
