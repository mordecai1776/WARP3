# WARP3/projects/game_builder/found/pacman.py
#
#  Pathway   : WARP3/projects/game_builder/found/pacman.py
#  Used by   : projects/game_builder/cards.py (cards_from_copies: the card made from this copy).
#  Uses      : nothing of the warp - another author's game, kept as it was found.
#  Description: an open copy of the game, fetched from https://github.com/BaggerFast/Pacman (file run.py, author BaggerFast, licence MIT); where it came from is kept in found/sources/pacman.json. The copy's own text follows unchanged.
#  User intention (Andrew, 2026-11-08 20:44): games "should be able to look for new games that it wants
#    to make, look for files they can find of those games, and try to make those games either as good as
#    it is seen or better."
#
from pygame import display, font, mixer, transform

from pacman import Game
from pacman.misc import load_image


def pg_setup():
    icon = transform.scale(load_image("ico"), (256, 256))
    font.init()
    mixer.init()
    display.init()
    display.set_icon(icon)
    display.set_caption("PACMAN")


def main():
    pg_setup()
    game = Game()
    game.main_loop()


if __name__ == "__main__":
    main()
