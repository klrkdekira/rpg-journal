# Ren'Py Configuration & Options for RPG Journal Shell

define config.name = _("RPG Journal")
define gui.show_name = True
define config.version = "1.0"

define gui.about = _("")
define build.name = "RPGJournal"

define config.has_sound = True
define config.has_music = True
define config.has_voice = True

define config.main_menu_music = None

define config.enter_transition = dissolve
define config.exit_transition = dissolve
define config.intra_transition = dissolve
define config.after_load_transition = None
define config.end_game_transition = dissolve

define config.window = "auto"
define config.window_show_transition = Dissolve(.2)
define config.window_hide_transition = Dissolve(.2)

default preferences.text_cps = 0
default preferences.afm_time = 15

define config.save_directory = "rpg_journal_saves"
define config.window_icon = None

define config.history_length = 250
define config.rollback_enabled = True
define config.check_conflicting_properties = True

