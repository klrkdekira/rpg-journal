# Custom RPG Journal UI Screens & Overlay

screen quick_menu():
    zorder 100
    style_prefix "quick"

    hbox:
        xalign 0.5
        yalign 0.99
        spacing 15

        textbutton _("Back") action Rollback()
        textbutton _("History") action ShowMenu('history')
        textbutton _("Skip") action Skip()
        textbutton _("Auto") action Preference("auto-forward", "toggle")
        textbutton _("Save") action ShowMenu('save')
        textbutton _("Q.Save") action QuickSave()
        textbutton _("Q.Load") action QuickLoad()
        textbutton _("Chapters") action Show("rpgj_chapter_select")
        if persistent.show_mechanics:
            textbutton _("Mechanics: ON") action Function(toggle_mechanics)
        else:
            textbutton _("Mechanics: OFF") action Function(toggle_mechanics)
        textbutton _("Prefs") action ShowMenu('preferences')


screen rpgj_chapter_select():
    modal True
    tag menu
    add "#000000d0"

    vbox:
        xalign 0.5
        yalign 0.3
        spacing 20

        text _("Select Chapter") size 40 color "#ffffff" xalign 0.5

        viewport:
            scrollbars "vertical"
            mousewheel True
            xmaximum 800
            ymaximum 500

            vbox:
                spacing 10
                for ch in rpgj_chapters:
                    textbutton "[ch[title]]" action [Hide("rpgj_chapter_select"), Jump(ch['id'])] xfill True

    textbutton _("Close") action Hide("rpgj_chapter_select") xalign 0.5 yalign 0.85
